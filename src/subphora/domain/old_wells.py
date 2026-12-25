# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The dated water levels of the inventory's old wells around an area (decision 0063): what
the depth to water rests on where no piezometer is near enough. Written beside the area's
map, so that a tap reads the same wells as the map."""

from pydantic import Field

from subphora.domain import DomainModel
from subphora.domain.provenance import Provenance


class OldWell(DomainModel):
    id: str = Field(min_length=1)
    # In the CRS of the wells' set.
    x: float
    y: float
    # The height of the ground at the well; None where the inventory does not say.
    ground_m: float | None
    # Metres below the ground to the water: the median of its last years with readings.
    depth_m: float = Field(ge=0)
    # The year of its last reading.
    year: int = Field(ge=1800, le=2200)


class OldWellLevels(DomainModel):
    crs: str = Field(min_length=1)
    provenance: Provenance
    wells: tuple[OldWell, ...] = Field(min_length=1)


__all__ = ["OldWell", "OldWellLevels"]
