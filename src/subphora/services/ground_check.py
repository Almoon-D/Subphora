# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``subphora comparison check``: what IRYDA's old boreholes say of the maps of the ground
(``model.ground_check``). Whether the order of the grounds (decision 0060) agrees with what
their pumping tests gave (0069) and with which of them found water, and how many found it on
each kind of ground (0070): the figures that ``config/defaults/comparison.yaml`` and
``views.yaml`` keep. It reads the same sheets and map units as ``subphora composition
check``, cached.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from itertools import batched
from typing import Any

from subphora.config import Settings
from subphora.config.comparison import GroundTested
from subphora.domain.old_boreholes import Outcome
from subphora.domain.views import ChanceKind
from subphora.geo.grid import Bounds, transform_xy
from subphora.model.ground_check import (
    ComparedBorehole,
    DrilledBorehole,
    FoundShare,
    GroundPairs,
    found_shares,
    ground_pairs,
)
from subphora.model.materials import water_class
from subphora.model.section import inside_rings
from subphora.model.views import chance_kind
from subphora.services.composition_check import sampled_squares, unit_texts
from subphora.services.fetching import UpstreamFailure
from subphora.services.inputs import Features, InputFailure, InputFetcher
from subphora.services.iryda import IrydaBorehole, IrydaReader, best_test, outcome
from subphora.sources.boundaries import BoundaryParseError
from subphora.sources.client import CatalogueClient
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now

# Squares asked at once; the services' own limits hold inside.
_AT_ONCE = 4


@dataclass(frozen=True, slots=True)
class CheckedBorehole:
    x: float
    y: float
    on_body: bool
    # Of the ground the geological map names at its mouth; None where it names no material.
    water_class: float | None
    outcome: Outcome
    # Litres per second and metre of drawdown; None without a usable test.
    specific_capacity: float | None


@dataclass(frozen=True, slots=True)
class CheckedSample:
    boreholes: list[CheckedBorehole]
    failed: int


def _polygons(features: Features) -> list[Any]:
    found: list[Any] = []
    for feature in features:
        geometry = feature.get("geometry") or {}
        coordinates: Any = geometry.get("coordinates") or []
        found += [coordinates] if geometry.get("type") == "Polygon" else coordinates
    return found


class GroundCheckService:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        clock: Clock = utc_now,
    ) -> None:
        self._inputs = InputFetcher(client, settings, cache, clock)
        self._iryda = IrydaReader(client, settings, cache, clock)
        self._settings = settings

    async def sample(self, progress: Callable[[str], None]) -> CheckedSample:
        """Every borehole of the archive with a position, whatever its sheet tells."""
        found: list[CheckedBorehole] = []
        failed = 0
        for squares in batched(sampled_squares(self._settings), _AT_ONCE, strict=False):
            for read in await asyncio.gather(*(self._square(s) for s in squares)):
                found += read.boreholes
                failed += read.failed
            progress(f"{len(found)} boreholes")
        return CheckedSample(found, failed)

    async def _square(self, square: Bounds) -> CheckedSample:
        crs = self._settings.national.grids[0].crs
        dataset = self._settings.national.datasets.groundwater_bodies
        try:
            boreholes = await self._iryda.index(square, crs)
            if not boreholes:
                return CheckedSample([], 0)
            xs = [b.point.x for b in boreholes]
            ys = [b.point.y for b in boreholes]
            box = (min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1)
            bodies = _polygons((await self._inputs.bodies(dataset, box, crs))[0])
        except InputFailure:
            return CheckedSample([], 1)

        def on_body(borehole: IrydaBorehole) -> bool:
            point = borehole.point
            return inside_rings(*transform_xy(point.x, point.y, crs, dataset.srs), bodies)

        read = await asyncio.gather(*(self._one(b, on_body(b)) for b in boreholes))
        return CheckedSample(
            [r for r in read if isinstance(r, CheckedBorehole)],
            sum(isinstance(r, Exception) for r in read),
        )

    async def _one(self, borehole: IrydaBorehole, on_body: bool) -> CheckedBorehole | Exception:
        point = borehole.point
        try:
            sheet, _ = await self._iryda.sheet(point.id or "")
            [text] = await unit_texts(self._inputs, self._settings, [(point.x, point.y)])
        except (InputFailure, UpstreamFailure, BoundaryParseError) as exc:
            return exc
        test = best_test(sheet, point.depth_m)
        return CheckedBorehole(
            x=point.x,
            y=point.y,
            on_body=on_body,
            water_class=water_class(text, self._settings.materials),
            outcome=outcome(sheet, point.depth_m, self._settings.composition.iryda.outcome),
            specific_capacity=None if test is None else test.flow_l_s / test.drawdown_m,
        )

    def flows(self, sample: CheckedSample) -> GroundPairs | None:
        """The order of the grounds against the pumping tests."""
        tested = [
            ComparedBorehole(b.x, b.y, b.water_class, b.specific_capacity)
            for b in sample.boreholes
            if b.water_class is not None and b.specific_capacity is not None
        ]
        return self._pairs(tested, self._settings.comparison.ground.tested)

    def found(self, sample: CheckedSample) -> GroundPairs | None:
        """The order of the grounds against which boreholes found water."""
        told = [
            ComparedBorehole(b.x, b.y, b.water_class, float(b.outcome is Outcome.FOUND))
            for b in sample.boreholes
            if b.water_class is not None and b.outcome is not Outcome.UNCLEAR
        ]
        return self._pairs(told, self._settings.comparison.ground.found)

    def _pairs(self, boreholes: list[ComparedBorehole], tested: GroundTested) -> GroundPairs | None:
        calibration = self._settings.composition.calibration
        return ground_pairs(
            boreholes,
            (calibration.same_well_m, tested.within_m),
            self._settings.comparison.ground.min_class_gap,
            calibration.block_m,
            tested.interval,
            tested.resamples,
            calibration.seed,
        )

    def shares(self, sample: CheckedSample) -> dict[ChanceKind, FoundShare]:
        """How many found water on each kind of ground of the chance view."""
        easy_class = self._settings.views.chance.easy_class
        calibration = self._settings.composition.calibration
        tested = self._settings.comparison.ground.found
        return found_shares(
            [
                DrilledBorehole(b.x, b.y, b.on_body, b.water_class, b.outcome is Outcome.FOUND)
                for b in sample.boreholes
                if b.outcome is not Outcome.UNCLEAR
            ],
            lambda b: chance_kind(b.on_body, b.water_class, easy_class),
            calibration.block_m,
            tested.interval,
            tested.resamples,
            calibration.seed,
        )


__all__ = ["CheckedBorehole", "CheckedSample", "GroundCheckService"]
