# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The most probable composition under a section or a block (decision 0061).

The logs of the nearest public boreholes are read one by one from IGME, cached, within a
time budget: what was read by then is used, and the page says that some are missing. A
failing log service never fails the section: the estimate falls back on the map, and its
measured frequency with it.
"""

import asyncio
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from subphora.config import Settings
from subphora.domain.composition import (
    Composition,
    CompositionCheck,
    CompositionColumn,
    CompositionGroup,
    LogStretch,
)
from subphora.geo.grid import Bounds, transform_xy
from subphora.model.composition import (
    LoggedWell,
    LogLayer,
    estimate,
    groups_in,
    log_rows,
    regional_table,
    right_share,
    water_of,
)
from subphora.model.section import BoreholePoint
from subphora.services.fetching import CachedFetcher, Fetched, UpstreamFailure
from subphora.sources.borehole_logs import LogRecord, parse_log
from subphora.sources.boundaries import BoundaryParseError
from subphora.sources.client import CatalogueClient
from subphora.store import FileCache
from subphora.store.file_cache import Clock

_SHARE_DECIMALS = 2


@dataclass(frozen=True, slots=True)
class Logs:
    """What was read: each borehole's layers by its id (none for one without a log)."""

    asked: int
    layers: dict[str, tuple[LogRecord, ...]]
    fetched: list[Fetched] = field(default_factory=list)
    # The list of boreholes to ask for was itself not read whole.
    failed: bool = False

    @property
    def complete(self) -> bool:
        return not self.failed and len(self.layers) == self.asked


def box_gap(x: float, y: float, box: Bounds) -> float:
    """The distance from a point to the box, 0 inside it."""
    west, south, east, north = box
    return math.hypot(max(west - x, 0.0, x - east), max(south - y, 0.0, y - north))


def well_id(sheet: Any, octant: Any, point: Any) -> str | None:
    """A water point's id in the inventory; None when it lacks a part of it."""
    parts = ["" if p is None else str(p).strip() for p in (sheet, octant, point)]
    return "-".join(parts) if all(p.isalnum() for p in parts) else None


class LogReader:
    def __init__(
        self, client: CatalogueClient, settings: Settings, cache: FileCache, clock: Clock
    ) -> None:
        self._fetcher = CachedFetcher(client, cache, clock)
        self._settings = settings

    async def one(self, well_id: str) -> tuple[tuple[LogRecord, ...], Fetched]:
        """A borehole's layers; raises UpstreamFailure or BoundaryParseError."""
        dataset = self._settings.composition.logs
        service = self._settings.sources.service(dataset.service)
        sheet, octant, point = well_id.split("-")
        path = dataset.path.format(sheet=sheet, octant=octant, point=point)
        fetched = await self._fetcher.fetch(
            service, service.base_url + path, {}, dataset.empty_statuses
        )
        layers = parse_log(fetched.content)
        await self._fetcher.store(service, fetched)
        return layers, fetched

    async def near(self, points: Sequence[BoreholePoint], box: Bounds) -> Logs:
        """The logs of the boreholes nearest to ``box``. The first failure or the end of
        the time budget stops the reading."""
        dataset = self._settings.composition.logs
        reachable = sorted(
            (gap, p.id)
            for p in points
            if p.id is not None
            and p.depth_m >= dataset.min_depth_m
            and (gap := box_gap(p.x, p.y, box)) <= dataset.max_distance_m
        )
        ids = list(dict.fromkeys(i for _, i in reachable))[: dataset.max_wells]
        logs = Logs(asked=len(ids), layers={})

        async def read(well_id: str) -> None:
            layers, fetched = await self.one(well_id)
            logs.layers[well_id] = layers
            logs.fetched.append(fetched)

        try:
            async with asyncio.timeout(dataset.budget_s), asyncio.TaskGroup() as group:
                for well_id in ids:
                    group.create_task(read(well_id))
        except* TimeoutError, UpstreamFailure, BoundaryParseError:
            pass  # ``complete`` says it, and the page with it
        return logs


class Composer:
    """Estimates columns from the logs read, all in one projected CRS, around ``centre``:
    what the region's logs cross is read once there."""

    def __init__(
        self,
        settings: Settings,
        points: Sequence[BoreholePoint],
        logs: Logs,
        row_m: float,
        rows: int,
        crs: str,
        centre: tuple[float, float],
    ) -> None:
        self._settings = settings
        place = transform_xy(*centre, crs, settings.national.grids[0].crs)
        self._table = regional_table(*place, settings.composition)
        self._row_m = row_m
        self._rows = rows
        self._asked = logs.asked
        composition, materials = settings.composition, settings.materials
        self._wells: list[LoggedWell] = []
        seen: set[str] = set()
        for p in points:
            if p.id is None or p.id in seen or not logs.layers.get(p.id):
                continue
            seen.add(p.id)
            layers = [LogLayer(r.top_m, r.bottom_m, r.text) for r in logs.layers[p.id]]
            shares = log_rows(layers, row_m, rows, composition, materials)
            if not np.isnan(shares).all():
                self._wells.append(LoggedWell(p.id, p.x, p.y, shares))

    @property
    def wells(self) -> int:
        return len(self._wells)

    def column(self, x: float, y: float, surface: str | None) -> CompositionColumn:
        """``surface``: what the geological map says is at the surface there."""
        composition = self._settings.composition
        found = estimate(
            x,
            y,
            groups_in(surface, composition, self._settings.materials),
            self._wells,
            self._row_m,
            self._rows,
            composition,
            self._table,
        )
        order = np.argsort(-found.shares, axis=1, kind="stable")
        rows = np.arange(self._rows)
        first, second = order[:, 0], order[:, 1]
        first_share, second_share = found.shares[rows, first], found.shares[rows, second]
        return CompositionColumn(
            first=tuple(int(g) for g in first),
            first_share=tuple(round(float(s), _SHARE_DECIMALS) for s in first_share),
            second=tuple(int(g) for g in second),
            second_share=tuple(round(float(s), _SHARE_DECIMALS) for s in second_share),
            logs=found.logs,
            right=tuple(
                right_share(float(s), n, composition)
                for s, n in zip(first_share, found.logs, strict=True)
            ),
            nearest_log_m=found.nearest_m,
        )

    def composition(self, columns: Sequence[CompositionColumn | None]) -> Composition:
        settings = self._settings.composition
        return Composition(
            groups=tuple(
                CompositionGroup(
                    index=i, id=g.id, water=water_of(g, settings, self._settings.materials)
                )
                for i, g in enumerate(settings.groups)
            ),
            min_right=settings.min_right,
            sure_right=settings.sure_right,
            logs_used=self.wells,
            logs_asked=self._asked,
            check=CompositionCheck.model_validate(settings.check.model_dump()),
            columns=tuple(columns),
        )


def stretches(records: Sequence[LogRecord], settings: Settings) -> tuple[LogStretch, ...]:
    return tuple(
        LogStretch(
            top_m=r.top_m,
            bottom_m=r.bottom_m,
            text=r.text,
            age=r.age,
            groups=groups_in(r.text, settings.composition, settings.materials),
        )
        for r in records
    )


__all__ = ["Composer", "LogReader", "Logs", "box_gap", "stretches", "well_id"]
