# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The soil profile at a point, from the surface to 2 m, and the water it holds for plants
(decision 0047): context beside the detailed map, never an input of the potential index.

Every value carries SoilGrids' 5 % and 95 % quantiles beside its median, and the profile
says on which grid it was read (SoilGrids' own 250 m cells), from which source and when.
A layer where SoilGrids maps no soil (sea, water, built-up land) says so; its water is
then unknown, and the profile's total says it is incomplete rather than add a zero.
"""

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel
from subphora.domain.potential import InputSource


class Quantiles(DomainModel):
    """A value with its 90 % prediction interval: the 5 % quantile, the median and the
    95 % quantile, as SoilGrids publishes them."""

    low: float
    central: float
    high: float


class SoilValues(DomainModel):
    """One layer's properties: clay, sand and silt (% by weight of the fine earth), organic
    carbon (g/kg), bulk density of the fine earth (kg/dm³) and coarse fragments (% by
    volume)."""

    clay: Quantiles
    sand: Quantiles
    silt: Quantiles
    soc: Quantiles
    bdod: Quantiles
    cfvo: Quantiles


class LayerWater(DomainModel):
    """A layer's plant-available water, in mm: from its medians, and the lowest and highest
    over every combination of its quantiles (a bound, not a probability interval)."""

    mm: float = Field(ge=0)
    low_mm: float = Field(ge=0)
    high_mm: float = Field(ge=0)
    # The measured bulk density lay beyond the equations' range and was held at its limit.
    density_limited: bool
    # Clay or organic matter beyond the soils the equations were fitted on.
    outside_range: bool

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low_mm <= self.mm <= self.high_mm:
            raise ValueError("a layer's water lies inside its range")
        return self


class SoilLayer(DomainModel):
    top_cm: int = Field(ge=0)
    bottom_cm: int = Field(gt=0)
    # None where SoilGrids maps no soil at this depth.
    values: SoilValues | None
    water: LayerWater | None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.bottom_cm <= self.top_cm:
            raise ValueError("a layer ends below its top")
        if self.values is None and self.water is not None:
            raise ValueError("a layer without soil has no water")
        return self


class ProfileWater(DomainModel):
    """The whole profile's available water, the sum of its layers'. The range adds the
    layers' lows and highs: it assumes their errors move together, so it is wide."""

    mm: float = Field(ge=0)
    low_mm: float = Field(ge=0)
    high_mm: float = Field(ge=0)
    top_cm: int = Field(ge=0)
    bottom_cm: int = Field(gt=0)


class ProfileState(StrEnum):
    # Every layer has soil.
    COMPLETE = "complete"
    # Some layers have no soil mapped: the total is not given.
    PARTIAL = "partial"
    # SoilGrids maps no soil at the cell (sea, inland water, built-up land).
    NO_SOIL = "no_soil"


class BelowState(StrEnum):
    # The geological map's unit at the point, drawn below the soil as interpretation.
    MAPPED = "mapped"
    # The geological map has no unit at the point.
    NOT_MAPPED = "not_mapped"
    # The geological map could not be read now; the reason is given.
    UNAVAILABLE = "unavailable"


class BelowProfile(DomainModel):
    """What the geological map shows under the soil, at the point: an interpretation, with
    nothing known below the evidence."""

    state: BelowState
    # The unit's description on the map (MAGNA 1:50,000), when mapped.
    label: str | None = None
    source: InputSource | None = None
    detail: str | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.state is BelowState.MAPPED) != (self.label is not None):
            raise ValueError("a mapped unit has its label, and only it")
        if self.state is BelowState.UNAVAILABLE and not self.detail:
            raise ValueError("an unavailable map says why")
        return self


class SoilProfile(DomainModel):
    longitude: float
    latitude: float
    # The SoilGrids cell read: its centre in degrees and its side in metres.
    cell_longitude: float
    cell_latitude: float
    cell_m: float = Field(gt=0)
    state: ProfileState
    layers: tuple[SoilLayer, ...] = Field(min_length=1)
    # None unless every layer has soil.
    water: ProfileWater | None
    # The units of SoilValues' fields, by field name.
    units: dict[str, str]
    source: InputSource
    # The reference of the equations that give the available water.
    method: str = Field(min_length=1)
    # Under the soil, when it was asked for.
    below: BelowProfile | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        with_soil = [layer.values is not None for layer in self.layers]
        expected = (
            ProfileState.COMPLETE
            if all(with_soil)
            else ProfileState.NO_SOIL
            if not any(with_soil)
            else ProfileState.PARTIAL
        )
        if self.state is not expected:
            raise ValueError(f"a profile with these layers is {expected}, not {self.state}")
        if (self.water is not None) != (self.state is ProfileState.COMPLETE):
            raise ValueError("only a complete profile has its total water")
        return self


__all__ = [
    "BelowProfile",
    "BelowState",
    "LayerWater",
    "ProfileState",
    "ProfileWater",
    "Quantiles",
    "SoilLayer",
    "SoilProfile",
    "SoilValues",
]
