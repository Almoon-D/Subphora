# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Whether the water lasts through a drought (decision 0070).

A piezometer with a long enough series keeps how far its water fell below its usual level in
its worst month, and how far it goes up and down in an ordinary year. A spot's outlook is what
the piezometers around it give for it: how far the water would fall there, how deep a well must
go to stay in the water, and whether the level has been falling for years. Each figure comes
with how often it held on piezometers estimated without their own series; where none is near,
"unknown" and why. Nothing here says what a pump would draw down.
"""

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel

type _Share = Annotated[float, Field(ge=0, le=1)]


class DroughtRecord(DomainModel):
    """How a piezometer's water fell, over its months with a reading from ``first`` to
    ``last`` (the first day of each)."""

    # Metres from its usual level (``Piezometer.level_m``) down to its lowest month; 0 when no
    # month was lower.
    drop_m: float = Field(ge=0)
    # The first day of that month.
    lowest: date
    # The median, over its years with enough months, of the highest month minus the lowest.
    yearly_m: float = Field(ge=0)
    first: date
    last: date

    @model_validator(mode="after")
    def _inside(self) -> Self:
        if not self.first <= self.lowest <= self.last:
            raise ValueError("the lowest month lies inside the record")
        return self


class RainMemory(StrEnum):
    """Which rain a level follows (decision 0071)."""

    # That of the last months: it rises soon after it rains and runs down soon after.
    RECENT = "recent"
    # That of several years together: a slow reserve.
    YEARS = "years"
    # None that can be told: pumping, a river or a canal may move it more.
    NOT_RAIN = "not_rain"


class DroughtUnknown(StrEnum):
    # The analysis or the imported levels were made before this existed.
    NOT_COMPUTED = "not_computed"
    # The spot lies in no groundwater body, or its ground elevation is unknown.
    NO_BODY = "no_body"
    # Too few piezometers of the body near enough with enough years.
    NO_RECORD_NEARBY = "no_record_nearby"


class LevelCourse(StrEnum):
    """What the level around a spot has done over the last years."""

    FALLING = "falling"
    NOT_FALLING = "not_falling"
    UNCLEAR = "unclear"


class DroughtOutlook(DomainModel):
    state: Literal["estimated", "unknown"]
    reason: DroughtUnknown | None = None
    # Metres below its usual level the water would reach in its worst month since
    # ``from_year``, with the range that held ``range_holds`` of the piezometers left out.
    drop_m: float | None = Field(default=None, ge=0)
    drop_low_m: float | None = Field(default=None, ge=0)
    drop_high_m: float | None = Field(default=None, ge=0)
    range_holds: _Share | None = None
    # Metres between the highest and the lowest month of an ordinary year.
    yearly_m: float | None = Field(default=None, ge=0)
    # A well this deep (metres below the ground) would have stayed in the water: it was so for
    # ``safe_holds`` of the piezometers left out. None where the depth to the water is unknown
    # or comes from old wells, for which it is not measured.
    safe_depth_m: float | None = Field(default=None, ge=0)
    safe_holds: _Share | None = None
    course: LevelCourse | None = None
    # How often that course was right on the piezometers left out; None when it is unclear.
    course_right: _Share | None = None
    # Which rain the level follows, and how often that answer was right on the piezometers
    # left out; both None where the piezometers around do not agree.
    rain: RainMemory | None = None
    rain_right: _Share | None = None
    from_year: int | None = None
    piezometers: int = Field(default=0, ge=0)
    nearest_m: float | None = Field(default=None, ge=0)
    # The years in which those piezometers had their lowest month, the commonest first.
    worst_years: tuple[int, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        figures = (
            self.drop_m,
            self.drop_low_m,
            self.drop_high_m,
            self.range_holds,
            self.yearly_m,
            self.course,
            self.from_year,
            self.nearest_m,
        )
        if (self.safe_depth_m is None) != (self.safe_holds is None):
            raise ValueError("a safe depth comes with how often it held")
        if (self.rain is None) != (self.rain_right is None):
            raise ValueError("the rain a level follows comes with how often that is right")
        if self.state == "unknown":
            if self.reason is None or any(
                f is not None for f in (*figures, self.safe_depth_m, self.rain)
            ):
                raise ValueError("an unknown outlook says why and has no figures")
            return self
        if self.reason is not None or any(f is None for f in figures) or not self.worst_years:
            raise ValueError("an outlook has every figure and no reason")
        if self.piezometers < 1:
            raise ValueError("an outlook rests on at least one piezometer")
        if not (self.drop_low_m or 0) <= (self.drop_m or 0) <= (self.drop_high_m or 0):
            raise ValueError("the drop lies inside its range")
        if (self.course is LevelCourse.UNCLEAR) != (self.course_right is None):
            raise ValueError("a course that is not clear has no measured frequency")
        return self


NOT_COMPUTED = DroughtOutlook(state="unknown", reason=DroughtUnknown.NOT_COMPUTED)
