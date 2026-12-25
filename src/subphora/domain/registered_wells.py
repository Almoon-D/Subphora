# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The wells with a water right near an area, as the basin authority's public register has
them, and how deep they go (decision 0073). A right says that somebody asked for water there
and was granted it: it is not a measurement of a level or a flow, and it promises nothing for
the area. No file number, holder or use is read."""

from typing import Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel
from subphora.domain.provenance import Provenance


class RegisteredWell(DomainModel):
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    # From the land's outline; 0 inside it.
    distance_m: float = Field(ge=0)
    # None where the register gives none that can be believed.
    depth_m: float | None = Field(gt=0)
    # What the right allows, in m³ a year; None where the register gives none.
    volume_m3: float | None = Field(gt=0)


class DepthAround(DomainModel):
    """How deep the nearest wells go, and how often such a range held a well left out."""

    wells: int = Field(ge=1)
    low_m: float = Field(gt=0)
    central_m: float = Field(gt=0)
    high_m: float = Field(gt=0)
    holds: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low_m <= self.central_m <= self.high_m:
            raise ValueError("low_m <= central_m <= high_m")
        return self


class RegisteredWells(DomainModel):
    searched_m: float = Field(gt=0)
    # Whether a register that can be read has wells in this part of Spain.
    published: bool
    # False when a register did not answer.
    complete: bool
    # Wells in force within ``searched_m``.
    count: int = Field(ge=0)
    # None with too few wells of known depth.
    depth: DepthAround | None
    # The nearest ones, nearest first.
    wells: tuple[RegisteredWell, ...]
    # One per register that answered.
    provenance: tuple[Provenance, ...]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.count and not self.provenance:
            raise ValueError("wells come with their provenance")
        if not self.published and (self.count or not self.complete):
            raise ValueError("wells come from a register that is published")
        if len(self.wells) > self.count or bool(self.wells) != bool(self.count):
            raise ValueError("the wells listed are among those counted")
        distances = [w.distance_m for w in self.wells]
        if distances != sorted(distances) or any(d > self.searched_m for d in distances):
            raise ValueError("wells are listed from the nearest, within the search")
        return self


__all__ = ["DepthAround", "RegisteredWell", "RegisteredWells"]
