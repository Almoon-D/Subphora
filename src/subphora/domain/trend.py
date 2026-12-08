# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Trends of the water table, never forecasts (decision 0049).

A piezometer's trend is the slope of its level over the last years, with its seasonal
cycle and a bootstrap interval, or an explicit reason why there is none. A spot's scenario
is its depth to water at a few horizons "if the last years' trend continues", with its
range, the series' length and how many of its piezometers have a trend; never past 20
years, never called a prediction.
"""

from datetime import date
from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel

# A scenario never reaches past this many years (decision 0049: no longer extrapolation).
MAX_HORIZON_YEARS = 20


def _inside(low: float | None, value: float | None, high: float | None) -> bool:
    return low is not None and value is not None and high is not None and low <= value <= high


class TrendUnknown(StrEnum):
    # The last measurement is older than the configured age.
    TOO_OLD = "too_old"
    # The window's first and last months are fewer years apart than the threshold.
    NOT_ENOUGH_YEARS = "not_enough_years"
    # Enough years, but too few months with a reading.
    TOO_FEW_MONTHS = "too_few_months"


class LevelTrend(DomainModel):
    """A piezometer's water-table trend (m per year; positive rises) over ``window_years``
    before its last measurement, and its annual cycle (half the peak-to-trough range),
    each with its bootstrap interval at ``confidence``; or why there is none."""

    state: Literal["computed", "unknown"]
    reason: TrendUnknown | None = None
    window_years: float = Field(gt=0)
    # Readings its sources mark as taken while pumping, doubtful or wrong, left out of
    # the whole series (and of the level summary).
    left_out_flagged: int = Field(ge=0)
    # The window's first and last reading, its span in years and its months with a
    # reading; None when no reading falls in it.
    first: date | None = None
    last: date | None = None
    years: float | None = Field(default=None, ge=0)
    months: int | None = Field(default=None, ge=0)
    slope_m_per_year: float | None = None
    slope_low: float | None = None
    slope_high: float | None = None
    seasonal_m: float | None = Field(default=None, ge=0)
    seasonal_low: float | None = Field(default=None, ge=0)
    seasonal_high: float | None = Field(default=None, ge=0)
    # The month (1-12) the annual cycle peaks.
    high_month: int | None = Field(default=None, ge=1, le=12)
    confidence: float = Field(gt=0, lt=1)
    samples: int = Field(ge=1)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        figures = (
            self.slope_m_per_year,
            self.slope_low,
            self.slope_high,
            self.seasonal_m,
            self.seasonal_low,
            self.seasonal_high,
            self.high_month,
        )
        if self.state == "computed":
            if self.reason is not None or any(f is None for f in figures):
                raise ValueError("a computed trend has every figure and no reason")
            if None in (self.first, self.last, self.years, self.months):
                raise ValueError("a computed trend names its window")
            if not _inside(self.slope_low, self.slope_m_per_year, self.slope_high):
                raise ValueError("the slope lies inside its interval")
            if not _inside(self.seasonal_low, self.seasonal_m, self.seasonal_high):
                raise ValueError("the seasonal cycle lies inside its interval")
        elif self.reason is None or any(f is not None for f in figures):
            raise ValueError("an unknown trend says why and has no figures")
        if self.first is not None and self.last is not None and self.last < self.first:
            raise ValueError("the window ends after it starts")
        return self


class ScenarioUnknown(StrEnum):
    # The analysis was made before trends existed: compute the area again.
    NOT_COMPUTED = "not_computed"
    # The depth itself is unknown, so no scenario starts from it.
    DEPTH_UNKNOWN = "depth_unknown"
    # None of the piezometers the depth uses has a trend (not enough years, months, or
    # too old), or the depth rests only on the owner's wells.
    NOT_ENOUGH_YEARS = "not_enough_years"


class ScenarioHorizon(DomainModel):
    """The depth to water (m below ground, never negative) ``years`` from now if the trend
    continues, with the range of the depth and of the trend's interval."""

    years: int = Field(ge=1, le=MAX_HORIZON_YEARS)
    depth_m: float = Field(ge=0)
    low_m: float = Field(ge=0)
    high_m: float = Field(ge=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low_m <= self.depth_m <= self.high_m:
            raise ValueError("a scenario's depth lies inside its range")
        return self


class DepthScenario(DomainModel):
    """A spot's depth "if the last ``window_years``' trend continues": the piezometers'
    trends weighted as the depth weights them; or why there is none."""

    state: Literal["scenario", "unknown"]
    reason: ScenarioUnknown | None = None
    window_years: float | None = Field(default=None, gt=0)
    # The threshold below which a series has "not enough years".
    min_years: float | None = Field(default=None, gt=0)
    # The public piezometers the depth uses, and those of them with a trend.
    piezometers: int = Field(default=0, ge=0)
    with_trend: int = Field(default=0, ge=0)
    slope_m_per_year: float | None = None
    slope_low: float | None = None
    slope_high: float | None = None
    # The shortest and longest series among those used (years), and their window.
    shortest_years: float | None = Field(default=None, ge=0)
    longest_years: float | None = Field(default=None, ge=0)
    first: date | None = None
    last: date | None = None
    confidence: float | None = Field(default=None, gt=0, lt=1)
    horizons: tuple[ScenarioHorizon, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.with_trend > self.piezometers:
            raise ValueError("only the piezometers used can have a trend")
        figures = (
            self.window_years,
            self.min_years,
            self.slope_m_per_year,
            self.slope_low,
            self.slope_high,
            self.shortest_years,
            self.longest_years,
            self.first,
            self.last,
            self.confidence,
        )
        if self.state == "scenario":
            if self.reason is not None or any(f is None for f in figures) or not self.horizons:
                raise ValueError("a scenario has every figure, its horizons and no reason")
            if self.with_trend < 1:
                raise ValueError("a scenario rests on at least one trend")
            if not _inside(self.slope_low, self.slope_m_per_year, self.slope_high):
                raise ValueError("the slope lies inside its interval")
            years = [h.years for h in self.horizons]
            if sorted(set(years)) != years:
                raise ValueError("the horizons are distinct and ascending")
        elif self.reason is None or self.horizons or self.slope_m_per_year is not None:
            raise ValueError("an unknown scenario says why and has no figures")
        return self


NOT_COMPUTED = DepthScenario(state="unknown", reason=ScenarioUnknown.NOT_COMPUTED)
