# Copyright (c) 2026 Almoon-D. All rights reserved.
"""What the views of an area say of it (decision 0070): how deep its water is, how often
boreholes on ground like its own found any, and the places around where that is known."""

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel


class DepthRange(DomainModel):
    """The depth to the water over the area, from its nearest to its deepest cells."""

    low_m: float = Field(ge=0)
    high_m: float = Field(ge=0)
    # Half the range of the estimate at a cell, the middle one of the area: a difference
    # inside the area smaller than this is not measured.
    margin_m: float = Field(ge=0)
    # The part of the area with an estimate.
    known_share: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.low_m > self.high_m:
            raise ValueError("a depth range has two ordered ends")
        return self


class ChanceKind(StrEnum):
    """The kinds of ground whose old boreholes were counted apart."""

    # Over a groundwater body of the basin plans, on ground that gives water easily.
    EASY = "easy"
    # Over one, on any other ground.
    OTHER = "other"
    # Outside every body.
    OUTSIDE = "outside"


class Chance(DomainModel):
    """Of the boreholes the State drilled on a kind of ground, the share that found water: a
    count of the past with its interval, never a promise for one spot."""

    kind: ChanceKind
    share: float = Field(ge=0, le=1)
    low: float = Field(ge=0, le=1)
    high: float = Field(ge=0, le=1)
    boreholes: int = Field(gt=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low <= self.share <= self.high:
            raise ValueError("a share lies within its interval")
        return self


class ChancePart(DomainModel):
    chance: Chance
    area_m2: float = Field(gt=0)


class AreaChance(DomainModel):
    # The kinds of ground in the area, the best share first.
    parts: tuple[ChancePart, ...] = Field(min_length=1)
    # Over a groundwater body whose ground the geological map does not name: not told.
    unknown_m2: float = Field(ge=0)

    @model_validator(mode="after")
    def _each_once(self) -> Self:
        kinds = [part.chance.kind for part in self.parts]
        if len(set(kinds)) != len(kinds):
            raise ValueError("each kind of ground is told once")
        return self


class KnownKind(StrEnum):
    PIEZOMETER = "piezometer"
    OLD_WELL = "old_well"
    BOREHOLE = "borehole"
    # A well with a water right (decision 0073): nobody told whether there is water.
    REGISTERED = "registered"


class KnownPlace(DomainModel):
    """A place where someone has seen whether there is water below, or holds a right to
    take it. It says so of itself."""

    kind: KnownKind
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    # From the area's outline; 0 inside it.
    distance_m: float = Field(ge=0)
    # Its position may be this far off.
    position_m: float = Field(gt=0)
    # None where nobody told: a right to take water, and nothing seen.
    water: bool | None
    # The year of the last level, or of the drilling; None where the source gives none.
    year: int | None = Field(default=None, ge=1800, le=2200)
    # Metres down to the water, and the most litres per second pumped, where they are known.
    level_m: float | None = None
    flow_l_s: float | None = Field(default=None, gt=0)
    # How deep the borehole went, where its source says.
    depth_m: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _seen_or_only_a_right(self) -> Self:
        if (self.water is None) != (self.kind is KnownKind.REGISTERED):
            raise ValueError("only a well known by its right says nothing of its water")
        return self


class KnownWater(DomainModel):
    within_m: float = Field(gt=0)
    # The nearest first.
    places: tuple[KnownPlace, ...]

    @model_validator(mode="after")
    def _nearest_first(self) -> Self:
        distances = [p.distance_m for p in self.places]
        if distances != sorted(distances) or any(d > self.within_m for d in distances):
            raise ValueError("places are listed from the nearest, within the search")
        return self


__all__ = [
    "AreaChance",
    "Chance",
    "ChanceKind",
    "ChancePart",
    "DepthRange",
    "KnownKind",
    "KnownPlace",
    "KnownWater",
]
