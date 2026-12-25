# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/registers.yaml``: the public registers of wells with a water
right (decision 0073). That their services are catalogued is checked by ``Settings``."""

from typing import Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section

_SHARE = Field(gt=0, lt=1)


class DepthAroundSettings(Section):
    nearest: PositiveInt
    min_wells: PositiveInt
    # A depth outside these is taken as a blank or a typing error.
    min_m: PositiveFloat
    max_m: PositiveFloat
    # The shares of the wells the range runs between.
    low: float = _SHARE
    high: float = _SHARE
    # How often a well left out fell inside its range, as measured.
    holds: float = _SHARE

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.low >= self.high or self.min_m >= self.max_m:
            raise ValueError("registers.depth: low < high and min_m < max_m")
        if self.min_wells > self.nearest:
            raise ValueError("registers.depth: min_wells is at most nearest")
        return self


class WellRegister(Section):
    id: str = Field(pattern=r"^[a-z]+(-[a-z]+)*$")
    service: str
    type_name: str = Field(min_length=1)
    # In degrees: west, south, east, north.
    extent: tuple[float, float, float, float]
    crs: str = Field(pattern=r"^EPSG:\d+$")
    geometry_field: str = Field(min_length=1)
    sort_field: str = Field(min_length=1)
    page_size: PositiveInt
    depth_field: str = Field(min_length=1)
    volume_field: str = Field(min_length=1)
    require: dict[str, list[str]]
    exclude: dict[str, list[str]]

    @model_validator(mode="after")
    def _extent(self) -> Self:
        west, south, east, north = self.extent
        if west >= east or south >= north:
            raise ValueError(f"registers.{self.id}: extent is west, south, east, north")
        return self

    @property
    def fields(self) -> list[str]:
        """The only fields asked for."""
        read = [self.geometry_field, self.depth_field, self.volume_field]
        return [*read, *(f for f in (*self.require, *self.exclude) if f not in read)]


class RegistersSettings(Section):
    searched_m: PositiveFloat
    listed: PositiveInt
    drawn: PositiveInt
    depth: DepthAroundSettings
    registers: list[WellRegister] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> Self:
        ids = [r.id for r in self.registers]
        if len(set(ids)) != len(ids):
            raise ValueError("registers.registers: ids are unique")
        return self


__all__ = ["DepthAroundSettings", "RegistersSettings", "WellRegister"]
