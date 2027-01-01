# Copyright (c) 2026 Almoon-D. All rights reserved.
"""How much rain soaks down to the aquifer under a land (decision 0076).

Cubic metres a year, from the national water-resources model: the mean of its last years, a dry
year and how many years reach that mean. It tells how fast the reserve is refilled by the rain
that falls on the land, never how much may be taken from it: the same aquifer feeds rivers and
other wells, and is fed from outside the land too. Where the model counts none, that is said,
never a zero.
"""

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel
from subphora.domain.potential import InputSource

type _Volume = Annotated[float, Field(ge=0)]


class RechargeUnknown(StrEnum):
    # The analysis was made before this existed.
    NOT_COMPUTED = "not_computed"
    # The model only counts it over the official groundwater bodies, and the land has none.
    OUTSIDE_AQUIFERS = "outside_aquifers"
    # The model does not cover the land.
    NO_DATA = "no_data"


class RechargeMarginOf(DomainModel):
    """How far the mean can be trusted: two versions of the model agree within ``factor``
    times, each way, at ``holds`` of the places compared."""

    factor: float = Field(gt=1)
    holds: float = Field(gt=0, lt=1)


class AreaRecharge(DomainModel):
    state: Literal["estimated", "unknown"]
    reason: RechargeUnknown | None = None
    # Cubic metres a year over the whole land: the mean, and a dry year (``dry_share`` of the
    # years were as dry or drier).
    mean_m3: _Volume | None = None
    dry_m3: _Volume | None = None
    dry_share: float | None = Field(default=None, gt=0, lt=0.5)
    # The share of the years that reach the mean.
    good_share: float | None = Field(default=None, gt=0, le=1)
    # The same mean as a depth of water over the part of the land the model counts, mm.
    mean_mm: float | None = Field(default=None, gt=0)
    # That part, as a share of the land.
    counted_share: float | None = Field(default=None, gt=0, le=1)
    # The hydrological years counted: from October of the first to September of the second.
    from_year: int | None = None
    to_year: int | None = None
    margin: RechargeMarginOf | None = None
    source: InputSource | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        figures = (
            self.mean_m3,
            self.dry_m3,
            self.dry_share,
            self.good_share,
            self.mean_mm,
            self.counted_share,
            self.from_year,
            self.to_year,
            self.margin,
            self.source,
        )
        if self.state == "unknown":
            if self.reason is None or any(f is not None for f in figures):
                raise ValueError("an unknown recharge says why and has no figures")
            return self
        if self.reason is not None or any(f is None for f in figures):
            raise ValueError("a recharge has every figure, its margin and its source")
        if (self.dry_m3 or 0) > (self.mean_m3 or 0):
            raise ValueError("a dry year is below the mean")
        return self


NOT_COMPUTED = AreaRecharge(state="unknown", reason=RechargeUnknown.NOT_COMPUTED)
