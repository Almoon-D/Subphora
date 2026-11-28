# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Recent rainfall at AEMET's climate stations: a context layer, never a model input
(decisions 0003, 0045).

Each station carries its twelve monthly totals of the last complete hydrological year as
AEMET published them, their sum, the station's normal annual total with the number of
years behind it, and the year's total as a percentage of the normal. A month AEMET did
not publish stays missing: the year's total is then not computed (never filled in), and
a station without a usable normal is shown without a comparison. Points only: nothing is
interpolated between stations.
"""

import math
from datetime import date
from enum import StrEnum
from typing import Self

from pydantic import AwareDatetime, Field, model_validator

from subphora.domain import DomainModel
from subphora.domain.provenance import Provenance

_MONTHS = 12
# The percentage stored is the ratio of the stored totals, to this tolerance.
_TOLERANCE = 1e-6


class RainfallState(StrEnum):
    # The year is complete and the station has a normal: compared.
    COMPARED = "compared"
    # A month of the year is missing at AEMET: no total, no comparison.
    INCOMPLETE_YEAR = "incomplete_year"
    # The year is complete but the station has no normal, or too few years behind it.
    NO_NORMAL = "no_normal"


class MonthTotal(DomainModel):
    # The month's first day.
    month: date
    total_mm: float | None = Field(default=None, ge=0)


class StationRainfall(DomainModel):
    # AEMET's climatological id (indicativo).
    station: str = Field(min_length=1)
    name: str = Field(min_length=1)
    province: str
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    altitude_m: float | None = None
    months: tuple[MonthTotal, ...] = Field(min_length=_MONTHS, max_length=_MONTHS)
    total_mm: float | None = Field(default=None, ge=0)
    normal_mm: float | None = Field(default=None, gt=0)
    normal_years: int | None = Field(default=None, gt=0)
    percent_of_normal: float | None = Field(default=None, ge=0)
    state: RainfallState

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        complete = all(m.total_mm is not None for m in self.months)
        if complete != (self.total_mm is not None):
            raise ValueError("a station has a year's total exactly when every month has one")
        if complete:
            total = sum(m.total_mm or 0.0 for m in self.months)
            if not math.isclose(total, self.total_mm or 0.0, abs_tol=0.05):
                raise ValueError("the year's total is the sum of its months")
        if (self.normal_mm is None) != (self.normal_years is None):
            raise ValueError("a normal states the years behind it")
        compared = self.total_mm is not None and self.normal_mm is not None
        if compared != (self.percent_of_normal is not None):
            raise ValueError("a percentage of the normal needs the year's total and a normal")
        if compared:
            ratio = 100 * (self.total_mm or 0.0) / (self.normal_mm or 1.0)
            if not math.isclose(ratio, self.percent_of_normal or 0.0, rel_tol=_TOLERANCE):
                raise ValueError("the percentage is the year's total over the normal")
        expected = (
            RainfallState.INCOMPLETE_YEAR
            if not complete
            else RainfallState.COMPARED
            if compared
            else RainfallState.NO_NORMAL
        )
        if self.state is not expected:
            raise ValueError(f"a station in this state is {expected}, not {self.state}")
        return self


class RainfallLayer(DomainModel):
    """The stations of one hydrological year, as the build read them."""

    first_month: date
    last_month: date
    built_at: AwareDatetime
    # Dated by the oldest answer the layer was made of.
    source: Provenance
    stations: tuple[StationRainfall, ...]

    @model_validator(mode="after")
    def _year(self) -> Self:
        months = (self.last_month.year - self.first_month.year) * _MONTHS + (
            self.last_month.month - self.first_month.month
        )
        if months != _MONTHS - 1 or self.first_month.day != 1 or self.last_month.day != 1:
            raise ValueError("a hydrological year runs twelve months, named by their first day")
        for station in self.stations:
            if (station.months[0].month, station.months[-1].month) != (
                self.first_month,
                self.last_month,
            ):
                raise ValueError(f"station {station.station}: its months are not the layer's")
        return self


class RainfallClass(DomainModel):
    # Percent of the normal: from min (inclusive) to max; None is open-ended.
    min: float | None
    max: float | None
    colour: str = Field(pattern=r"^#[0-9a-f]{6}$")


class RainfallMap(DomainModel):
    """What the map draws: the layer once built, and its colours by percent of normal."""

    built: bool
    layer: RainfallLayer | None
    classes: tuple[RainfallClass, ...] = Field(min_length=1)
    visible: bool
    opacity: float = Field(ge=0, le=1)
    tap_radius_px: int = Field(gt=0)

    @model_validator(mode="after")
    def _built(self) -> Self:
        if self.built != (self.layer is not None):
            raise ValueError("a rainfall map has a layer exactly when it is built")
        return self
