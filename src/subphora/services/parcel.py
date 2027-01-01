# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The detailed potential map of an area of interest, as a job (MASTER_PLAN §4.3).

- An area's id is a hash of its outline and of every setting and version that shapes its
  map: the same area asked again is the same job, and a cached result is served until the
  settings or the code change.
- A job is refused at once when its window is too large or lies outside the terrain
  coverage. Otherwise it is queued; at most ``jobs.workers`` run at a time. A running job
  downloads its inputs (catalogue client and file cache), then computes in a worker
  process (never in the event loop) and writes its result under ``jobs.output_dir``.
- A failed job says why (an upstream service, or the computing); asking again retries it.
  A finished one is read from disk, so it survives a restart of the server.
- The job reads the national map's validation of the domains near the area and the
  imported piezometric levels; a new national build or a new import changes the area's id,
  so its map is computed again.
- Where that validation admitted the late-summer vegetation anomaly in a domain near the
  area, the job reads the same Sentinel-2 composite again over the area's window only, at
  the bands' full resolution, with a finer irrigation mask (decision 0045); elsewhere it
  reads none.
"""

import asyncio
import hashlib
import logging
import math
from collections.abc import Awaitable
from concurrent.futures import Executor
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from subphora import __version__
from subphora.config import CONFIG_DIR, Settings
from subphora.config.national import TerrainCoverage, VegetationDataset
from subphora.domain.aoi import AreaOfInterest, PointGeometry
from subphora.domain.parcel_map import (
    AreaAnalysis,
    JobState,
    ParcelError,
    ParcelExplanation,
    ParcelFailure,
    ParcelJob,
)
from subphora.domain.past_water import PastWater, PastWaterPoint
from subphora.domain.potential import InputSource, Variable
from subphora.domain.soil import SoilProfile
from subphora.domain.validation import MEASURED, DomainValidation
from subphora.geo.grid import (
    Bounds,
    GridWindow,
    buffered,
    geometry_bounds,
    transform_bounds,
    transform_geometry,
    transform_xy,
    window_around,
)
from subphora.geo.raster import Geometry
from subphora.geo.render import elevation_tile, transparent_png
from subphora.geo.tiles import tile_exists
from subphora.services.comparison import chance_at, compared_at
from subphora.services.fetching import Fetched
from subphora.services.inputs import Features, InputFailure, InputFetcher
from subphora.services.iryda import IrydaReader, old_boreholes
from subphora.services.known_water import known_water
from subphora.services.legal import LegalService
from subphora.services.national_map import estimate_at
from subphora.services.old_wells import OldWellReader, old_well_fields
from subphora.services.parcel_compute import (
    LITHOLOGY,
    PAST_WATER,
    SOIL_PROFILE,
    SURFACE_WATER,
    ParcelInputs,
    ParcelJobSpec,
    compute_parcel,
)
from subphora.services.past_water import read_past_water
from subphora.services.piezometry import piezometer_points
from subphora.services.recharge import recharge_source
from subphora.services.registered_wells import RegisteredWellReader
from subphora.services.soil import SoilDownload, SoilFetcher, profile_at
from subphora.services.vegetation import BandReader, VegetationFetcher, VegetationInput
from subphora.sources import CatalogueClient
from subphora.sources.sentinel import read_band
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now
from subphora.store.national import map_path, read_bands, read_manifest, read_manifests
from subphora.store.parcels import (
    dem_path,
    image_path,
    read_analysis,
    read_outline,
    write_analysis,
)
from subphora.store.parcels import read_past_water as read_past_water_file
from subphora.store.piezometry import read_piezometry

_log = logging.getLogger(__name__)

_LON_LAT = "EPSG:4326"
# Vertices of the disc analysed around a point.
_DISC_VERTICES = 64
_ID_LENGTH = 16


@dataclass(frozen=True, slots=True)
class AreaPlan:
    """Where and how an area's grid lies, before anything is downloaded."""

    area_id: str
    label: str | None
    area: list[Geometry]
    area_m2: float
    area_bounds: Bounds
    window: GridWindow
    coverage: TerrainCoverage
    # The region (ISO 3166-2) the search placed the area in: its water law applies.
    region: str


@dataclass(slots=True)
class _Job:
    state: JobState
    failure: ParcelFailure | None = None
    detail: str | None = None
    analysis: AreaAnalysis | None = None
    task: asyncio.Task[None] | None = None


def _disc(x: float, y: float, radius: float) -> Geometry:
    ring = [
        [
            x + radius * math.cos(2 * math.pi * k / _DISC_VERTICES),
            y + radius * math.sin(2 * math.pi * k / _DISC_VERTICES),
        ]
        for k in range(_DISC_VERTICES)
    ]
    ring.append(ring[0])
    return {"type": "Polygon", "coordinates": [ring]}


def _rank(validation: DomainValidation) -> tuple[bool, int]:
    return (validation.state in MEASURED, validation.productive)


def _ring_area(ring: list[list[float]]) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in pairwise(ring)) / 2)


class ParcelMapService:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        root: Path,
        executor: Executor,
        legal: LegalService,
        clock: Clock = utc_now,
        band_reader: BandReader = read_band,
    ) -> None:
        self._inputs = InputFetcher(client, settings, cache, clock)
        self._vegetation = VegetationFetcher(client, self._inputs, band_reader)
        self._soil = SoilFetcher(client, self._inputs, settings, band_reader)
        self._old_wells = OldWellReader(client, settings, cache, clock)
        self._iryda = IrydaReader(client, settings, cache, clock)
        self._registered = RegisteredWellReader(self._inputs, settings)
        self._legal = legal
        self._settings = settings
        self._parcel = settings.parcel
        self._root = settings.parcel.jobs.output_path(root)
        self._national_root = settings.national.build.output_path(root)
        self._levels_path = settings.piezometry.output_path(root)
        self._executor = executor
        self._clock = clock
        self._jobs: dict[str, _Job] = {}
        self._slots = asyncio.Semaphore(settings.parcel.jobs.workers)
        self._fingerprint = "|".join(
            (
                __version__,
                settings.parcel.model_dump_json(),
                settings.model.model_dump_json(),
                settings.legal.model_dump_json(),
                settings.national.datasets.model_dump_json(),
                settings.piezometry.model_dump_json(),
                settings.rain_memory.model_dump_json(),
                settings.recharge.model_dump_json(),
                settings.drilling.model_dump_json(),
                settings.soil.model_dump_json(),
                settings.comparison.model_dump_json(),
                settings.views.model_dump_json(),
                settings.composition.iryda.model_dump_json(),
                settings.materials.model_dump_json(),
                settings.section.lithology.model_dump_json(),
            )
        )

    @property
    def root(self) -> Path:
        return self._root

    async def close(self) -> None:
        """Stop the jobs still running (they are asked again after a restart)."""
        tasks = [job.task for job in self._jobs.values() if job.task and not job.task.done()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def _data_stamp(self) -> str:
        """When the national map was rendered and the levels imported, as file times."""
        stamps = []
        for path in (map_path(self._national_root), self._levels_path):
            try:
                stamps.append(str(path.stat().st_mtime_ns))
            except FileNotFoundError:
                stamps.append("-")
        return ",".join(stamps)

    def area_id(self, area: AreaOfInterest) -> str:
        content = f"{self._fingerprint}|{self._data_stamp()}|{area.geometry.model_dump_json()}"
        return hashlib.sha256(content.encode()).hexdigest()[:_ID_LENGTH]

    def plan(self, area: AreaOfInterest) -> AreaPlan:
        """The area's grid in its local CRS; raises ParcelError when it is too large or
        outside the terrain coverage."""
        parcel = self._parcel
        crs = area.centre_local.crs
        if isinstance(area.geometry, PointGeometry):
            lon, lat = area.geometry.coordinates
            x, y = transform_xy(lon, lat, _LON_LAT, crs)
            disc = _disc(x, y, parcel.point_radius_m)
            shapes = [disc]
            area_m2 = _ring_area(disc["coordinates"][0])
        else:
            shapes = [
                transform_geometry(
                    {"type": "Polygon", "coordinates": [list(map(list, r)) for r in polygon]},
                    _LON_LAT,
                    crs,
                )
                for polygon in area.geometry.coordinates
            ]
            area_m2 = area.area_m2 or sum(_ring_area(s["coordinates"][0]) for s in shapes)
        bounds = geometry_bounds(shapes)
        window = window_around(crs, parcel.resolution_m, buffered(bounds, parcel.buffer_m))
        cells = window.width * window.height
        if cells > parcel.max_cells:
            raise ParcelError(
                ParcelFailure.TOO_LARGE,
                f"the area needs {cells} cells of {parcel.resolution_m:g} m with its buffer; "
                f"the most is {parcel.max_cells}",
            )
        grid = self._settings.national.grid_of_region(area.region_code)
        coverage = parcel.terrain.coverages[grid.id]
        west, south, east, north = transform_bounds(bounds, crs, coverage.crs)
        c_west, c_south, c_east, c_north = coverage.extent
        if not (west < c_east and c_west < east and south < c_north and c_south < north):
            raise ParcelError(
                ParcelFailure.OUTSIDE_COVERAGE,
                f"the area lies outside the terrain coverage {coverage.coverage}",
            )
        return AreaPlan(
            area_id=self.area_id(area),
            label=area.label,
            area=shapes,
            area_m2=area_m2,
            area_bounds=bounds,
            window=window,
            coverage=coverage,
            region=area.region_code,
        )

    def _answer(self, area_id: str, job: _Job) -> ParcelJob:
        return ParcelJob(
            id=area_id,
            state=job.state,
            failure=job.failure,
            detail=job.detail,
            poll_after_s=self._parcel.jobs.poll_after_s,
            analysis=job.analysis,
        )

    async def _finished(self, area_id: str) -> AreaAnalysis | None:
        try:
            return await asyncio.to_thread(read_analysis, self._root, area_id)
        except ValueError as exc:
            raise ParcelError(ParcelFailure.UNREADABLE, str(exc)) from exc

    async def submit(self, area: AreaOfInterest) -> ParcelJob:
        """The area's job: its finished result, the one queued or running, or a new one."""
        plan = self.plan(area)
        area_id = plan.area_id
        job = self._jobs.get(area_id)
        if job is not None and job.state in (JobState.QUEUED, JobState.RUNNING):
            return self._answer(area_id, job)
        if job is None or job.state is not JobState.DONE:
            finished = await self._finished(area_id)
            if finished is not None:
                job = _Job(state=JobState.DONE, analysis=finished)
            else:
                job = _Job(state=JobState.QUEUED)
                job.task = asyncio.create_task(self._run(plan, job))
            self._jobs[area_id] = job
        if job.analysis is not None and job.analysis.label != plan.label:
            # The same outline asked for under another name (a farm renamed): the map is
            # the same, its name is the one just given.
            job.analysis = job.analysis.model_copy(update={"label": plan.label})
            await asyncio.to_thread(write_analysis, self._root, job.analysis)
        return self._answer(area_id, job)

    async def job(self, area_id: str) -> ParcelJob:
        job = self._jobs.get(area_id)
        if job is None:
            finished = await self._finished(area_id)
            if finished is None:
                raise ParcelError(ParcelFailure.UNKNOWN_JOB, f"no job {area_id!r}")
            job = _Job(state=JobState.DONE, analysis=finished)
            self._jobs[area_id] = job
        return self._answer(area_id, job)

    async def _run(self, plan: AreaPlan, job: _Job) -> None:
        async with self._slots:
            job.state = JobState.RUNNING
            try:
                spec = await self._prepare(plan)
                loop = asyncio.get_running_loop()
                analysis = await loop.run_in_executor(self._executor, compute_parcel, spec)
                analysis = await self._assessed(analysis, plan.region)
            except InputFailure as exc:
                _log.warning("area %s: %s", plan.area_id, exc.detail)
                job.state = JobState.FAILED
                job.failure = (
                    ParcelFailure.UPSTREAM_TIMEOUT if exc.timeout else ParcelFailure.UPSTREAM_ERROR
                )
                job.detail = exc.detail
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # a worker's failure is reported, not fatal
                _log.exception("area %s: computing failed", plan.area_id)
                job.state = JobState.FAILED
                job.failure = ParcelFailure.COMPUTING_FAILED
                job.detail = f"computing failed: {exc}"
            else:
                job.state = JobState.DONE
                job.analysis = analysis

    async def _assessed(self, analysis: AreaAnalysis, region: str) -> AreaAnalysis:
        """The analysis with its candidates' legal status, written over the computed one.
        A failure of the filter itself leaves them "not evaluated", never the map lost."""
        try:
            assessed = await self._legal.candidates(analysis, region)
        except Exception:  # the map stands without its legal status
            _log.exception("area %s: the legal filter failed", analysis.id)
            return analysis
        await asyncio.to_thread(write_analysis, self._root, assessed)
        return assessed

    async def _prepare(self, plan: AreaPlan) -> ParcelJobSpec:
        """Download everything the area needs; raises InputFailure."""
        inputs = self._inputs
        national = self._settings.national.datasets
        parcel = self._parcel
        window = plan.window
        crs = window.crs
        area_bounds = plan.area_bounds

        def arcgis(
            service: str, path: str, bounds: Bounds, fields: list[str], page_size: int
        ) -> Awaitable[tuple[Features, list[Fetched]]]:
            return inputs.arcgis(service, path, bounds, crs, fields, page_size)

        features = asyncio.gather(
            inputs.arcgis(
                national.permeability.service,
                national.permeability.path,
                window.bounds,
                crs,
                [national.permeability.class_field, national.permeability.label_field],
                national.permeability.page_size,
                national.permeability.generalise_m,
            ),
            inputs.bodies(national.groundwater_bodies, window.bounds, crs),
            arcgis(
                national.water_points.service,
                national.water_points.path,
                buffered(area_bounds, parcel.water_points_radius_m),
                old_well_fields(self._settings),
                national.water_points.page_size,
            ),
            arcgis(
                parcel.faults.service,
                parcel.faults.path,
                window.bounds,
                [parcel.faults.type_field],
                parcel.faults.page_size,
            ),
            arcgis(
                parcel.bedding.service,
                parcel.bedding.path,
                buffered(area_bounds, parcel.bedding.max_distance_m),
                [parcel.bedding.kind_field, parcel.bedding.dip_field],
                parcel.bedding.page_size,
            ),
        )
        rasters = asyncio.gather(
            inputs.terrain(
                parcel.terrain.service,
                plan.coverage,
                parcel.terrain.window_m,
                parcel.terrain.overlap_m,
                window.bounds,
                crs,
            ),
            inputs.soil(national.soil, window.bounds, crs),
        )
        validations = await asyncio.to_thread(self._validations, area_bounds, crs)
        (
            (permeability, bodies, points, faults, bedding),
            (terrain, soil),
            vegetation,
            (profile, surface, past_water, lithology),
        ) = await asyncio.gather(
            features,
            rasters,
            self._detailed_vegetation(window, validations),
            self._context(plan),
        )
        levels = await asyncio.to_thread(read_piezometry, self._levels_path)
        piezometry = self._settings.piezometry
        piezometers = (
            []
            if levels is None
            else await asyncio.to_thread(piezometer_points, levels, crs, area_bounds, piezometry)
        )
        (old_wells, _), institute, registered = await asyncio.gather(
            self._old_wells.near(points[0], area_bounds, crs),
            self._iryda.near(area_bounds, crs, self._settings.composition.iryda.asked),
            self._registered.near(plan.area, area_bounds, crs),
        )
        sources = {
            "permeability": inputs.source(
                national.permeability.service, national.permeability.detail, permeability[1]
            ),
            "terrain": inputs.source(parcel.terrain.service, parcel.terrain.detail, terrain[1]),
            "soil": inputs.source(national.soil.service, national.soil.detail, soil[1]),
            "groundwater_bodies": inputs.source(
                national.groundwater_bodies.service, national.groundwater_bodies.detail, bodies[1]
            ),
            "water_points": inputs.source(
                national.water_points.service, national.water_points.detail, points[1]
            ),
            "faults": inputs.source(parcel.faults.service, parcel.faults.detail, faults[1]),
            "bedding": inputs.source(parcel.bedding.service, parcel.bedding.detail, bedding[1]),
        }
        if vegetation is not None:
            sources["vegetation"] = self._vegetation_source(vegetation)
        failures: dict[str, str] = {}
        if isinstance(profile, InputFailure):
            failures[SOIL_PROFILE] = profile.detail
        else:
            sources[SOIL_PROFILE] = self._soil.source(profile.fetched)
        if isinstance(surface, InputFailure):
            failures[SURFACE_WATER] = surface.detail
        else:
            surface_water = self._settings.soil.surface_water
            sources[SURFACE_WATER] = inputs.source(
                surface_water.service, surface_water.detail, [surface[1]]
            )
        if isinstance(past_water, InputFailure):
            failures[PAST_WATER] = past_water.detail
        else:
            sources[PAST_WATER] = inputs.source(
                national.past_water.service, national.past_water.detail, past_water[1]
            )
        if isinstance(lithology, InputFailure):
            failures[LITHOLOGY] = lithology.detail
        else:
            dataset = self._settings.section.lithology
            sources[LITHOLOGY] = inputs.source(dataset.service, dataset.detail, lithology[1])
        return ParcelJobSpec(
            root=self._root,
            area_id=plan.area_id,
            label=plan.label,
            area=plan.area,
            area_m2=plan.area_m2,
            window=window,
            built_at=self._clock(),
            parcel=parcel,
            national=self._settings.national,
            model=self._settings.model,
            piezometry=self._settings.piezometry,
            rain_memory=self._settings.rain_memory,
            drilling=self._settings.drilling,
            legal=self._settings.legal.texts,
            metres_per_scale_unit=self._settings.regional.rule.metres_per_scale_unit,
            sources=sources,
            validations=validations,
            piezometers=piezometers,
            levels=None if levels is None else levels.source_map(),
            old_wells=old_wells,
            old_boreholes=old_boreholes(institute, plan.area, self._settings),
            registered_wells=registered.facts,
            known_water=known_water(
                piezometers,
                old_wells,
                institute,
                registered.wells,
                plan.area,
                crs,
                self._settings,
            ),
            soil=self._settings.soil,
            comparison=self._settings.comparison,
            materials=self._settings.materials,
            lithology=self._settings.section.lithology,
            views=self._settings.views,
            recharge=self._settings.recharge,
            recharge_source=recharge_source(self._settings),
            config_dir=CONFIG_DIR,
            context_failures=failures,
            inputs=ParcelInputs(
                permeability=permeability[0],
                terrain=terrain[0],
                soil=soil[0],
                groundwater_bodies=bodies[0],
                water_points=points[0],
                faults=faults[0],
                bedding=bedding[0],
                vegetation=None if vegetation is None else vegetation.composites,
                irrigated_share=None if vegetation is None else vegetation.irrigated_share,
                soil_profile=None if isinstance(profile, InputFailure) else profile.windows,
                surface_water=None if isinstance(surface, InputFailure) else surface[0],
                past_water=None if isinstance(past_water, InputFailure) else past_water[0],
                lithology=None if isinstance(lithology, InputFailure) else lithology[0],
            ),
        )

    async def _context(
        self, plan: AreaPlan
    ) -> tuple[
        SoilDownload | InputFailure,
        tuple[bytes, Fetched] | InputFailure,
        tuple[list[PastWaterPoint], list[Fetched]] | InputFailure,
        tuple[Features, list[Fetched]] | InputFailure,
    ]:
        """The soil profile's coverages over the area, the surface water over its window
        (decision 0047), the places named for water around it (0048) and the geological
        map's units under it (0060): a failure is kept as the reason, never fatal. A
        past-water criterion a domain admitted is then missing there, and says so."""

        async def kept[T](read: Awaitable[T]) -> T | InputFailure:
            try:
                return await read
            except InputFailure as exc:
                _log.warning("area %s: context not read: %s", plan.area_id, exc.detail)
                return exc

        crs = plan.window.crs
        lithology = self._settings.section.lithology
        return await asyncio.gather(
            kept(self._soil.profile_stack(plan.area_bounds, crs)),
            kept(self._soil.surface_water(plan.window)),
            kept(
                read_past_water(
                    self._inputs,
                    self._settings.national.datasets.past_water,
                    buffered(plan.area_bounds, self._parcel.past_water.radius_m),
                    crs,
                )
            ),
            kept(
                self._inputs.arcgis(
                    lithology.service,
                    lithology.path,
                    plan.area_bounds,
                    crs,
                    [lithology.label_field],
                    lithology.page_size,
                )
            ),
        )

    def _vegetation_dataset(self) -> VegetationDataset:
        """The national composite's recipe, read at the detailed map's resolution."""
        national = self._settings.national.datasets.vegetation
        detailed = self._parcel.vegetation
        irrigation = national.irrigation.model_copy(
            update={"raster_px": detailed.irrigation_raster_px}
        )
        return national.model_copy(
            update={"read_cell_m": detailed.read_cell_m, "irrigation": irrigation}
        )

    async def _detailed_vegetation(
        self, window: GridWindow, validations: dict[str, DomainValidation]
    ) -> VegetationInput | None:
        """The vegetation around the area, or None when no domain near it admitted the
        criterion (it is then not part of the model there, and nothing is read)."""
        gated = {
            c.id for c in self._settings.model.gated if c.variable is Variable.VEGETATION_ANOMALY
        }
        if not any(gated & v.admitted for v in validations.values()):
            return None
        dataset = self._vegetation_dataset()
        return await self._vegetation.fetch(dataset, window, self._clock().date(), clip=True)

    def _vegetation_source(self, vegetation: VegetationInput) -> InputSource:
        """Dated by its oldest answer; its edition is the last summer composited."""
        dataset = self._settings.national.datasets.vegetation
        detail = dataset.detail.model_copy(update={"edition": vegetation.summers[-1]})
        return self._inputs.source(dataset.pixels_service, detail, vegetation.fetched)

    def _validations(self, bounds: Bounds, crs: str) -> dict[str, DomainValidation]:
        """Per domain, the national map's validation from the regions that overlap the
        area: a measured one before an unmeasured one, then the most productive wells.
        Blocks; an unreadable national map counts as none (its domains: not validated)."""
        west, south, east, north = transform_bounds(bounds, crs, _LON_LAT)
        try:
            manifests = read_manifests(self._national_root)
        except ValueError:
            _log.warning("the national map cannot be read: its validation is not used")
            return {}
        best: dict[str, DomainValidation] = {}
        for manifest in manifests:
            m_west, m_south, m_east, m_north = manifest.bbox
            if not (m_west < east and west < m_east and m_south < north and south < m_north):
                continue
            for validation in manifest.validation:
                held = best.get(validation.domain)
                if held is None or _rank(validation) > _rank(held):
                    best[validation.domain] = validation
        return best

    async def analysis(self, area_id: str) -> AreaAnalysis:
        """The finished analysis; raises ParcelError while it is not done."""
        return await self._done(area_id)

    async def _done(self, area_id: str) -> AreaAnalysis:
        job = await self.job(area_id)
        if job.analysis is None:
            raise ParcelError(ParcelFailure.NOT_READY, f"the job {area_id} is {job.state}")
        return job.analysis

    async def outline(self, area_id: str) -> list[dict[str, Any]] | None:
        """A finished area's outline (polygons in its grid's CRS), None when it was not
        kept; raises ParcelError."""
        await self._done(area_id)
        try:
            return await asyncio.to_thread(read_outline, self._root, area_id)
        except ValueError as exc:
            raise ParcelError(ParcelFailure.UNREADABLE, str(exc)) from exc

    async def explain(self, area_id: str, lon: float, lat: float) -> ParcelExplanation:
        analysis = await self._done(area_id)
        try:
            manifest = await asyncio.to_thread(read_manifest, self._root, area_id)
        except ValueError as exc:
            raise ParcelError(ParcelFailure.UNREADABLE, str(exc)) from exc
        if manifest is None:
            raise ParcelError(ParcelFailure.UNREADABLE, f"the grid of {area_id} is missing")
        estimate = await asyncio.to_thread(estimate_at, self._root, manifest, lon, lat)
        if estimate is None:
            raise ParcelError(ParcelFailure.OUTSIDE_GRID, "the point lies outside the area")
        spot = (
            None
            if analysis.comparison is None
            else await asyncio.to_thread(
                compared_at, self._root, manifest, analysis.comparison, lon, lat
            )
        )
        chance = (
            None
            if analysis.chance is None
            else await asyncio.to_thread(chance_at, self._root, manifest, analysis.chance, lon, lat)
        )
        return ParcelExplanation(
            longitude=lon,
            latitude=lat,
            area_id=area_id,
            cell_m=analysis.cell_m,
            built_at=analysis.built_at,
            estimate=estimate,
            spot=spot,
            chance=chance,
        )

    async def soil(self, area_id: str, lon: float, lat: float) -> SoilProfile:
        """The soil profile at a point of the area, with the geological map's unit under
        it; raises ParcelError (CONTEXT_UNAVAILABLE when the soil was not read)."""
        analysis = await self._done(area_id)
        source = analysis.sources.get(SOIL_PROFILE)
        if source is None:
            gap = next(
                (c for c in analysis.context if c.layer_id == self._settings.soil.layer.id),
                None,
            )
            detail = gap.detail if gap is not None and gap.detail else "it was not read"
            raise ParcelError(ParcelFailure.CONTEXT_UNAVAILABLE, f"the soil of this area: {detail}")
        profile = await profile_at(self._root, area_id, lon, lat, source, self._settings)
        below = await self._soil.below(lon, lat, analysis.crs)
        return profile.model_copy(update={"below": below})

    async def past_water(self, area_id: str) -> PastWater:
        """The places named for water around the area (decision 0048); raises ParcelError
        (CONTEXT_UNAVAILABLE when they were not read)."""
        analysis = await self._done(area_id)
        try:
            found = await asyncio.to_thread(read_past_water_file, self._root, area_id)
        except ValueError as exc:
            raise ParcelError(ParcelFailure.UNREADABLE, str(exc)) from exc
        if found is None:
            layer_id = self._parcel.past_water.layer_id
            gap = next((c for c in analysis.context if c.layer_id == layer_id), None)
            detail = gap.detail if gap is not None and gap.detail else "they were not read"
            raise ParcelError(
                ParcelFailure.CONTEXT_UNAVAILABLE, f"the places named for water: {detail}"
            )
        return found

    async def elevation_tile(self, area_id: str, z: int, x: int, y: int) -> bytes:
        """A Terrarium elevation tile of the area's window, for the 3D view."""
        relief = self._parcel.relief
        if not (relief.min_zoom <= z <= relief.max_zoom and tile_exists(z, x, y)):
            raise ParcelError(ParcelFailure.OUTSIDE_GRID, f"no elevation tile {z}/{x}/{y}")
        await self._done(area_id)
        path = dem_path(self._root, area_id)
        try:
            grid, transform, crs = await asyncio.to_thread(read_bands, path, ["elevation_m"])
        except (ValueError, OSError) as exc:
            raise ParcelError(
                ParcelFailure.UNREADABLE, f"the terrain of {area_id} is missing: {exc}"
            ) from exc
        return await asyncio.to_thread(
            elevation_tile, grid["elevation_m"], transform, crs, z, x, y, relief.tile_size
        )

    async def image(self, area_id: str, layer_id: str) -> bytes:
        """A layer's image; a transparent pixel when the layer has no value in the area."""
        settings = self._settings
        own = {settings.comparison.layer.id}
        own |= {layer.id for layer in (*settings.views.layers, *settings.soil.layers)}
        if layer_id not in self._parcel.layers and layer_id not in own:
            raise ParcelError(ParcelFailure.UNKNOWN_LAYER, f"no layer {layer_id!r}")
        await self._done(area_id)
        path = image_path(self._root, area_id, layer_id)
        try:
            return await asyncio.to_thread(path.read_bytes)
        except FileNotFoundError:
            return transparent_png(1)


__all__ = ["AreaPlan", "ParcelMapService"]
