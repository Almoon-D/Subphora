# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The old public boreholes nearest to an area and what their pumping tests gave: facts of
those places, listed as they are. They estimate nothing for the area (decision 0068)."""

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel
from subphora.domain.provenance import Provenance


class PumpingTest(DomainModel):
    flow_l_s: float = Field(gt=0)
    # How far the water fell while pumping, in metres below its level at rest.
    drawdown_m: float = Field(gt=0)
    # None where the sheet gives no date.
    year: int | None = Field(ge=1800, le=2200)


class Outcome(StrEnum):
    """What became of a borehole, as its sheet tells it (decision 0070)."""

    # It gave a useful flow, or was lined with water in it.
    FOUND = "found"
    # The drillers gave it up: dry, salty, too little water, or left without a lining.
    NOT_FOUND = "not_found"
    # The sheet does not tell.
    UNCLEAR = "unclear"


class OldBorehole(DomainModel):
    id: str = Field(min_length=1)
    # The place's name in the archive, None without one.
    place: str | None
    # From the area's outline; 0 inside it.
    distance_m: float = Field(ge=0)
    depth_m: float = Field(gt=0)
    year: int | None = Field(ge=1800, le=2200)
    # What the drillers noted, word for word (in Spanish).
    remark: str | None
    # Its pumping test's step with the most flow; None when it has no usable test.
    test: PumpingTest | None
    # None in an analysis made before outcomes were read.
    outcome: Outcome | None = None


class OldBoreholes(DomainModel):
    """Those within ``searched_m`` that say most, nearest first."""

    searched_m: float = Field(gt=0)
    # False when the archive did not answer for all of them.
    complete: bool
    # None when nothing was read.
    provenance: Provenance | None
    boreholes: tuple[OldBorehole, ...]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.boreholes and self.provenance is None:
            raise ValueError("boreholes come with their provenance")
        distances = [b.distance_m for b in self.boreholes]
        if distances != sorted(distances) or any(d > self.searched_m for d in distances):
            raise ValueError("boreholes are listed from the nearest, within the search")
        return self


__all__ = ["OldBorehole", "OldBoreholes", "Outcome", "PumpingTest"]
