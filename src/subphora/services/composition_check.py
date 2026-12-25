# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``subphora composition check``: how often the estimated composition is right, on a sample
of Spain's boreholes, and the figures ``config/defaults/composition.yaml`` keeps from it.

The sample: Spain in squares, in a seeded random order, and in each one a cluster of the
inventory's boreholes around a random one, and all of IRYDA's (decision 0068), until there
are ``wells``. Each one's log is read from IGME and the map's unit at its mouth from MAGNA;
those whose log has depths are measured (``model.composition_check``). Everything is cached,
so a second run reads little.
"""

import asyncio
import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import batched
from typing import Any

import yaml

from subphora.config import Settings
from subphora.geo.grid import Bounds, transform_bounds
from subphora.model.composition import LoggedWell, LogLayer, groups_in, log_rows
from subphora.model.composition_check import Check, CheckBand, SampleWell, check
from subphora.model.section import BoreholePoint, inside_rings
from subphora.services.composition import LogReader
from subphora.services.fetching import UpstreamFailure
from subphora.services.inputs import Features, InputFailure, InputFetcher
from subphora.services.iryda import IrydaReader
from subphora.services.section import borehole_points
from subphora.sources.borehole_logs import LogRecord
from subphora.sources.boundaries import BoundaryParseError
from subphora.sources.client import CatalogueClient
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now

_LON_LAT = "EPSG:4326"
_SHARE_DECIMALS = 3
# Places to the nearest hundred metres.
_PLACE_DIGITS = -2
# Squares asked at once; the services' own limits hold inside.
_AT_ONCE = 4


@dataclass(frozen=True, slots=True)
class Sample:
    """The boreholes with a usable log, how many were asked, and how many requests got no
    answer."""

    wells: list[SampleWell]
    asked: int
    failed: int


_NOTHING = Sample([], 0, 0)


def _unit_at(x: float, y: float, features: Features, field: str) -> str | None:
    for feature in features:
        geometry = feature.get("geometry") or {}
        polygons: Any = geometry.get("coordinates") or []
        if geometry.get("type") == "Polygon":
            polygons = [polygons]
        rings = [[[(p[0], p[1]) for p in ring] for ring in polygon] for polygon in polygons]
        if inside_rings(x, y, rings):
            return str((feature.get("properties") or {}).get(field) or "").strip() or None
    return None


def sampled_squares(settings: Settings) -> list[Bounds]:
    """The squares of ``block_m`` over the first national grid (the mainland, the Balearics,
    Ceuta and Melilla), shuffled by the configured seed. They are the ones
    ``model.composition_check`` holds out."""
    calibration = settings.composition.calibration
    grid, side = settings.national.grids[0], calibration.block_m
    squares: set[tuple[int, int]] = set()
    for territory in settings.search.territories:
        if territory.id in grid.territories:
            west, south, east, north = transform_bounds(territory.bbox, _LON_LAT, grid.crs)
            squares.update(
                (i, j)
                for i in range(math.floor(west / side), math.ceil(east / side))
                for j in range(math.floor(south / side), math.ceil(north / side))
            )
    order = sorted(squares)
    # A seeded shuffle of squares, not a secret.
    random.Random(calibration.seed).shuffle(order)
    return [(i * side, j * side, (i + 1) * side, (j + 1) * side) for i, j in order]


async def unit_texts(
    inputs: InputFetcher, settings: Settings, places: Sequence[tuple[float, float]]
) -> list[str | None]:
    """What the geological map says at each place (in the first national grid's CRS), asked
    for all at once; raises InputFailure."""
    lithology = settings.section.lithology
    xs, ys = zip(*places, strict=True)
    units, _ = await inputs.arcgis(
        lithology.service,
        lithology.path,
        (min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1),
        settings.national.grids[0].crs,
        [lithology.label_field],
        lithology.page_size,
    )
    return [_unit_at(x, y, units, lithology.label_field) for x, y in places]


class CompositionCheckService:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        clock: Clock = utc_now,
    ) -> None:
        self._inputs = InputFetcher(client, settings, cache, clock)
        self._logs = LogReader(client, settings, cache, clock)
        self._iryda = IrydaReader(client, settings, cache, clock)
        self._settings = settings

    async def sample(self, wells: int, progress: Callable[[str], None]) -> Sample:
        """At least ``wells`` boreholes, or all there are: a cluster in each square."""
        found: list[SampleWell] = []
        asked = failed = 0
        for squares in batched(sampled_squares(self._settings), _AT_ONCE, strict=False):
            read = [f(s) for s in squares for f in (self._cluster, self._institute)]
            for cluster in await asyncio.gather(*read):
                found += cluster.wells
                asked += cluster.asked
                failed += cluster.failed
            progress(f"{asked} boreholes asked, {len(found)} with a log with depths")
            if asked >= wells:
                break
        return Sample(found, asked, failed)

    async def _cluster(self, square: Bounds) -> Sample:
        """The logs of up to ``cluster_wells`` boreholes around one of the square's, picked
        at random. A square whose map or inventory fails is left out."""
        settings = self._settings
        calibration, logs = settings.composition.calibration, settings.composition.logs
        dataset, section = settings.national.datasets.water_points, settings.section
        crs = settings.national.grids[0].crs
        try:
            features, _ = await self._inputs.arcgis(
                dataset.service,
                dataset.path,
                square,
                crs,
                [
                    dataset.kind_field,
                    section.boreholes.depth_field,
                    section.boreholes.ground_field,
                    logs.sheet_field,
                    logs.octant_field,
                    logs.point_field,
                ],
                dataset.page_size,
            )
            by_id = {
                p.id: p
                for p in borehole_points(features, settings)
                if p.id is not None and p.depth_m >= logs.min_depth_m
            }
            if not by_id:
                return _NOTHING
            points = [by_id[i] for i in sorted(by_id)]
            chance = random.Random(f"{calibration.seed} {square}")
            centre = chance.choice(points)
            near = [
                p
                for p in points
                if math.hypot(p.x - centre.x, p.y - centre.y) <= calibration.cluster_radius_m
            ]
            chosen = chance.sample(near, min(calibration.cluster_wells, len(near)))
            read = await asyncio.gather(*(self._well(p) for p in chosen))
            failed = sum(r is None for r in read)
            wells = [w for w in read if w is not None and (w.rows >= 0).any()]
            if not wells:
                return Sample([], len(chosen), failed)
            surfaces = await self._surfaces(wells)
        except InputFailure:
            return Sample([], 0, 1)
        found = [SampleWell(w, s) for w, s in zip(wells, surfaces, strict=True)]
        return Sample(found, len(chosen), failed)

    async def _institute(self, square: Bounds) -> Sample:
        """The logs of all of IRYDA's boreholes in the square. They lie far apart, so the
        map is asked at each one; one it does not answer for is left out."""
        crs = self._settings.national.grids[0].crs
        try:
            boreholes = await self._iryda.index(square, crs)
        except InputFailure:
            return Sample([], 0, 1)

        async def one(point: BoreholePoint) -> SampleWell | None:
            sheet, _ = await self._iryda.sheet(point.id or "")
            well = self._logged(point, sheet.layers)
            if not (well.rows >= 0).any():
                return None
            [surface] = await self._surfaces([well])
            return SampleWell(well, surface, iryda=True)

        read = await asyncio.gather(*(one(b.point) for b in boreholes), return_exceptions=True)
        for result in read:
            if isinstance(result, BaseException) and not isinstance(
                result, InputFailure | UpstreamFailure | BoundaryParseError
            ):
                raise result
        return Sample(
            [r for r in read if isinstance(r, SampleWell)],
            len(boreholes),
            sum(isinstance(r, BaseException) for r in read),
        )

    async def _surfaces(self, wells: Sequence[LoggedWell]) -> list[tuple[int, ...]]:
        """The groups the map names at each borehole's mouth; raises InputFailure."""
        settings = self._settings
        texts = await unit_texts(self._inputs, settings, [(w.x, w.y) for w in wells])
        return [groups_in(text, settings.composition, settings.materials) for text in texts]

    async def _well(self, point: BoreholePoint) -> LoggedWell | None:
        """The borehole with its log's rows; None when the service did not answer."""
        try:
            records, _ = await self._logs.one(point.id or "")
        except UpstreamFailure, BoundaryParseError:
            return None
        return self._logged(point, records)

    def _logged(self, point: BoreholePoint, records: Sequence[LogRecord]) -> LoggedWell:
        settings = self._settings
        section = settings.section
        rows = log_rows(
            [LogLayer(r.top_m, r.bottom_m, r.text) for r in records],
            section.row_m,
            round(section.depth_m / section.row_m),
            settings.composition,
            settings.materials,
        )
        return LoggedWell(point.id or "", point.x, point.y, rows)

    def measure(self, sample: Sample) -> Check:
        return check(sample.wells, self._settings.section.row_m, self._settings.composition)


def _reliability(bands: Sequence[CheckBand], least_rows: int) -> list[dict[str, float]]:
    """The bands for the configuration: one with few rows joins the one below it, so that
    no frequency rests on a handful."""
    joined: list[tuple[float, int, float]] = []
    for band in bands:
        right = band.right * band.rows
        if joined and (band.rows < least_rows or joined[-1][1] < least_rows):
            start, rows, before = joined.pop()
            joined.append((start, rows + band.rows, before + right))
        else:
            joined.append((band.from_share if joined else 0.0, band.rows, right))
    return [
        {"from_share": start, "right": round(right / rows, 2), "rows": rows}
        for start, rows, right in joined
    ]


def as_config(result: Check, settings: Settings) -> str:
    """The measured part of ``composition.yaml``, to paste there."""
    least = settings.composition.calibration.min_band_rows
    figures: dict[str, Any] = {
        "table": {
            key: [[round(share, _SHARE_DECIMALS) for share in band] for band in bands]
            for key, bands in result.table.items()
        },
        "regions": [
            {
                "east_m": round(region.east_m, _PLACE_DIGITS),
                "north_m": round(region.north_m, _PLACE_DIGITS),
                "crossed": {
                    group: [round(row, 1) for row in rows] for group, rows in region.crossed.items()
                },
            }
            for region in result.regions
        ],
        "reliability": _reliability(result.by_share, least),
        "map_reliability": _reliability(result.map_by_share, least),
        "check": {
            "wells": result.wells,
            "rows": result.rows,
            "right": round(result.right, 2),
            "map_right": round(result.map_right, 2),
            "surface_right": round(result.surface_right, 2),
            "commonest_right": round(result.commonest_right, 2),
        },
    }
    return yaml.safe_dump(figures, sort_keys=False, default_flow_style=None, width=100)


__all__ = ["CompositionCheckService", "Sample", "as_config", "sampled_squares", "unit_texts"]
