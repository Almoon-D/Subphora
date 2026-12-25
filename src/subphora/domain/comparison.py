# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The spots of one area compared with each other (decision 0060): which part of the farm
to look at first, and what the comparison rests on.

It is an order, never a score or a probability: zone 1 comes before zone 2 for the reasons
each carries, and nothing here says that water will be found. Where neither the ground nor
the depth to water tells the spots apart there are no zones, and each part says why.
"""

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel
from subphora.domain.potential import InputSource


class GroundState(StrEnum):
    # Some mapped units of the area give water clearly more easily than others.
    DIFFERS = "differs"
    # One unit, or units that give water about as easily.
    ALIKE = "alike"
    # The map's text names no material anywhere in the area.
    UNKNOWN = "unknown"
    # The geological map was not read.
    UNAVAILABLE = "unavailable"


class WaterState(StrEnum):
    # The ground rises enough for the water to lie clearly deeper in some places.
    DIFFERS = "differs"
    # Too flat to tell the depth to water of two spots apart.
    FLAT = "flat"


class GroundUnit(DomainModel):
    """A unit of the geological map inside the area."""

    # The map's own words; None where it says nothing.
    text: str | None
    # The materials the text names, in its order, and how easily that ground gives water
    # (0-1, an expert default); no material, no class.
    materials: tuple[str, ...]
    water_class: float | None = Field(ge=0, le=1)
    # 1 for the ground that gives water most easily in the area; None when not compared.
    group: int | None = Field(ge=1)
    area_m2: float = Field(gt=0)

    @model_validator(mode="after")
    def _classed(self) -> Self:
        if bool(self.materials) != (self.water_class is not None):
            raise ValueError("a unit has a class exactly when its text names a material")
        if self.group is not None and self.water_class is None:
            raise ValueError("only a unit with a class is compared")
        return self


class GroundTest(DomainModel):
    """How far the order of the grounds was tested on old boreholes near each other, on
    grounds as different as those the comparison tells apart."""

    pairs: int = Field(gt=0)
    within_m: float = Field(gt=0)
    # The share of pairs that agree with the order, and its interval: one that holds 0.5 does
    # not tell the order from chance.
    right: float = Field(ge=0, le=1)
    low: float = Field(ge=0, le=1)
    high: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low <= self.right <= self.high:
            raise ValueError("a share lies within its interval")
        return self


class GroundComparison(DomainModel):
    state: GroundState
    # None where the ground orders nothing, and in an analysis made before the test.
    # By how much water the pumping tests gave.
    tested: GroundTest | None = None
    # By which of the two found water, the other not (decision 0070).
    found: GroundTest | None = None
    # Why the map was not read.
    detail: str | None = None
    units: tuple[GroundUnit, ...] = ()
    source: InputSource | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        unavailable = self.state is GroundState.UNAVAILABLE
        if unavailable != (self.source is None) or unavailable != (self.detail is not None):
            raise ValueError("the ground has its source, or says why it was not read")
        if (self.tested or self.found) is not None and self.state is not GroundState.DIFFERS:
            raise ValueError("only an order of the grounds is tested")
        if unavailable and self.units:
            raise ValueError("a map not read has no units")
        return self


class WaterComparison(DomainModel):
    """The depth to water from one spot to another, by the height of the ground: in one
    groundwater body the water lies deeper under the higher ground."""

    state: WaterState
    # How much the ground rises within one ground group, the most of any.
    relief_m: float = Field(ge=0)
    # Metres deeper to the water per metre the ground rises.
    metres_per_metre: float = Field(gt=0)
    # The share of piezometer pairs, with at least the relief between neighbouring zones,
    # where the lower one had the shallower water; None when flat.
    agreement: float | None = Field(default=None, ge=0, le=1)
    # Whether the area lies in one groundwater body, the only case that was measured:
    # elsewhere the order holds as a rule of thumb and no metres of depth are given.
    measured_here: bool
    source: InputSource

    @model_validator(mode="after")
    def _agreement(self) -> Self:
        if (self.agreement is not None) != (self.state is WaterState.DIFFERS):
            raise ValueError("the agreement is of zones the water tells apart")
        return self


class Zone(DomainModel):
    """A part of the area no input tells apart, 1 the first to look at."""

    rank: int = Field(ge=1)
    area_m2: float = Field(gt=0)
    # The ground's group, and the texts of its units here (the largest first).
    ground_group: int = Field(ge=1)
    ground: tuple[str, ...]
    # Metres above the lowest part of the same ground; None where that ground is too flat to
    # tell its spots apart.
    above_low_m: float | None = Field(default=None, ge=0)
    above_high_m: float | None = Field(default=None, ge=0)
    # The metres its ground rises in all (its few highest cells may lie above); None when flat.
    ground_relief_m: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        low, high = self.above_low_m, self.above_high_m
        if (low is None) != (self.ground_relief_m is None):
            raise ValueError("a zone has heights exactly when its ground rises")
        if (low is None) != (high is None) or (low is not None and high is not None and low > high):
            raise ValueError("a zone's height range has two ordered ends or none")
        return self


class AreaComparison(DomainModel):
    # Empty when nothing tells the spots apart; otherwise two or more.
    zones: tuple[Zone, ...]
    ground: GroundComparison
    water: WaterComparison
    # The part of the area left out: the map's text there names no material.
    not_compared_m2: float = Field(ge=0)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if len(self.zones) == 1:
            raise ValueError("one zone compares nothing")
        if [z.rank for z in self.zones] != list(range(1, len(self.zones) + 1)):
            raise ValueError("zones are ranked 1, 2, 3…")
        told = self.ground.state is GroundState.DIFFERS or self.water.state is WaterState.DIFFERS
        if bool(self.zones) != told:
            raise ValueError("zones exist exactly when the ground or the water tells them apart")
        return self


class SpotComparison(DomainModel):
    """A spot of the area against the rest of it."""

    # Its zone, of how many; None where it is not compared.
    zone: int | None = Field(ge=1)
    zones: int = Field(ge=0)
    # The map's words for its ground; None where the map says nothing or was not read.
    ground: str | None
    # Metres above the lowest part of the same ground; None where that ground is too flat to
    # tell its spots apart.
    above_m: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _within(self) -> Self:
        if self.zone is not None and self.zone > self.zones:
            raise ValueError("a spot's zone is one of the area's")
        return self
