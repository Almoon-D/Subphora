# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/comparison.yaml``: the spots of an area compared with each
other (decision 0060)."""

from itertools import pairwise
from typing import Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section
from subphora.config.national import TileLayer
from subphora.domain.potential import Variable


class GroundTested(Section):
    """How ``subphora comparison check`` tests the order of the grounds, and its result."""

    # Pairs of boreholes at most this far apart are compared.
    within_m: PositiveFloat
    interval: float = Field(gt=0, lt=1)
    resamples: PositiveInt
    boreholes: PositiveInt
    pairs: PositiveInt
    # The share of pairs where the better ground gave more water, and its interval.
    right: float = Field(ge=0, le=1)
    low: float = Field(ge=0, le=1)
    high: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low <= self.right <= self.high:
            raise ValueError("comparison.ground.tested: low, right, high")
        return self


class GroundSettings(Section):
    min_class_gap: float = Field(gt=0, le=1)
    min_unit_share: float = Field(ge=0, lt=1)
    tested: GroundTested


class Agreement(Section):
    relief_m: PositiveFloat
    share: float = Field(ge=0, le=1)


class WaterSettings(Section):
    metres_per_metre: PositiveFloat
    min_relief_m: PositiveFloat
    agreement: list[Agreement] = Field(min_length=1)
    pair_distance_m: tuple[PositiveFloat, PositiveFloat]
    smooth_half_m: float = Field(ge=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        reliefs = [a.relief_m for a in self.agreement]
        if any(later <= earlier for earlier, later in pairwise(reliefs)):
            raise ValueError("comparison.water.agreement: relief_m must rise")
        if reliefs[0] != self.min_relief_m:
            raise ValueError("comparison.water.agreement starts at min_relief_m")
        if self.pair_distance_m[0] >= self.pair_distance_m[1]:
            raise ValueError("comparison.water.pair_distance_m: near, far")
        return self

    def share_at(self, relief_m: float) -> float:
        """The measured share for a difference of height of at least ``min_relief_m``."""
        return next(a.share for a in reversed(self.agreement) if relief_m >= a.relief_m)


class ComparisonSettings(Section):
    ground: GroundSettings
    water: WaterSettings
    max_zones: int = Field(ge=2)
    layer: TileLayer

    @model_validator(mode="after")
    def _layer(self) -> Self:
        if self.layer.variable is not Variable.SPOT_RATING:
            raise ValueError("comparison.layer: draws spot_rating")
        if self.max_zones > len(self.layer.colours):
            raise ValueError("comparison.max_zones: more zones than colours")
        return self
