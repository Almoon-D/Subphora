# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/recharge.yaml``: how much rain soaks down to the aquifer
(decision 0076), and the files that hold it, ``config/defaults/recharge/``."""

from datetime import date
from pathlib import Path

from pydantic import Field, PositiveInt

from subphora.config.base import Section
from subphora.domain.layers import LayerDetail


class RechargeFile(Section):
    name: str = Field(pattern=r"^[a-z]+\.tif$")
    crs: str = Field(min_length=1)


class RechargeMargin(Section):
    """How often two versions of the model agree within a factor."""

    factor: float = Field(gt=1)
    holds: float = Field(gt=0, lt=1)
    places: PositiveInt
    measured_on: date


class RechargeSettings(Section):
    service: str = Field(min_length=1)
    detail: LayerDetail
    read_on: date
    first_year: PositiveInt
    years: int = Field(ge=10)
    dry_share: float = Field(gt=0, lt=0.5)
    files: dict[str, RechargeFile] = Field(min_length=1)
    margin: RechargeMargin

    @property
    def last_year(self) -> int:
        """The year in which the last hydrological year ends."""
        return self.first_year + self.years

    def path(self, config_dir: Path, grid: str) -> Path:
        return config_dir / "defaults" / "recharge" / self.files[grid].name


__all__ = ["RechargeFile", "RechargeMargin", "RechargeSettings"]
