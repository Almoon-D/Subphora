# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/section.yaml``: the interpretive geological cross-section
(MASTER_PLAN §4.4).

Whether the lithology's service is catalogued and its ageing profile defined is checked
against the other sections by ``Settings``.
"""

from typing import Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section
from subphora.domain.block import ConstructionKind
from subphora.domain.layers import LayerDetail

_REST_QUERY = r"^/.+/MapServer/\d+/query$"
_UNIT = Field(ge=0, le=1)


class LithologyDataset(Section):
    service: str
    path: str = Field(pattern=_REST_QUERY)
    label_field: str = Field(min_length=1)
    page_size: PositiveInt
    window_m: float = Field(ge=0)
    detail: LayerDetail
    ageing: str = Field(min_length=1)


class BoreholeSettings(Section):
    depth_field: str = Field(min_length=1)
    ground_field: str = Field(min_length=1)
    max_distance_m: PositiveFloat
    max_count: PositiveInt


class SectionConfidence(Section):
    map_only: float = _UNIT
    evidence_range_m: PositiveFloat
    depth_range_m: PositiveFloat
    fault_zone_m: float = Field(ge=0)
    fault_factor: float = _UNIT
    map_reach_m: float = Field(ge=0)
    dip_reach_m: float = Field(ge=0)


class ConstructionSettings(Section):
    """The national map's vector tiles (docs/knowledge/ign-cnig.md)."""

    service: str
    # The tile path under the service, with {z}, {x} and {y}.
    path: str = Field(pattern=r"^/.*\{z\}.*\{x\}.*\{y\}.*$")
    zoom: int = Field(ge=0, le=17)
    # How the service says it holds no tile there.
    empty_statuses: list[int] = Field(min_length=1)
    class_field: str = Field(min_length=1)
    # Per layer of the tile, the classes drawn and what each one is.
    layers: dict[str, dict[str, ConstructionKind]] = Field(min_length=1)
    max_count: PositiveInt
    detail: LayerDetail


class BlockSettings(Section):
    min_side_m: PositiveFloat
    max_side_m: PositiveFloat
    max_columns: PositiveInt = Field(ge=2)
    same_well_m: PositiveFloat
    constructions: ConstructionSettings

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.min_side_m >= self.max_side_m:
            raise ValueError("block.min_side_m must be below block.max_side_m")
        return self


class TappedLine(Section):
    length_m: PositiveFloat
    lengths_m: list[PositiveFloat] = Field(min_length=1)
    turn_deg: float = Field(gt=0, lt=180)

    @model_validator(mode="after")
    def _offered(self) -> Self:
        if self.length_m not in self.lengths_m or sorted(set(self.lengths_m)) != self.lengths_m:
            raise ValueError("from_tap.lengths_m rise and hold length_m")
        return self


class SectionSettings(Section):
    min_length_m: PositiveFloat
    max_length_m: PositiveFloat
    from_tap: TappedLine
    sample_m: PositiveFloat
    column_m: PositiveFloat
    row_m: PositiveFloat
    depth_m: PositiveFloat
    lithology: LithologyDataset
    bedding_direction_field: str = Field(min_length=1)
    dip_max_distance_m: PositiveFloat
    min_apparent_dip_deg: float = Field(gt=0, lt=90)
    boreholes: BoreholeSettings
    water_table_every_m: PositiveFloat
    confidence: SectionConfidence
    block: BlockSettings

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.min_length_m >= self.max_length_m:
            raise ValueError("min_length_m must be below max_length_m")
        offered = self.from_tap.lengths_m
        if offered[0] < self.min_length_m or offered[-1] > self.max_length_m:
            raise ValueError("from_tap.lengths_m lie between min_length_m and max_length_m")
        if not self.sample_m <= self.column_m <= self.min_length_m:
            raise ValueError("sample_m <= column_m <= min_length_m: a line has columns")
        if self.block.min_side_m < self.min_length_m:
            raise ValueError("block.min_side_m must be at least min_length_m")
        if self.block.max_side_m > self.max_length_m:
            raise ValueError("block.max_side_m must not exceed max_length_m")
        if self.row_m > self.depth_m:
            raise ValueError("row_m must not exceed depth_m")
        if self.confidence.map_reach_m > self.confidence.dip_reach_m:
            raise ValueError("a bedding measurement reaches at least as deep as the map alone")
        return self
