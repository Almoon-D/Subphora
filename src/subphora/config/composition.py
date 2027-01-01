# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/composition.yaml``: the most probable composition of the
ground (decision 0061).

Whether the logs' service is catalogued and every material has a group is checked against
the other sections by ``Settings``.
"""

from re import Pattern
from typing import Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section

_UNIT = Field(ge=0, le=1)
# The group of a surface whose text names no material.
UNNAMED = "unnamed"


class LogsDataset(Section):
    service: str
    # `{sheet}`, `{octant}` and `{point}` are the well's in the water-point inventory.
    path: str = Field(pattern=r"^/.*\{sheet\}.*\{octant\}.*\{point\}")
    sheet_field: str = Field(min_length=1)
    octant_field: str = Field(min_length=1)
    point_field: str = Field(min_length=1)
    min_depth_m: PositiveFloat
    max_distance_m: PositiveFloat
    max_wells: PositiveInt
    # The most time spent reading logs for one page: what was read by then is used.
    budget_s: PositiveFloat
    # Statuses by which the service says it holds no log for a well.
    empty_statuses: list[int]


class OutcomeSettings(Section):
    """How an old borehole's sheet is read as having found water or not (decision 0070). The
    words are regular expressions searched in the drillers' remark, in capitals."""

    # A pumping test, or a flow written in the remark, below this found too little.
    min_flow_l_s: PositiveFloat
    # The drillers call it a failure, unless a phrase of ``not_failed`` is there.
    failed: list[Pattern[str]] = Field(min_length=1)
    not_failed: list[Pattern[str]]
    # A flow in l/s: the first group that matched is the figure.
    flow: list[Pattern[str]]
    # The water rose to the surface by itself.
    flowing: list[Pattern[str]]


class IrydaDataset(Section):
    """The boreholes of the former land-reform institute: an index of points, and one sheet
    per borehole. They are read as far away, from the same depth and within the same time as
    ``logs``."""

    service: str
    path: str = Field(pattern=r"^/.*\{number\}")
    index_service: str
    index_path: str = Field(pattern=r"^/")
    # The sheet's address, which ends in the borehole's number.
    link_field: str = Field(min_length=1)
    place_field: str = Field(min_length=1)
    kind_field: str = Field(min_length=1)
    depth_field: str = Field(min_length=1)
    ground_field: str = Field(min_length=1)
    # When it was finished and started, in milliseconds since 1970: the first given counts.
    date_fields: list[str] = Field(min_length=1)
    # The kind shown for one the index gives none for.
    kind_unnamed: str = Field(min_length=1)
    max_wells: PositiveInt
    # Boreholes at one exact point from which the point is a stand-in, and none is read.
    placeholder_from: int = Field(ge=2)
    # A logged borehole of the inventory as deep, give or take twin_depth_m, and nearer than
    # twin_m is the same one: only the inventory's counts.
    twin_m: PositiveFloat
    twin_depth_m: PositiveFloat
    # The detailed map reads the nearest ``asked`` and lists ``listed`` of them: those with a
    # pumping test or a remark before the others.
    asked: PositiveInt
    listed: PositiveInt
    outcome: OutcomeSettings


class RockGroup(Section):
    id: str = Field(pattern=r"^[a-z]+(_[a-z]+)*$")
    materials: list[str] = Field(min_length=1)


class WaterFrom(Section):
    """The mean ``water_class`` of a group's materials from which such ground usually
    gives water, and from which it varies; below, it rarely does."""

    usual: float = _UNIT
    variable: float = _UNIT


class Kernel(Section):
    prior_weight: PositiveFloat
    distance_m: PositiveFloat
    surface_share: float = _UNIT
    # A square of ``regions`` weighs exp(-distance / region_distance_m), and Spain's table
    # as much as ``table_rows`` rows of a log at the place.
    region_distance_m: PositiveFloat
    table_rows: PositiveFloat


class Region(Section):
    """What the sample's logs crossed in one square: where they lie on average (in the CRS
    of the first national grid) and, per group they crossed, the rows in each depth band."""

    east_m: float
    north_m: float
    crossed: dict[str, list[float]] = Field(min_length=1)


class Reliability(Section):
    """Of the held-out rows whose first group had a share of at least ``from_share`` (and
    less than the next band's), the share where the borehole had crossed that group."""

    from_share: float = _UNIT
    right: float = _UNIT
    rows: PositiveInt


class HeldOutCheck(Section):
    wells: PositiveInt
    rows: PositiveInt
    # Shares of rows right: the estimate with its logs, the surface unit carried down, and
    # the commonest group everywhere.
    right: float = _UNIT
    # The same without any log near: the map alone.
    map_right: float = _UNIT
    surface_right: float = _UNIT
    commonest_right: float = _UNIT


class CalibrationSettings(Section):
    """How ``subphora composition check`` measures the table and the reliability."""

    wells: PositiveInt
    cluster_wells: PositiveInt
    cluster_radius_m: PositiveFloat
    seed: int
    # Whole squares of this side are held out together, in this many turns.
    block_m: PositiveFloat
    folds: PositiveInt = Field(ge=2)
    # The weight (in rows) of the commonest groups in a band of the table with few rows.
    smoothing_rows: PositiveFloat
    # A neighbour nearer than this is taken as the same borehole and not used as evidence.
    same_well_m: PositiveFloat
    # The same between two sources, whose places for one borehole differ more.
    same_well_other_source_m: PositiveFloat
    reliability_from: list[float] = Field(min_length=1)
    min_band_rows: PositiveInt


class CompositionSettings(Section):
    logs: LogsDataset
    iryda: IrydaDataset
    groups: list[RockGroup] = Field(min_length=2)
    water_from: WaterFrom
    min_row_cover: float = Field(gt=0, le=1)
    kernel: Kernel
    # An estimate right less often than this is shown as unclear.
    min_right: float = _UNIT
    # One right at least this often is drawn whole in the block.
    sure_right: float = _UNIT
    # The depth bands' lower ends (metres below the ground), the first 0.
    bands_m: list[float] = Field(min_length=1)
    # surface group (or "unnamed") -> per band -> the share of each group, in groups' order.
    table: dict[str, list[list[float]]]
    regions: list[Region]
    # Where at least one log reaches the row, and where only the map speaks.
    reliability: list[Reliability] = Field(min_length=1)
    map_reliability: list[Reliability] = Field(min_length=1)
    check: HeldOutCheck
    calibration: CalibrationSettings

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        ids = [g.id for g in self.groups]
        if len(set(ids)) != len(ids) or UNNAMED in ids:
            raise ValueError(f"group ids are unique and none is {UNNAMED!r}")
        if self.water_from.variable > self.water_from.usual:
            raise ValueError("water_from.variable must not exceed water_from.usual")
        if self.min_right > self.sure_right:
            raise ValueError("min_right must not exceed sure_right")
        if self.bands_m[0] != 0 or sorted(set(self.bands_m)) != self.bands_m:
            raise ValueError("bands_m rise from 0")
        if sorted(self.table) != sorted([*ids, UNNAMED]):
            raise ValueError(f"table has a row for each group and {UNNAMED!r}")
        for surface, bands in self.table.items():
            if len(bands) != len(self.bands_m) or any(len(b) != len(ids) for b in bands):
                raise ValueError(f"table.{surface}: a share per band and group")
            if any(min(b) < 0 or abs(sum(b) - 1) > _TOLERANCE for b in bands):
                raise ValueError(f"table.{surface}: the shares of a band add up to 1")
        for region in self.regions:
            if set(region.crossed) - set(ids):
                raise ValueError("regions: every group crossed is one of groups")
            if any(len(r) != len(self.bands_m) or min(r) < 0 for r in region.crossed.values()):
                raise ValueError("regions: rows, none negative, per group and depth band")
        for bands_of in (self.reliability, self.map_reliability):
            starts = [r.from_share for r in bands_of]
            if starts[0] != 0 or sorted(set(starts)) != starts:
                raise ValueError("reliability bands rise from 0")
        return self


# Shares are written with three decimals.
_TOLERANCE = 0.01
