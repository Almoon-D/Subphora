# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The dated levels of the inventory's old wells (decision 0064): read for an area, one
request per well (IGME's EPOS node, cached), and ``subphora piezometry check-old-wells``,
which measures how near they come to real piezometers.

Reading them never fails an area: with no answer, or in part when the time budget ends, the
depth uses what was read, and with fewer than the least wells it stays unknown.
"""

import asyncio
import logging
import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import timedelta
from itertools import batched
from statistics import median
from typing import Any

import numpy as np

from subphora.config import Settings
from subphora.countries.es.crs import utm_crs, utm_zone
from subphora.domain.old_wells import OldWell, OldWellLevels
from subphora.domain.piezometry import Piezometer, PiezometryDataset
from subphora.geo.grid import Bounds, buffered, transform_xy
from subphora.model.depth import HeldOut
from subphora.model.old_wells import old_well_depths
from subphora.services.composition import box_gap, well_id
from subphora.services.fetching import CachedFetcher, Fetched, UpstreamFailure
from subphora.services.inputs import Features, InputFailure, InputFetcher
from subphora.sources import CatalogueClient
from subphora.sources.borehole_logs import parse_levels
from subphora.sources.boundaries import BoundaryParseError
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now

_log = logging.getLogger(__name__)
_LON_LAT = "EPSG:4326"
_DAYS_PER_YEAR = 365.25
# Piezometers checked at once; the services' own limits hold inside.
_AT_ONCE = 4


@dataclass(frozen=True, slots=True)
class _Place:
    id: str
    x: float
    y: float
    ground_m: float | None


def old_well_fields(settings: Settings) -> list[str]:
    """The water points' fields a request for old wells names."""
    logs = settings.composition.logs
    return [
        settings.national.datasets.water_points.kind_field,
        settings.section.boreholes.ground_field,
        logs.sheet_field,
        logs.octant_field,
        logs.point_field,
    ]


def _places(features: Features, settings: Settings) -> list[_Place]:
    kind_field, ground_field, *id_fields = old_well_fields(settings)
    excluded = settings.piezometry.old_wells.exclude_kinds
    found: dict[str, _Place] = {}
    for feature in features:
        properties: dict[str, Any] = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        at: Any = geometry.get("coordinates")
        kind = str(properties.get(kind_field) or "").strip()
        name = well_id(*(properties.get(f) for f in id_fields))
        if name is None or not kind or kind in excluded or geometry.get("type") != "Point":
            continue
        ground = properties.get(ground_field)
        # 0 is the inventory's blank, not sea level.
        height = float(ground) if isinstance(ground, int | float) and ground else None
        found.setdefault(name, _Place(name, float(at[0]), float(at[1]), height))
    return list(found.values())


class OldWellReader:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        clock: Clock = utc_now,
    ) -> None:
        self._fetcher = CachedFetcher(client, cache, clock)
        self._settings = settings

    async def _one(self, place: _Place) -> tuple[OldWell | None, Fetched]:
        """The well with its last level, or None without one; raises UpstreamFailure or
        BoundaryParseError."""
        old = self._settings.piezometry.old_wells
        service = self._settings.sources.service(old.service)
        sheet, octant, point = place.id.split("-")
        path = old.path.format(sheet=sheet, octant=octant, point=point)
        empty = self._settings.composition.logs.empty_statuses
        fetched = await self._fetcher.fetch(service, service.base_url + path, {}, empty)
        levels = parse_levels(fetched.content)
        await self._fetcher.store(service, fetched)
        if not levels:
            return None, fetched
        last = levels[-1][0]
        since = last - timedelta(days=old.recent_years * _DAYS_PER_YEAR)
        depth = median(d for day, d in levels if day > since)
        return OldWell(
            id=place.id,
            x=place.x,
            y=place.y,
            ground_m=place.ground_m,
            depth_m=depth,
            year=last.year,
        ), fetched

    async def near(
        self, features: Features, box: Bounds, crs: str
    ) -> tuple[OldWellLevels | None, list[Fetched]]:
        """The levels of the wells among the water points ``features`` nearest to ``box``
        (all in ``crs``), None when none was read; and the answers they come from."""
        old = self._settings.piezometry.old_wells
        west, south, east, north = box
        x, y = (west + east) / 2, (south + north) / 2
        reachable = sorted(
            (gap, math.hypot(p.x - x, p.y - y), p.id, p)
            for p in _places(features, self._settings)
            if (gap := box_gap(p.x, p.y, box)) <= old.max_distance_m
        )
        wells: list[OldWell] = []
        read: list[Fetched] = []

        async def one(place: _Place) -> None:
            well, fetched = await self._one(place)
            if well is not None:
                wells.append(well)
                read.append(fetched)

        try:
            async with asyncio.timeout(old.budget_s), asyncio.TaskGroup() as group:
                for *_, place in reachable[: old.ask]:
                    group.create_task(one(place))
        except* (TimeoutError, UpstreamFailure, BoundaryParseError) as failed:
            _log.warning("old wells: not all read: %s", failed.exceptions[0])
        if not wells:
            return None, []
        levels = OldWellLevels(
            crs=crs,
            # The oldest answer: none of the levels was read before it says.
            provenance=min((f.provenance for f in read), key=lambda p: p.retrieved_at),
            wells=tuple(sorted(wells, key=lambda w: w.id)),
        )
        return levels, read


@dataclass(frozen=True, slots=True)
class OldWellsCheck:
    """The piezometers picked, how many had no answer, and those with enough old wells
    around them, each against the estimate those give."""

    picked: int
    failed: int
    checks: list[HeldOut]


class OldWellsCheckService:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        clock: Clock = utc_now,
    ) -> None:
        self._inputs = InputFetcher(client, settings, cache, clock)
        self._reader = OldWellReader(client, settings, cache, clock)
        self._settings = settings

    async def check(
        self, dataset: PiezometryDataset, piezometers: int, progress: Callable[[str], None]
    ) -> OldWellsCheck:
        """Piezometers picked at random with a seed, each estimated from the old wells
        around it, less those that may be the piezometer itself."""
        usable = [
            p for p in dataset.piezometers if p.ground_m is not None and p.level_m <= p.ground_m
        ]
        chance = random.Random(self._settings.piezometry.old_wells.check.seed)
        picked = chance.sample(usable, min(piezometers, len(usable)))
        checks: list[HeldOut] = []
        failed = done = 0
        for some in batched(picked, _AT_ONCE, strict=False):
            for result in await asyncio.gather(*(self._one(p) for p in some)):
                if isinstance(result, InputFailure):
                    failed += 1
                elif result is not None:
                    checks.append(result)
            done += len(some)
            progress(f"{done} piezometers, {len(checks)} with enough old wells around")
        return OldWellsCheck(len(picked), failed, checks)

    async def _one(self, piezometer: Piezometer) -> HeldOut | InputFailure | None:
        settings = self._settings
        old, points = settings.piezometry.old_wells, settings.national.datasets.water_points
        ground = piezometer.ground_m
        if ground is None:
            return None
        crs = utm_crs(utm_zone(piezometer.longitude))
        x, y = transform_xy(piezometer.longitude, piezometer.latitude, _LON_LAT, crs)
        spot: Bounds = (x, y, x, y)
        try:
            features, _ = await self._inputs.arcgis(
                points.service,
                points.path,
                buffered(spot, old.max_distance_m),
                crs,
                old_well_fields(settings),
                points.page_size,
            )
        except InputFailure as exc:
            return exc
        levels, _ = await self._reader.near(features, spot, crs)
        wells = [
            w
            for w in (() if levels is None else levels.wells)
            if math.hypot(w.x - x, w.y - y) > old.check.same_well_m
        ]
        return held_out_from_old_wells(x, y, ground, piezometer.level_m, wells, settings)


def held_out_from_old_wells(
    x: float,
    y: float,
    ground_m: float,
    level_m: float,
    wells: Sequence[OldWell],
    settings: Settings,
) -> HeldOut | None:
    """A piezometer's level against the old wells' estimate; None with too few wells."""
    found = old_well_depths(
        np.array([x]), np.array([y]), np.array([ground_m]), wells, settings.piezometry.old_wells
    )
    depth = float(found.depth[0])
    if math.isnan(depth):
        return None
    return HeldOut(
        error_m=abs(depth - (ground_m - level_m)),
        half_width_m=float(found.half[0]),
        nearest_m=float(found.nearest_m[0]),
        depth_m=depth,
    )


__all__ = [
    "OldWellReader",
    "OldWellsCheck",
    "OldWellsCheckService",
    "held_out_from_old_wells",
    "old_well_fields",
]
