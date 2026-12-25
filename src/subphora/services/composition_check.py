# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``subphora composition check``: how often the estimated composition is right, on a sample
of Spain's boreholes, and the figures ``config/defaults/composition.yaml`` keeps from it.

The sample: Spain in squares, in a seeded random order, and in each one a cluster of the
inventory's boreholes around a random one, until there are ``wells``. Each one's log is read
from IGME and the map's unit at its mouth from MAGNA; those whose log has depths are
measured (``model.composition_check``). Everything is cached, so a second run reads little.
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
from subphora.services.section import borehole_points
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
        self._settings = settings

    def _squares(self) -> list[Bounds]:
        """The squares of ``block_m`` over the first national grid (the mainland, the
        Balearics, Ceuta and Melilla), shuffled by the configured seed. They are the ones
        ``model.composition_check`` holds out."""
        calibration = self._settings.composition.calibration
        grid, side = self._settings.national.grids[0], calibration.block_m
        squares: set[tuple[int, int]] = set()
        for territory in self._settings.search.territories:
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

    async def sample(self, wells: int, progress: Callable[[str], None]) -> Sample:
        """At least ``wells`` boreholes, or all there are: a cluster in each square."""
        found: list[SampleWell] = []
        asked = failed = 0
        for squares in batched(self._squares(), _AT_ONCE, strict=False):
            for cluster in await asyncio.gather(*(self._cluster(s) for s in squares)):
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
            lithology = section.lithology
            units, _ = await self._inputs.arcgis(
                lithology.service,
                lithology.path,
                (
                    min(w.x for w in wells) - 1,
                    min(w.y for w in wells) - 1,
                    max(w.x for w in wells) + 1,
                    max(w.y for w in wells) + 1,
                ),
                crs,
                [lithology.label_field],
                lithology.page_size,
            )
        except InputFailure:
            return Sample([], 0, 1)
        found = [
            SampleWell(
                w,
                groups_in(
                    _unit_at(w.x, w.y, units, lithology.label_field),
                    settings.composition,
                    settings.materials,
                ),
            )
            for w in wells
        ]
        return Sample(found, len(chosen), failed)

    async def _well(self, point: BoreholePoint) -> LoggedWell | None:
        """The borehole with its log's rows; None when the service did not answer."""
        settings = self._settings
        try:
            records, _ = await self._logs.one(point.id or "")
        except UpstreamFailure, BoundaryParseError:
            return None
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


__all__ = ["CompositionCheckService", "Sample", "as_config"]
