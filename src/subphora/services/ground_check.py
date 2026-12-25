# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``subphora comparison check``: whether the order of the grounds (decision 0060) agrees
with what IRYDA's old pumping tests gave (``model.ground_check``), and the figures that
``config/defaults/comparison.yaml`` keeps from it. It reads the same sheets and map units as
``subphora composition check``, cached.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from itertools import batched

from subphora.config import Settings
from subphora.geo.grid import Bounds
from subphora.model.ground_check import GroundPairs, PumpedBorehole, ground_pairs
from subphora.model.materials import water_class
from subphora.services.composition_check import sampled_squares, unit_texts
from subphora.services.fetching import UpstreamFailure
from subphora.services.inputs import InputFailure, InputFetcher
from subphora.services.iryda import IrydaBorehole, IrydaReader, best_test
from subphora.sources.boundaries import BoundaryParseError
from subphora.sources.client import CatalogueClient
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now

# Squares asked at once; the services' own limits hold inside.
_AT_ONCE = 4


@dataclass(frozen=True, slots=True)
class PumpedSample:
    boreholes: list[PumpedBorehole]
    failed: int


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

    async def sample(self, progress: Callable[[str], None]) -> PumpedSample:
        """Every borehole with a usable test on a ground whose text names a material."""
        found: list[PumpedBorehole] = []
        failed = 0
        for squares in batched(sampled_squares(self._settings), _AT_ONCE, strict=False):
            for read in await asyncio.gather(*(self._square(s) for s in squares)):
                found += read.boreholes
                failed += read.failed
            progress(f"{len(found)} boreholes with a pumping test")
        return PumpedSample(found, failed)

    async def _square(self, square: Bounds) -> PumpedSample:
        try:
            boreholes = await self._iryda.index(square, self._settings.national.grids[0].crs)
        except InputFailure:
            return PumpedSample([], 1)
        read = await asyncio.gather(*(self._one(b) for b in boreholes))
        return PumpedSample(
            [r for r in read if isinstance(r, PumpedBorehole)],
            sum(isinstance(r, Exception) for r in read),
        )

    async def _one(self, borehole: IrydaBorehole) -> PumpedBorehole | Exception | None:
        point = borehole.point
        try:
            sheet, _ = await self._iryda.sheet(point.id or "")
            test = best_test(sheet, point.depth_m)
            if test is None:
                return None
            [text] = await unit_texts(self._inputs, self._settings, [(point.x, point.y)])
        except (InputFailure, UpstreamFailure, BoundaryParseError) as exc:
            return exc
        value = water_class(text, self._settings.materials)
        if value is None:
            return None
        return PumpedBorehole(point.x, point.y, value, test.flow_l_s / test.drawdown_m)

    def measure(self, sample: PumpedSample) -> GroundPairs | None:
        ground = self._settings.comparison.ground
        calibration = self._settings.composition.calibration
        return ground_pairs(
            sample.boreholes,
            (calibration.same_well_m, ground.tested.within_m),
            ground.min_class_gap,
            calibration.block_m,
            ground.tested.interval,
            ground.tested.resamples,
            calibration.seed,
        )


__all__ = ["GroundCheckService", "PumpedSample"]
