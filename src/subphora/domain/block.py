# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The interpretive block of ground under a finished detailed map (decision 0051).

It is the cross-section of MASTER_PLAN §4.4 repeated on parallel west-to-east lines across
the area, so it is an interpretation throughout and says so (``label``). Each column of the
block is a column of one of those sections: the ground, the unit interpreted in each row
below it with that row's confidence, or "unknown" below the deepest evidence. Between two
lines nothing is interpolated: a column stands for its own cell. The water table at each
column is session 07's, with its range, and the trend of its piezometers where they have
one (decision 0049), so the page can draw the table "if the trend continues" as a
scenario, never as a forecast. The soil at the area's centre (decision 0047) comes with it.
"""

import math
from enum import StrEnum
from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from subphora.domain import DomainModel
from subphora.domain.composition import Composition, LogStretch
from subphora.domain.depth import DepthUnknown, LevelsSource
from subphora.domain.potential import InputSource
from subphora.domain.section import EvidenceKind, SectionGap
from subphora.domain.soil import SoilProfile
from subphora.domain.trend import ScenarioUnknown


class BlockFailure(StrEnum):
    """Why an area gets no block (besides the detailed map's own failures)."""

    # The area's outline is wider or taller than the block allows.
    TOO_LARGE = "too_large"
    # The outline's box leaves the terrain coverage of its national grid.
    OUTSIDE_COVERAGE = "outside_coverage"
    UPSTREAM_ERROR = "upstream_error"
    UPSTREAM_TIMEOUT = "upstream_timeout"


class BlockError(Exception):
    def __init__(self, failure: BlockFailure, detail: str) -> None:
        super().__init__(detail)
        self.failure = failure
        self.detail = detail


class BlockUnit(DomainModel):
    """A mapped unit met at the surface of some line; ``label`` None: the map has none."""

    index: int = Field(ge=0)
    label: str | None


class BlockWater(DomainModel):
    """The water table under a column now, and its trend where its piezometers have one."""

    state: Literal["estimated", "unknown"]
    reason: DepthUnknown | None = None
    elevation_m: float | None = None
    low_m: float | None = None
    high_m: float | None = None
    body_label: str | None = None
    # Metres per year (positive rises) with its bootstrap range; None with ``trend_reason``.
    slope_m_per_year: float | None = None
    slope_low: float | None = None
    slope_high: float | None = None
    trend_reason: ScenarioUnknown | None = None
    # Metres it would fall below that elevation in a drought, with its range (decision
    # 0071); None where the piezometers around cannot tell.
    drought_drop_m: float | None = Field(default=None, ge=0)
    drought_drop_low_m: float | None = Field(default=None, ge=0)
    drought_drop_high_m: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        figures = (self.elevation_m, self.low_m, self.high_m)
        if (self.state == "estimated") != all(f is not None for f in figures):
            raise ValueError("an estimated water table has its elevation and range")
        if (self.state == "unknown") != (self.reason is not None):
            raise ValueError("an unknown water table says why")
        slopes = (self.slope_m_per_year, self.slope_low, self.slope_high)
        if any(s is not None for s in slopes) and any(s is None for s in slopes):
            raise ValueError("a trend has its slope and range")
        if self.state == "estimated" and (slopes[0] is None) != (self.trend_reason is not None):
            raise ValueError("an estimated water table has a trend or says why not")
        if self.state == "unknown" and (slopes[0] is not None or self.trend_reason is not None):
            raise ValueError("an unknown water table has no trend")
        drops = (self.drought_drop_low_m, self.drought_drop_m, self.drought_drop_high_m)
        given = [d for d in drops if d is not None]
        if len(given) not in {0, len(drops)} or sorted(given) != given:
            raise ValueError("a drought's fall has its range")
        if given and self.state == "unknown":
            raise ValueError("an unknown water table has no drought")
        return self


class BlockColumn(DomainModel):
    """One column: row ``row`` (south to north) and ``column`` (west to east) of the block,
    centred at (x, y) in the block's CRS. ``units[k]`` and ``confidence[k]`` are the row
    from k x row_m to (k + 1) x row_m below the ground; both None: unknown there."""

    row: int = Field(ge=0)
    column: int = Field(ge=0)
    x: float
    y: float
    # Whether the centre lies inside the area's outline (the box reaches past it).
    inside: bool
    ground_m: float | None
    evidence: EvidenceKind | None
    evidence_m: float | None = Field(ge=0)
    reach_m: float = Field(ge=0)
    units: tuple[int | None, ...] = Field(min_length=1)
    confidence: tuple[float | None, ...] = Field(min_length=1)
    water: BlockWater

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if len(self.units) != len(self.confidence):
            raise ValueError("one confidence per row")
        if any(
            (u is None) != (c is None) for u, c in zip(self.units, self.confidence, strict=True)
        ):
            raise ValueError("a row is interpreted with its confidence, or unknown")
        if any(c is not None and not 0 <= c <= 1 for c in self.confidence):
            raise ValueError("a confidence lies between 0 and 1")
        if self.ground_m is None and any(u is not None for u in self.units):
            raise ValueError("a column without ground elevation is unknown")
        if (self.evidence is None) != (self.evidence_m is None):
            raise ValueError("the nearest evidence has its distance")
        return self


class BlockBorehole(DomainModel):
    """A public borehole within the block: how deep it went, and what it crossed
    where the inventory holds its log."""

    x: float
    y: float
    kind: str = Field(min_length=1)
    depth_m: float = Field(gt=0)
    ground_m: float | None
    log: tuple[LogStretch, ...] = ()


class ConstructionKind(StrEnum):
    BUILDING = "building"
    TANK = "tank"
    # A pond, a drinking trough or a swimming pool.
    POND = "pond"


class BlockConstruction(DomainModel):
    """What stands on the block's ground, as the national map draws it: its outline in the
    block's CRS (the outer ring, then its holes). The map gives no height."""

    kind: ConstructionKind
    rings: tuple[tuple[tuple[float, float], ...], ...] = Field(min_length=1)


class WellKind(StrEnum):
    # The owner's registry.
    OWN = "own"
    PIEZOMETER = "piezometer"
    # A well with a water right (decision 0073).
    REGISTERED = "registered"
    # An old well of the inventory with a dated level, and no depth.
    OLD_WELL = "old_well"


class BlockWell(DomainModel):
    """A well within the block that is not among its public boreholes."""

    kind: WellKind
    x: float
    y: float
    # How deep it goes, and how deep its water was, where its source says.
    depth_m: float | None = Field(default=None, gt=0)
    level_m: float | None = None


class SubsurfaceBlock(DomainModel):
    """``GET /api/parcel/{id}/block``: the interpretive block under a detailed map."""

    label: Literal["interpretation"] = "interpretation"
    area_id: str = Field(pattern=r"^[0-9a-f]{16}$")
    crs: str = Field(min_length=1)
    built_at: AwareDatetime
    # The block's box in its CRS (west, south, east, north).
    bounds: tuple[float, float, float, float]
    # The plan size of a column (both ways) and the height of a row, both in metres.
    spacing_m: float = Field(gt=0)
    row_m: float = Field(gt=0)
    depth_m: float = Field(gt=0)
    columns_x: int = Field(ge=1)
    rows_y: int = Field(ge=1)
    units: tuple[BlockUnit, ...]
    # Row-major: south row first, west column first.
    columns: tuple[BlockColumn, ...] = Field(min_length=1)
    boreholes: tuple[BlockBorehole, ...]
    wells: tuple[BlockWell, ...] = ()
    constructions: tuple[BlockConstruction, ...] = ()
    # The area's outline in the block's CRS: each ring's (x, y) vertices.
    outline: tuple[tuple[tuple[float, float], ...], ...]
    # Confidence labels: "high" from high, "medium" from medium (model.yaml).
    thresholds: tuple[float, float]
    # The trend's horizons and window (piezometry.yaml), and the level of the interval of
    # its slope (decision 0049).
    horizons_years: tuple[int, ...]
    window_years: float = Field(gt=0)
    min_years: float = Field(gt=0)
    trend_interval: float = Field(ge=0, le=1)
    # The soil at the area's centre (decision 0047); None when it was not read.
    soil: SoilProfile | None
    # Per dataset: terrain, lithology, bedding, faults, boreholes, groundwater_bodies,
    # borehole_logs, iryda, constructions.
    sources: dict[str, InputSource]
    levels: tuple[LevelsSource, ...]
    gaps: tuple[SectionGap, ...]
    # The most probable composition, a column for each of ``columns``.
    composition: Composition

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if len(self.columns) != self.columns_x * self.rows_y:
            raise ValueError("one column per row and column of the block")
        order = [(c.row, c.column) for c in self.columns]
        if order != [(r, k) for r in range(self.rows_y) for k in range(self.columns_x)]:
            raise ValueError("columns are row-major, south-west first")
        rows = math.ceil(self.depth_m / self.row_m - 1e-9)
        known = {u.index for u in self.units}
        if [u.index for u in self.units] != list(range(len(self.units))):
            raise ValueError("units are numbered from 0")
        for column in self.columns:
            if len(column.units) != rows:
                raise ValueError("every column has depth_m / row_m rows")
            if any(u is not None and u not in known for u in column.units):
                raise ValueError("a row's unit is one of the block's units")
        if (SectionGap.NO_BOREHOLE_LOGS in self.gaps) != (self.composition.logs_used == 0):
            raise ValueError("a composition without borehole logs says so")
        self.composition.fits([c.ground_m is not None for c in self.columns], rows)
        low, high = self.thresholds
        if not 0 <= low <= high <= 1:
            raise ValueError("the thresholds are medium <= high within 0..1")
        return self


__all__ = [
    "BlockBorehole",
    "BlockColumn",
    "BlockConstruction",
    "BlockError",
    "BlockFailure",
    "BlockUnit",
    "BlockWater",
    "BlockWell",
    "ConstructionKind",
    "SubsurfaceBlock",
    "WellKind",
]
