# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/soil.yaml``: the soil profile read from SoilGrids, the
plant-available water of Saxton and Rawls (2006), and the surface-water occurrence of the
JRC, all context beside the detailed map (decision 0047).

Whether each service is catalogued is checked against the source catalogue by ``Settings``.
"""

from itertools import pairwise
from typing import Literal, Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section
from subphora.config.national import TileLayer
from subphora.domain.layers import LayerDetail
from subphora.domain.potential import Variable

# SoilGrids' property names, in the order a profile lists them.
type Property = Literal["clay", "sand", "silt", "soc", "bdod", "cfvo"]
PROPERTIES: tuple[Property, ...] = ("clay", "sand", "silt", "soc", "bdod", "cfvo")
type Quantile = Literal["low", "central", "high"]
QUANTILES: tuple[Quantile, ...] = ("low", "central", "high")


class Depth(Section):
    label: str = Field(min_length=1)
    top_cm: int = Field(ge=0)
    bottom_cm: int = Field(gt=0)

    @property
    def thickness_mm(self) -> float:
        return (self.bottom_cm - self.top_cm) * 10.0


class PropertySource(Section):
    service: str = Field(min_length=1)
    # Mapped integers divided by this give the value in ``unit``.
    divisor: PositiveFloat
    unit: str = Field(min_length=1)


class Quantiles(Section):
    low: str = Field(min_length=1)
    central: str = Field(min_length=1)
    high: str = Field(min_length=1)

    def name(self, which: Quantile) -> str:
        return {"low": self.low, "central": self.central, "high": self.high}[which]


class ProfileSettings(Section):
    # The grid's CRS as a PROJ string (SoilGrids' Homolosine has no EPSG code).
    crs: str = Field(min_length=1)
    cell_m: PositiveFloat
    window_m: PositiveFloat
    detail: LayerDetail
    quantiles: Quantiles
    depths: list[Depth] = Field(min_length=1)
    properties: dict[Property, PropertySource]
    nodata_value: int

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if set(self.properties) != set(PROPERTIES):
            raise ValueError(f"soil.profile.properties: exactly {list(PROPERTIES)}")
        if self.window_m % self.cell_m:
            raise ValueError("soil.profile.window_m: a whole number of cells")
        for upper, lower in pairwise(self.depths):
            if lower.top_cm != upper.bottom_cm:
                raise ValueError("soil.profile.depths: each starts where the one above ends")
        if self.depths[0].top_cm != 0:
            raise ValueError("soil.profile.depths: the first starts at the surface")
        if any(d.bottom_cm <= d.top_cm for d in self.depths):
            raise ValueError("soil.profile.depths: each ends below its top")
        return self

    def coverage(self, prop: Property, depth: Depth, which: Quantile) -> str:
        return f"{prop}_{depth.label}_{self.quantiles.name(which)}"

    @property
    def bottom_cm(self) -> int:
        return self.depths[-1].bottom_cm


class Estimate(Section):
    """A first estimate of Saxton and Rawls: a sum over sand, clay and organic matter."""

    sand: float
    clay: float
    om: float
    sand_om: float
    clay_om: float
    sand_clay: float
    constant: float


class Correction(Section):
    """θ = t + (t2 * t² + t * t + constant)."""

    t2: float
    t: float
    constant: float


class Equation(Section):
    estimate: Estimate
    correction: Correction


class Saturation(Section):
    sand: float
    constant: float


class WaterSettings(Section):
    source: str = Field(min_length=20)
    wilting_point: Equation
    field_capacity: Equation
    saturation_excess: Equation
    saturation: Saturation
    particle_density: PositiveFloat
    density_share: PositiveFloat
    density_factor: tuple[PositiveFloat, PositiveFloat]
    organic_matter_per_carbon: PositiveFloat
    max_clay: float = Field(gt=0, le=1)
    max_organic_matter_pct: PositiveFloat

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        low, high = self.density_factor
        if low >= high:
            raise ValueError("soil.water.density_factor: low, high")
        return self


class SurfaceWaterSettings(Section):
    service: str = Field(min_length=1)
    file: str = Field(pattern=r"\{row:010d\}.*\{column:010d\}")
    tile_px: PositiveInt
    pixel_deg: PositiveFloat
    origin: tuple[float, float]
    no_data: int = Field(ge=0, le=255)
    detail: LayerDetail
    layer: TileLayer

    @model_validator(mode="after")
    def _layer(self) -> Self:
        if self.layer.variable is not Variable.SURFACE_WATER_PCT:
            raise ValueError("soil.surface_water.layer: draws surface_water_pct")
        return self

    def tile_of(self, lon: float, lat: float) -> tuple[int, int]:
        """The pixel offsets (row, column) of the tile holding a point."""
        west, north = self.origin
        size = self.tile_px * self.pixel_deg
        column = int((lon - west) // size) * self.tile_px
        row = int((north - lat) // size) * self.tile_px
        return row, column


class SoilSettings(Section):
    profile: ProfileSettings
    water: WaterSettings
    layer: TileLayer
    surface_water: SurfaceWaterSettings

    @model_validator(mode="after")
    def _layers(self) -> Self:
        if self.layer.variable is not Variable.SOIL_WATER_MM:
            raise ValueError("soil.layer: draws soil_water_mm")
        if self.layer.id == self.surface_water.layer.id:
            raise ValueError("soil: the two layers have their own ids")
        return self

    @property
    def layers(self) -> tuple[TileLayer, TileLayer]:
        return self.layer, self.surface_water.layer


__all__ = [
    "PROPERTIES",
    "QUANTILES",
    "Depth",
    "Equation",
    "ProfileSettings",
    "Property",
    "Quantile",
    "SoilSettings",
    "SurfaceWaterSettings",
    "WaterSettings",
]
