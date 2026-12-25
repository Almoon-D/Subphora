# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/rain_memory.yaml``: which rain each piezometer's level follows
(decision 0071), measured once by ``subphora piezometry rain-memory``."""

from datetime import date
from typing import Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section
from subphora.domain.drought import RainMemory


class RechargeGrids(Section):
    """The monthly grids of the water-resources model, unpacked by hand in one folder."""

    service: str = Field(min_length=1)
    # A file's name; its groups ``year`` and ``month`` date it.
    name: str = Field(min_length=1)
    crs: str = Field(min_length=1)


class Follows(Section):
    explained: float = Field(gt=0, lt=1)
    later: float = Field(gt=0, lt=1)


class RainMemorySettings(Section):
    grids: RechargeGrids
    # The reservoirs tried: the months in which each one empties to 37 %.
    reservoirs_months: list[PositiveInt] = Field(min_length=2)
    warm_up_months: PositiveInt
    min_months: PositiveInt
    learned_share: float = Field(gt=0, lt=1)
    follows: Follows
    recent_months: PositiveInt
    # At a spot: the weighted share of the piezometers around that settles the answer.
    min_share: float = Field(gt=0.5, le=1)
    measured_on: date
    # The codes of the piezometers of each kind, separated by spaces.
    piezometers: dict[RainMemory, str]
    # How often each answer was right on piezometers estimated from the others.
    right: dict[RainMemory, PositiveFloat]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if sorted(set(self.reservoirs_months)) != self.reservoirs_months:
            raise ValueError("rain_memory.reservoirs_months rise")
        codes = [code for listed in self.piezometers.values() for code in listed.split()]
        if len(set(codes)) != len(codes):
            raise ValueError("rain_memory.piezometers: each code is listed once")
        if set(self.right) != set(RainMemory) or max(self.right.values()) > 1:
            raise ValueError("rain_memory.right: a share for each kind")
        return self

    def by_code(self) -> dict[str, RainMemory]:
        return {code: kind for kind, listed in self.piezometers.items() for code in listed.split()}
