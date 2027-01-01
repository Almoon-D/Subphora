# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The interpretive cross-section under a drawn line (MASTER_PLAN §4.4).

- The line is straight, from its first point to its second, both in one territory of
  ``search.yaml``; it is measured in that place's projected CRS and must lie inside the
  terrain coverage of its national grid.
- Its inputs are downloaded through the catalogue client and the file cache: the detailed
  map's terrain (MDT05) and MAGNA structure (faults, bedding), MAGNA lithology, the
  national water points and groundwater bodies; the imported piezometric levels are read
  from disk. A failing service fails the section and says which.
- The geometry and confidence are the model's (``model.section``), computed off the event
  loop.
"""

import asyncio
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from subphora.config import Settings
from subphora.config.search import Territory
from subphora.config.section import SectionSettings
from subphora.countries.es import local_crs
from subphora.domain.block import (
    BlockBorehole,
    BlockColumn,
    BlockError,
    BlockFailure,
    BlockUnit,
    BlockWater,
    SubsurfaceBlock,
)
from subphora.domain.composition import Composition, CompositionColumn
from subphora.domain.depth import LevelsSource
from subphora.domain.layers import LayerDetail
from subphora.domain.old_wells import OldWellLevels
from subphora.domain.parcels import Position
from subphora.domain.section import (
    CrossSection,
    FaultCrossing,
    ProfilePoint,
    SectionError,
    SectionFailure,
    SectionGap,
    SurfaceUnit,
    WaterTablePoint,
)
from subphora.domain.soil import SoilProfile
from subphora.domain.views import KnownWater
from subphora.domain.wells import WellRecord
from subphora.geo.grid import (
    Bounds,
    GridWindow,
    buffered,
    geometry_bounds,
    transform_bounds,
    transform_xy,
    window_around,
)
from subphora.geo.raster import FloatGrid, Resampling, burn
from subphora.model import PiezometerPoint, depth_at
from subphora.model.drought import drought_outlook
from subphora.model.section import (
    BeddingPoint,
    BoreholePoint,
    Line,
    columns_of,
    contacts_of,
    inside_rings,
    place_bedding,
    select_boreholes,
    surface_units,
)
from subphora.model.trend import depth_scenario
from subphora.services.composition import Composer, LogReader, Logs, stretches, well_id
from subphora.services.ground_cover import (
    Constructions,
    block_wells,
    read_constructions,
)
from subphora.services.inputs import Features, InputFailure, InputFetcher
from subphora.services.iryda import IrydaReader, joined
from subphora.services.national_compute import body_grid, warped
from subphora.services.old_wells import OldWellReader
from subphora.services.parcel_compute import line_vertices
from subphora.services.piezometry import piezometer_points
from subphora.sources import CatalogueClient
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now
from subphora.store.piezometry import read_piezometry

_LON_LAT = "EPSG:4326"
# Region code for a grid that lists no regions (local_crs only tells the Canaries apart).
_ANY_REGION = "ES"
_ABSENT = -1
# A line split into whole columns: the column a hair narrower, so rounding never drops one.
_SLACK = 1e-9


def _widened(box: Bounds, least: float) -> Bounds:
    """The box grown about its centre so neither side is shorter than ``least``."""
    west, south, east, north = box
    half_x = max(east - west, least) / 2
    half_y = max(north - south, least) / 2
    x, y = (west + east) / 2, (south + north) / 2
    return x - half_x, y - half_y, x + half_x, y + half_y


@dataclass(frozen=True, slots=True)
class _BlockPlan:
    area_id: str
    box: Bounds
    columns_x: int
    rows_y: int
    spacing_x: float
    spacing_y: float
    rings: list[tuple[tuple[tuple[float, float], ...], ...]]
    soil: SoilProfile | None
    known: KnownWater | None
    own_wells: Sequence[WellRecord]
    constructions: Constructions


@dataclass(frozen=True, slots=True)
class _Downloaded:
    terrain: list[bytes]
    lithology: Features
    faults: Features
    bedding: Features
    bodies: Features
    # The water points as boreholes, each with its log where one was read.
    boreholes: list[BoreholePoint]
    logs: Logs
    old_wells: OldWellLevels | None


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return None if math.isnan(number) else number


def _sample(grid: FloatGrid, window: GridWindow, x: float, y: float) -> float | None:
    cell = window.cell_of(x, y)
    if cell is None:
        return None
    value = float(grid[cell])
    return None if math.isnan(value) else value


def _label_at(units: list[SurfaceUnit], distance: float) -> str | None:
    return next((u.label for u in units if u.from_m <= distance <= u.to_m), None)


def _log_gaps(composition: Composition, logs: Logs) -> list[SectionGap]:
    gaps = [] if composition.logs_used else [SectionGap.NO_BOREHOLE_LOGS]
    return gaps if logs.complete else [*gaps, SectionGap.LOGS_INCOMPLETE]


def borehole_points(features: Features, settings: Settings) -> list[BoreholePoint]:
    dataset = settings.national.datasets.water_points
    boreholes = settings.section.boreholes
    logs = settings.composition.logs
    found = []
    for feature in features:
        properties = feature.get("properties") or {}
        kind = _text(properties.get(dataset.kind_field))
        depth = _number(properties.get(boreholes.depth_field))
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if (
            kind in dataset.exclude_kinds
            or not kind
            or depth is None
            or depth <= 0
            or geometry.get("type") != "Point"
            or not isinstance(coordinates, list)
            or len(coordinates) < 2
        ):
            continue
        ground = _number(properties.get(boreholes.ground_field))
        found.append(
            BoreholePoint(
                x=float(coordinates[0]),
                y=float(coordinates[1]),
                kind=kind,
                depth_m=depth,
                # 0 is the inventory's blank, not sea level.
                ground_m=ground if ground else None,
                id=well_id(
                    properties.get(logs.sheet_field),
                    properties.get(logs.octant_field),
                    properties.get(logs.point_field),
                ),
            )
        )
    return found


class SectionService:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        root: Path,
        clock: Clock = utc_now,
    ) -> None:
        self._inputs = InputFetcher(client, settings, cache, clock)
        self._logs = LogReader(client, settings, cache, clock)
        self._iryda = IrydaReader(client, settings, cache, clock)
        self._old_wells = OldWellReader(client, settings, cache, clock)
        self._settings = settings
        self._levels_path = settings.piezometry.output_path(root)
        self._clock = clock

    def _territory(self, lon: float, lat: float) -> Territory | None:
        for territory in self._settings.search.territories:
            west, south, east, north = territory.bbox
            if west <= lon <= east and south <= lat <= north:
                return territory
        return None

    def _grid_of(self, territory: Territory) -> Any:
        national = self._settings.national
        return next((g for g in national.grids if territory.id in g.territories), national.grids[0])

    def _line(self, start: Position, end: Position) -> tuple[Line, str, str]:
        """The line in its local CRS, and its national grid's id; raises SectionError."""
        first, second = self._territory(*start), self._territory(*end)
        if first is None or second is None or first.id != second.id:
            raise SectionError(
                SectionFailure.OUTSIDE_TERRITORY, "both ends must lie in one territory of Spain"
            )
        grid = self._grid_of(first)
        region = grid.regions[0] if grid.regions else _ANY_REGION
        crs = local_crs(region, (start[0] + end[0]) / 2)
        x0, y0 = transform_xy(start[0], start[1], _LON_LAT, crs)
        x1, y1 = transform_xy(end[0], end[1], _LON_LAT, crs)
        line = Line(x0, y0, x1, y1)
        section = self._settings.section
        if line.length < section.min_length_m:
            raise SectionError(
                SectionFailure.TOO_SHORT,
                f"the line is {line.length:.0f} m; the least is {section.min_length_m:g} m",
            )
        if line.length > section.max_length_m:
            raise SectionError(
                SectionFailure.TOO_LONG,
                f"the line is {line.length:.0f} m; the most is {section.max_length_m:g} m",
            )
        return line, crs, grid.id

    async def section(self, start: Position, end: Position) -> CrossSection:
        line, crs, grid_id = self._line(start, end)
        settings = self._settings
        parcel, section = settings.parcel, settings.section
        coverage = parcel.terrain.coverages[grid_id]
        box: Bounds = (
            min(line.x0, line.x1),
            min(line.y0, line.y1),
            max(line.x0, line.x1),
            max(line.y0, line.y1),
        )
        west, south, east, north = transform_bounds(box, crs, coverage.crs)
        c_west, c_south, c_east, c_north = coverage.extent
        if not (c_west <= west and east <= c_east and c_south <= south and north <= c_north):
            raise SectionError(
                SectionFailure.OUTSIDE_COVERAGE,
                f"the line leaves the terrain coverage {coverage.coverage}",
            )
        window = window_around(crs, section.sample_m, buffered(box, 2 * section.sample_m))
        try:
            downloaded, sources = await self._download(window, box, crs, coverage)
        except InputFailure as exc:
            failure = (
                SectionFailure.UPSTREAM_TIMEOUT if exc.timeout else SectionFailure.UPSTREAM_ERROR
            )
            raise SectionError(failure, exc.detail) from exc
        levels = await asyncio.to_thread(read_piezometry, self._levels_path)
        piezometers = (
            []
            if levels is None
            else await asyncio.to_thread(piezometer_points, levels, crs, box, settings.piezometry)
        )
        return await asyncio.to_thread(
            self._compute,
            line,
            start,
            end,
            window,
            downloaded,
            sources,
            piezometers,
            None if levels is None else levels.source_map(),
        )

    async def block(
        self,
        area_id: str,
        crs: str,
        bbox: tuple[float, float, float, float],
        outline: list[dict[str, Any]] | None,
        soil: SoilProfile | None,
        known: KnownWater | None = None,
        own_wells: Sequence[WellRecord] = (),
    ) -> SubsurfaceBlock:
        """The interpretive block under a finished detailed map (decision 0051): its
        outline (polygons in ``crs``; None: the grid's box ``bbox`` in degrees) cut by
        west-to-east sections, with the ``known`` and the owner's wells inside it; raises
        BlockError."""
        settings = self._settings
        section, block = settings.section, settings.section.block
        rings = [
            tuple(tuple((float(x), float(y)) for x, y, *_ in ring) for ring in p["coordinates"])
            for p in outline or []
        ]
        box = geometry_bounds(outline or []) if rings else transform_bounds(bbox, _LON_LAT, crs)
        west, south, east, north = _widened(box, block.min_side_m)
        width, height = east - west, north - south
        if max(width, height) > block.max_side_m:
            raise BlockError(
                BlockFailure.TOO_LARGE,
                f"the area spans {width:.0f} x {height:.0f} m; the block covers at most "
                f"{block.max_side_m:g} m a side",
            )
        spacing = max(section.column_m, max(width, height) / block.max_columns)
        columns_x = max(1, math.floor(width / spacing))
        rows_y = max(1, math.floor(height / spacing))
        spacing_x, spacing_y = width / columns_x, height / rows_y
        centre_lon, centre_lat = transform_xy((west + east) / 2, (south + north) / 2, crs, _LON_LAT)
        territory = self._territory(centre_lon, centre_lat)
        if territory is None:
            raise BlockError(BlockFailure.OUTSIDE_COVERAGE, "the area lies outside Spain")
        coverage = settings.parcel.terrain.coverages[self._grid_of(territory).id]
        c_west, c_south, c_east, c_north = coverage.extent
        g_west, g_south, g_east, g_north = transform_bounds(
            (west, south, east, north), crs, coverage.crs
        )
        if not (
            c_west <= g_west and g_east <= c_east and c_south <= g_south and g_north <= c_north
        ):
            raise BlockError(
                BlockFailure.OUTSIDE_COVERAGE,
                f"the area leaves the terrain coverage {coverage.coverage}",
            )
        box = (west, south, east, north)
        window = window_around(crs, section.sample_m, buffered(box, 2 * section.sample_m))
        try:
            (downloaded, sources), constructions = await asyncio.gather(
                self._download(window, box, crs, coverage),
                read_constructions(self._inputs, block.constructions, box, crs),
            )
        except InputFailure as exc:
            failure = BlockFailure.UPSTREAM_TIMEOUT if exc.timeout else BlockFailure.UPSTREAM_ERROR
            raise BlockError(failure, exc.detail) from exc
        levels = await asyncio.to_thread(read_piezometry, self._levels_path)
        piezometers = (
            []
            if levels is None
            else await asyncio.to_thread(piezometer_points, levels, crs, box, settings.piezometry)
        )
        if constructions.fetched:
            sources["constructions"] = self._inputs.source(
                block.constructions.service, block.constructions.detail, constructions.fetched
            )
        plan = _BlockPlan(
            area_id,
            box,
            columns_x,
            rows_y,
            spacing_x,
            spacing_y,
            rings,
            soil,
            known,
            own_wells,
            constructions,
        )
        return await asyncio.to_thread(
            self._compute_block,
            plan,
            window,
            downloaded,
            sources,
            piezometers,
            None if levels is None else levels.source_map(),
        )

    def _compute_block(
        self,
        plan: _BlockPlan,
        window: GridWindow,
        downloaded: _Downloaded,
        sources: dict[str, Any],
        piezometers: list[PiezometerPoint],
        levels: dict[str, LevelsSource] | None,
    ) -> SubsurfaceBlock:
        settings = self._settings
        west, south, east, _north = plan.box
        # The sections' columns are as wide as the block's (the line spans whole columns).
        widened = settings.section.model_copy(update={"column_m": plan.spacing_x * (1 - _SLACK)})
        ground_grid = self._ground(window, downloaded)
        codes, categories = body_grid(
            window, downloaded.bodies, settings.national.datasets.groundwater_bodies, settings.model
        )
        labels: dict[str | None, int] = {}
        columns: list[BlockColumn] = []
        composed: list[CompositionColumn | None] = []
        gaps: set[SectionGap] = set()
        used: set[str] = set()
        rows = math.ceil(widened.depth_m / widened.row_m)
        any_units = any_bedding = False
        for row in range(plan.rows_y):
            y = south + (row + 0.5) * plan.spacing_y
            line = Line(west, y, east, y)
            cut = self._assemble(
                line,
                transform_xy(west, y, window.crs, _LON_LAT),
                transform_xy(east, y, window.crs, _LON_LAT),
                window,
                downloaded,
                sources,
                [],
                None,
                ground_grid,
                widened,
            )
            composed += cut.composition.columns[: plan.columns_x]
            composition = cut.composition
            any_units = any_units or bool(cut.units)
            any_bedding = any_bedding or bool(cut.bedding)
            if SectionGap.GROUND_INCOMPLETE in cut.gaps:
                gaps.add(SectionGap.GROUND_INCOMPLETE)
            index = {u.index: labels.setdefault(u.label, len(labels)) for u in cut.units}
            for k, column in enumerate(cut.columns[: plan.columns_x]):
                x = west + column.distance_m
                water, sources_used = self._block_water(
                    x,
                    y,
                    window,
                    codes,
                    categories,
                    ground_grid,
                    piezometers,
                    levels,
                    downloaded.old_wells,
                )
                used.update(sources_used)
                cells = column.cells[:rows]
                columns.append(
                    BlockColumn(
                        row=row,
                        column=k,
                        x=x,
                        y=y,
                        inside=not plan.rings or inside_rings(x, y, plan.rings),
                        ground_m=column.ground_m,
                        evidence=column.evidence,
                        evidence_m=column.evidence_m,
                        reach_m=column.reach_m,
                        units=tuple(None if c.unit is None else index[c.unit] for c in cells),
                        confidence=tuple(
                            None if c.confidence is None else round(c.confidence, 3) for c in cells
                        ),
                        water=water,
                    )
                )
        columns_x = len(columns) // plan.rows_y
        composition = composition.model_copy(update={"columns": tuple(composed)})
        gaps.update(_log_gaps(composition, downloaded.logs))
        if not any_units:
            gaps.add(SectionGap.NO_UNITS)
        if not any_bedding:
            gaps.add(SectionGap.NO_BEDDING)
        boreholes = [
            BlockBorehole(
                x=b.x,
                y=b.y,
                kind=b.kind,
                depth_m=b.depth_m,
                ground_m=b.ground_m
                if b.ground_m is not None
                else _sample(ground_grid, window, b.x, b.y),
                log=b.log,
            )
            for b in downloaded.boreholes
            if west <= b.x <= east and south <= b.y <= plan.box[3] and b.depth_m > 0
        ]
        if not boreholes:
            gaps.add(SectionGap.NO_BOREHOLES)
        if all(c.water.state == "unknown" for c in columns):
            gaps.add(SectionGap.NO_WATER_TABLE)
        if not plan.constructions.complete:
            gaps.add(SectionGap.CONSTRUCTIONS_INCOMPLETE)
        thresholds = settings.model.confidence.thresholds
        trend = settings.piezometry.trend
        return SubsurfaceBlock(
            area_id=plan.area_id,
            crs=window.crs,
            built_at=self._clock(),
            bounds=plan.box,
            spacing_m=plan.spacing_x,
            row_m=widened.row_m,
            depth_m=rows * widened.row_m,
            columns_x=columns_x,
            rows_y=plan.rows_y,
            units=tuple(BlockUnit(index=i, label=label) for label, i in labels.items()),
            columns=tuple(columns),
            boreholes=tuple(boreholes),
            wells=block_wells(
                plan.known, plan.own_wells, boreholes, plan.box, window.crs, settings
            ),
            constructions=plan.constructions.found,
            outline=tuple(ring for rings in plan.rings for ring in rings),
            thresholds=(thresholds.medium, thresholds.high),
            horizons_years=tuple(trend.horizons_years),
            window_years=trend.window_years,
            min_years=trend.min_years,
            trend_interval=trend.confidence,
            soil=plan.soil,
            sources=sources,
            levels=tuple(s for key, s in (levels or {}).items() if key in used),
            gaps=tuple(g for g in SectionGap if g in gaps),
            composition=composition,
        )

    def _block_water(
        self,
        x: float,
        y: float,
        window: GridWindow,
        codes: FloatGrid,
        categories: list[Any],
        ground: FloatGrid,
        piezometers: list[PiezometerPoint],
        levels: dict[str, LevelsSource] | None,
        old_wells: OldWellLevels | None,
    ) -> tuple[BlockWater, set[str]]:
        """Session 07's water table under a column, with its piezometers' trend."""
        settings = self._settings
        code = _sample(codes, window, x, y)
        body = None if code is None or code < 0 else categories[int(code)]
        elevation = _sample(ground, window, x, y)
        depth = depth_at(
            x,
            y,
            math.nan if elevation is None else elevation,
            None if body is None else (body.cls, body.label),
            piezometers,
            settings.piezometry.water_table,
            False,
            levels,
            old=old_wells,
            old_settings=settings.piezometry.old_wells,
        )
        table = depth.water_table
        if table is None:
            return BlockWater(state="unknown", reason=depth.reason), set()
        drought = drought_outlook(
            x,
            y,
            None if body is None else body.cls,
            depth,
            piezometers,
            settings.piezometry.drought,
            settings.rain_memory,
        )
        scenario = depth_scenario(
            x, y, depth, piezometers, settings.piezometry.water_table, settings.piezometry.trend
        )
        return (
            BlockWater(
                state="estimated",
                elevation_m=table.elevation_m,
                low_m=table.low_m,
                high_m=table.high_m,
                body_label=table.body_label,
                slope_m_per_year=scenario.slope_m_per_year,
                slope_low=scenario.slope_low,
                slope_high=scenario.slope_high,
                trend_reason=scenario.reason,
                drought_drop_m=drought.drop_m,
                drought_drop_low_m=drought.drop_low_m,
                drought_drop_high_m=drought.drop_high_m,
            ),
            {s.service_id for s in depth.sources},
        )

    async def _download(
        self, window: GridWindow, box: Bounds, crs: str, coverage: Any
    ) -> tuple[_Downloaded, dict[str, Any]]:
        inputs = self._inputs
        settings = self._settings
        parcel, section, national = settings.parcel, settings.section, settings.national.datasets
        logs, iryda = settings.composition.logs, settings.composition.iryda
        lithology = section.lithology
        bedding_reach = max(section.dip_max_distance_m, section.confidence.evidence_range_m)
        (
            terrain,
            litho,
            faults,
            bedding,
            points,
            bodies,
        ) = await asyncio.gather(
            inputs.terrain(
                parcel.terrain.service,
                coverage,
                parcel.terrain.window_m,
                parcel.terrain.overlap_m,
                window.bounds,
                crs,
            ),
            inputs.arcgis(
                lithology.service,
                lithology.path,
                buffered(box, lithology.window_m),
                crs,
                [lithology.label_field],
                lithology.page_size,
            ),
            inputs.arcgis(
                parcel.faults.service,
                parcel.faults.path,
                buffered(box, section.confidence.fault_zone_m),
                crs,
                [parcel.faults.type_field],
                parcel.faults.page_size,
            ),
            inputs.arcgis(
                parcel.bedding.service,
                parcel.bedding.path,
                buffered(box, bedding_reach),
                crs,
                [
                    parcel.bedding.kind_field,
                    parcel.bedding.dip_field,
                    section.bedding_direction_field,
                ],
                parcel.bedding.page_size,
            ),
            inputs.arcgis(
                national.water_points.service,
                national.water_points.path,
                buffered(
                    box,
                    max(
                        section.boreholes.max_distance_m,
                        logs.max_distance_m,
                        settings.piezometry.old_wells.max_distance_m,
                    ),
                ),
                crs,
                [
                    national.water_points.kind_field,
                    section.boreholes.depth_field,
                    section.boreholes.ground_field,
                    logs.sheet_field,
                    logs.octant_field,
                    logs.point_field,
                ],
                national.water_points.page_size,
            ),
            inputs.bodies(national.groundwater_bodies, window.bounds, crs),
        )
        boreholes = borehole_points(points[0], settings)
        inventory, institute, (old_wells, old_fetched) = await asyncio.gather(
            self._logs.near(boreholes, box),
            self._iryda.near(box, crs, iryda.max_wells),
            self._old_wells.near(points[0], box, crs),
        )
        read, boreholes = joined(inventory, boreholes, institute, settings)
        boreholes = [
            replace(b, log=stretches(read.layers[b.id], settings))
            if b.id is not None and b.id in read.layers
            else b
            for b in boreholes
        ]
        sources = {
            "terrain": inputs.source(parcel.terrain.service, parcel.terrain.detail, terrain[1]),
            "lithology": inputs.source(lithology.service, lithology.detail, litho[1]),
            "faults": inputs.source(parcel.faults.service, parcel.faults.detail, faults[1]),
            "bedding": inputs.source(parcel.bedding.service, parcel.bedding.detail, bedding[1]),
            "boreholes": inputs.source(
                national.water_points.service, national.water_points.detail, points[1]
            ),
            "groundwater_bodies": inputs.source(
                national.groundwater_bodies.service, national.groundwater_bodies.detail, bodies[1]
            ),
        }
        if read.fetched:
            sources["borehole_logs"] = inputs.source(logs.service, LayerDetail(), read.fetched)
        if institute.fetched:
            sources["iryda"] = inputs.source(iryda.service, LayerDetail(), institute.fetched)
        if old_fetched:
            sources["old_wells"] = inputs.source(
                settings.piezometry.old_wells.service, LayerDetail(), old_fetched
            )
        return (
            _Downloaded(
                terrain=terrain[0],
                lithology=litho[0],
                faults=faults[0],
                bedding=bedding[0],
                bodies=bodies[0],
                boreholes=boreholes,
                logs=read,
                old_wells=old_wells,
            ),
            sources,
        )

    def _compute(
        self,
        line: Line,
        start: Position,
        end: Position,
        window: GridWindow,
        downloaded: _Downloaded,
        sources: dict[str, Any],
        piezometers: list[PiezometerPoint],
        levels: dict[str, LevelsSource] | None,
    ) -> CrossSection:
        ground_grid = self._ground(window, downloaded)
        return self._assemble(
            line,
            start,
            end,
            window,
            downloaded,
            sources,
            piezometers,
            levels,
            ground_grid,
            self._settings.section,
        )

    def _ground(self, window: GridWindow, downloaded: _Downloaded) -> FloatGrid:
        return warped(
            window,
            downloaded.terrain,
            float(self._settings.national.datasets.terrain.sea_value),
            Resampling.bilinear,
        )

    def _assemble(
        self,
        line: Line,
        start: Position,
        end: Position,
        window: GridWindow,
        downloaded: _Downloaded,
        sources: dict[str, Any],
        piezometers: list[PiezometerPoint],
        levels: dict[str, LevelsSource] | None,
        ground_grid: FloatGrid,
        section: SectionSettings,
    ) -> CrossSection:
        """The section along a line, its terrain already read; ``section`` may widen the
        columns (the block's)."""
        settings = self._settings
        steps = max(1, math.ceil(line.length / section.sample_m))
        distances = [line.length * k / steps for k in range(steps + 1)]
        points = [line.point_at(d) for d in distances]
        grounds = [_sample(ground_grid, window, x, y) for x, y in points]

        labels = self._labels(window, downloaded.lithology, points)
        units, positions = surface_units(distances, labels, line.length)
        if all(label is None for label in labels):
            units, positions = [], []
        faults = self._faults(line, downloaded.faults)
        bedding = place_bedding(line, self._bedding(downloaded.bedding))
        boreholes = select_boreholes(line, downloaded.boreholes, section)
        boreholes = [
            b
            if b.ground_m is not None
            else b.model_copy(
                update={
                    "ground_m": _sample(
                        ground_grid,
                        window,
                        *line.point_at(min(max(b.distance_m, 0.0), line.length)),
                    )
                }
            )
            for b in boreholes
        ]
        contacts = contacts_of(line, positions, distances, grounds, bedding, faults, section)
        columns = columns_of(
            line,
            distances,
            grounds,
            units,
            contacts,
            faults,
            bedding,
            section,
            settings.model.confidence,
        )
        rows = len(columns[0].cells)
        composer = Composer(
            settings,
            downloaded.boreholes,
            downloaded.logs,
            section.row_m,
            rows,
            window.crs,
            line.point_at(line.length / 2),
        )
        composition = composer.composition(
            [
                None
                if c.ground_m is None
                else composer.column(*line.point_at(c.distance_m), _label_at(units, c.distance_m))
                for c in columns
            ]
        )
        table, used = self._water_table(
            line,
            window,
            downloaded.bodies,
            ground_grid,
            piezometers,
            levels,
            downloaded.old_wells,
        )

        gaps = _log_gaps(composition, downloaded.logs)
        if not units:
            gaps.append(SectionGap.NO_UNITS)
        if not bedding:
            gaps.append(SectionGap.NO_BEDDING)
        if not boreholes:
            gaps.append(SectionGap.NO_BOREHOLES)
        if all(p.state == "unknown" for p in table):
            gaps.append(SectionGap.NO_WATER_TABLE)
        if any(g is None for g in grounds):
            gaps.append(SectionGap.GROUND_INCOMPLETE)
        return CrossSection(
            start=start,
            end=end,
            crs=window.crs,
            length_m=line.length,
            azimuth_deg=line.azimuth_deg,
            built_at=self._clock(),
            column_m=line.length / len(columns),
            row_m=section.row_m,
            depth_m=section.depth_m,
            profile=tuple(
                ProfilePoint(distance_m=d, ground_m=g)
                for d, g in zip(distances, grounds, strict=True)
            ),
            units=tuple(units),
            contacts=tuple(contacts),
            faults=tuple(faults),
            bedding=tuple(bedding),
            boreholes=tuple(boreholes),
            water_table=tuple(table),
            columns=tuple(columns),
            sources=sources,
            levels=tuple(s for key, s in (levels or {}).items() if key in used),
            gaps=tuple(gaps),
            composition=composition,
        )

    def _labels(
        self, window: GridWindow, features: Features, points: list[tuple[float, float]]
    ) -> list[str | None]:
        """The mapped unit's description at each sample (None where there is none)."""
        field = self._settings.section.lithology.label_field
        names: list[str] = []
        codes: dict[str, int] = {}
        shapes = []
        for feature in features:
            geometry = feature.get("geometry")
            name = _text((feature.get("properties") or {}).get(field))
            if not name or not isinstance(geometry, dict):
                continue
            if name not in codes:
                codes[name] = len(names)
                names.append(name)
            shapes.append((geometry, float(codes[name])))
        grid = burn(window, shapes, fill=float(_ABSENT))
        labels: list[str | None] = []
        for x, y in points:
            code = _sample(grid, window, x, y)
            labels.append(None if code is None or code < 0 else names[int(code)])
        return labels

    def _faults(self, line: Line, features: Features) -> list[FaultCrossing]:
        faults = self._settings.parcel.faults
        found: list[FaultCrossing] = []
        for feature in features:
            kind = _text((feature.get("properties") or {}).get(faults.type_field))
            if not faults.is_fault(kind):
                continue
            for vertices in line_vertices(feature.get("geometry")):
                found.extend(
                    FaultCrossing(distance_m=d, kind=kind) for d in line.crossings(vertices)
                )
        return sorted(found, key=lambda f: f.distance_m)

    def _bedding(self, features: Features) -> list[BeddingPoint]:
        """The bedding measurements (the middle of each symbol's line), with their dip and
        dip direction; one without a dip is left out."""
        bedding = self._settings.parcel.bedding
        direction_field = self._settings.section.bedding_direction_field
        kinds = set(bedding.kinds)
        found = []
        for feature in features:
            properties = feature.get("properties") or {}
            kind = _text(properties.get(bedding.kind_field))
            dip = _number(properties.get(bedding.dip_field))
            if kind not in kinds or dip is None or not 0 <= dip <= 90:
                continue
            direction = _number(properties.get(direction_field))
            if direction is not None and not 0 <= direction <= 360:
                direction = None
            for vertices in line_vertices(feature.get("geometry"))[:1]:
                if vertices:
                    (x0, y0), (x1, y1) = vertices[0], vertices[-1]
                    found.append(BeddingPoint((x0 + x1) / 2, (y0 + y1) / 2, dip, direction, kind))
        return found

    def _water_table(
        self,
        line: Line,
        window: GridWindow,
        bodies: Features,
        ground: FloatGrid,
        piezometers: list[PiezometerPoint],
        levels: dict[str, LevelsSource] | None,
        old_wells: OldWellLevels | None,
    ) -> tuple[list[WaterTablePoint], set[str]]:
        """Session 07's water table every ``water_table_every_m`` along the line, and the
        services of the levels used."""
        settings = self._settings
        dataset = settings.national.datasets.groundwater_bodies
        codes, categories = body_grid(window, bodies, dataset, settings.model)
        every = settings.section.water_table_every_m
        steps = max(1, math.ceil(line.length / every))
        points: list[WaterTablePoint] = []
        used: set[str] = set()
        for k in range(steps + 1):
            distance = line.length * k / steps
            x, y = line.point_at(distance)
            code = _sample(codes, window, x, y)
            body = None if code is None or code < 0 else categories[int(code)]
            elevation = _sample(ground, window, x, y)
            depth = depth_at(
                x,
                y,
                math.nan if elevation is None else elevation,
                None if body is None else (body.cls, body.label),
                piezometers,
                settings.piezometry.water_table,
                False,
                levels,
                old=old_wells,
                old_settings=settings.piezometry.old_wells,
            )
            if depth.water_table is None:
                points.append(
                    WaterTablePoint(distance_m=distance, state="unknown", reason=depth.reason)
                )
                continue
            used.update(s.service_id for s in depth.sources)
            points.append(
                WaterTablePoint(
                    distance_m=distance,
                    state="estimated",
                    water_table=depth.water_table,
                    drought=drought_outlook(
                        x,
                        y,
                        None if body is None else body.cls,
                        depth,
                        piezometers,
                        settings.piezometry.drought,
                        settings.rain_memory,
                    ),
                )
            )
        return points, used


__all__ = ["SectionService", "borehole_points"]
