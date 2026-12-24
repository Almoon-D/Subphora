# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/parcel.yaml``: the detailed potential map of an area of
interest (MASTER_PLAN §4.3, parcel scale).

Whether each service is catalogued, each ageing profile and tile layer defined, and each
distance cap at least its lookup's last break is checked against the other sections by
``Settings``.
"""

from pathlib import Path
from typing import Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section
from subphora.config.national import TerrainCoverage
from subphora.domain.layers import LayerDetail

_REST_QUERY = r"^/.+/MapServer/\d+/query$"


class ParcelTerrain(Section):
    service: str
    model: str = Field(min_length=1)
    # Per national grid id.
    coverages: dict[str, TerrainCoverage] = Field(min_length=1)
    window_m: PositiveFloat
    overlap_m: float = Field(ge=0)
    detail: LayerDetail
    ageing: str = Field(min_length=1)


class FaultsDataset(Section):
    service: str
    path: str = Field(pattern=_REST_QUERY)
    type_field: str = Field(min_length=1)
    kinds: list[str] = Field(min_length=1)
    exclude: list[str]
    page_size: PositiveInt
    radius_m: PositiveFloat
    detail: LayerDetail
    ageing: str = Field(min_length=1)

    def is_fault(self, kind: str) -> bool:
        return kind not in self.exclude and any(kind.startswith(k) for k in self.kinds)


class BeddingDataset(Section):
    service: str
    path: str = Field(pattern=_REST_QUERY)
    kind_field: str = Field(min_length=1)
    dip_field: str = Field(min_length=1)
    kinds: list[str] = Field(min_length=1)
    page_size: PositiveInt
    max_distance_m: PositiveFloat
    detail: LayerDetail
    ageing: str = Field(min_length=1)


class ParcelVegetation(Section):
    """The national map's late-summer composite read again around the area at the bands'
    full resolution (decision 0045), with a finer irrigation mask. Read only where the
    national validation admitted the criterion in a domain of the area."""

    read_cell_m: PositiveFloat
    # Pixels a zoom-12 SIGPAC tile is burnt into (the national map's is coarser).
    irrigation_raster_px: PositiveInt


class CandidateSettings(Section):
    count: PositiveInt
    min_confidence: float = Field(ge=0, le=1)
    min_separation_m: float = Field(ge=0)
    # An input present in at least this share of the area must be present at a candidate.
    min_input_share: float = Field(gt=0, le=1)
    # Half-width of the square whose mean index orders candidates of equal index.
    neighbourhood_m: float = Field(ge=0)
    # Indices this close to the highest are a tie.
    tie_index: float = Field(ge=0, le=1)


class JobSettings(Section):
    workers: PositiveInt
    poll_after_s: PositiveFloat
    # Relative to the repository root unless absolute.
    output_dir: Path

    def output_path(self, root: Path) -> Path:
        return self.output_dir if self.output_dir.is_absolute() else root / self.output_dir


class SoilColumn(Section):
    """The soil profile drawn as a column at a tapped point of the 3D view: its 2 m drawn
    ``height_per_m`` metres high per metre of soil, ``side_m`` wide, with the geological
    unit under it drawn ``rock_m`` of soil-metres deep."""

    height_per_m: PositiveFloat
    side_m: PositiveFloat
    rock_m: PositiveFloat


class Relief(Section):
    """The 3D view of the detailed map (decision 0047): elevation tiles the server encodes
    (Terrarium) from the terrain read for the area's window."""

    exaggeration: PositiveFloat = Field(le=10)
    pitch_deg: float = Field(gt=0, le=85)
    tile_size: PositiveInt
    min_zoom: int = Field(ge=0, le=22)
    max_zoom: int = Field(ge=0, le=22)
    column: SoilColumn

    @model_validator(mode="after")
    def _zooms(self) -> Self:
        if self.min_zoom > self.max_zoom:
            raise ValueError("parcel.relief: min_zoom is above max_zoom")
        return self


class ParcelPastWater(Section):
    """The places named for water around an area (decision 0048): read ``radius_m`` around
    it, drawn as the context layer ``layer_id``, a tap within ``tap_radius_px`` reads one."""

    radius_m: PositiveFloat
    layer_id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    tap_radius_px: PositiveInt


class ParcelSettings(Section):
    resolution_m: PositiveFloat
    point_radius_m: PositiveFloat
    buffer_m: PositiveFloat
    max_cells: PositiveInt
    terrain: ParcelTerrain
    faults: FaultsDataset
    bedding: BeddingDataset
    vegetation: ParcelVegetation
    water_points_radius_m: PositiveFloat
    past_water: ParcelPastWater
    candidates: CandidateSettings
    layers: list[str] = Field(min_length=1)
    image_max_px: PositiveInt
    relief: Relief
    jobs: JobSettings

    @model_validator(mode="after")
    def _reach(self) -> Self:
        if self.faults.radius_m > self.buffer_m:
            raise ValueError("faults.radius_m must not exceed buffer_m: the window holds it")
        if len(set(self.layers)) != len(self.layers):
            raise ValueError("parcel layers must be unique")
        return self
