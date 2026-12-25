# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schemas of ``config/defaults/piezometry.yaml`` (the piezometric levels and the water
table) and ``config/defaults/drilling.yaml`` (the drilling cost), MASTER_PLAN §4.3."""

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section


class PiezometryTables(Section):
    piezometers: str = Field(min_length=1)
    levels: str = Field(min_length=1)


class PiezometryColumns(Section):
    id: str = Field(min_length=1)
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    x: str = Field(min_length=1)
    y: str = Field(min_length=1)
    zone: str = Field(min_length=1)
    ground: str = Field(min_length=1)
    body: str = Field(min_length=1)
    body_label: str = Field(min_length=1)
    level_id: str = Field(min_length=1)
    date: str = Field(min_length=1)
    level: str = Field(min_length=1)


class LevelSummary(Section):
    recent_years: PositiveFloat
    min_measurements: PositiveInt
    max_age_years: PositiveFloat
    low_quantile: float = Field(gt=0, lt=0.5)
    high_quantile: float = Field(gt=0.5, lt=1)


class ReliefSettings(Section):
    radius_m: PositiveFloat
    usual: float = Field(ge=0, le=1)
    usual_weight: PositiveFloat
    onset_m: PositiveFloat
    least_pair_m: PositiveFloat


class RangeSettings(Section):
    disagreement: float = Field(ge=0)
    base_m: float = Field(ge=0)
    growth_m_per_km: float = Field(ge=0)
    depth_share: float = Field(ge=0, lt=1)


class WaterTableSettings(Section):
    max_distance_m: PositiveFloat
    max_piezometers: PositiveInt
    power: PositiveFloat
    relief: ReliefSettings
    range: RangeSettings


class OldWellsRange(Section):
    base_m: float = Field(ge=0)
    disagreement: float = Field(ge=0)
    depth_share: float = Field(ge=0, lt=1)
    growth_m_per_km: float = Field(ge=0)


class OldWellsCheck(Section):
    piezometers: PositiveInt
    seed: int
    same_well_m: PositiveFloat


class OldWellsSettings(Section):
    service: str = Field(min_length=1)
    # The inventory's id fields are those of the borehole logs (composition.yaml).
    path: str = Field(min_length=1)
    exclude_kinds: tuple[str, ...]
    ask: PositiveInt
    budget_s: PositiveFloat
    recent_years: PositiveFloat
    max_distance_m: PositiveFloat
    min_wells: PositiveInt
    max_wells: PositiveInt
    least_distance_m: PositiveFloat
    relief: float = Field(ge=0, le=1)
    range: OldWellsRange
    check: OldWellsCheck

    @model_validator(mode="after")
    def _enough(self) -> Self:
        if not self.min_wells <= self.max_wells <= self.ask:
            raise ValueError("old_wells: min_wells <= max_wells <= ask")
        return self


class ChjColumns(Section):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    x: str = Field(min_length=1)
    y: str = Field(min_length=1)
    body: str = Field(min_length=1)
    body_label: str = Field(min_length=1)
    date: str = Field(min_length=1)
    level: str = Field(min_length=1)


class ChjBasin(Section):
    """CH Júcar's download: a zip with the control points and their field measurements
    (water-table elevations, m a.s.l.)."""

    format: Literal["chj_f71"]
    service: str = Field(min_length=1)
    input: Path
    crs: str = Field(min_length=1)
    stations_member: str = Field(min_length=1)
    # A glob over the zip's file names: the measurements come in several workbooks.
    levels_members: str = Field(min_length=1)
    # Prepended to the workbook's body codes ("080-114") to give the EU code.
    body_prefix: str = Field(min_length=1)
    columns: ChjColumns
    # Level columns of readings taken while a well pumps (or affected by pumping): a row
    # with one of them and no static level is left out, with the national reading of
    # that piezometer and day.
    pumping_columns: list[str]
    # Another source's reading of that month is the same one within this many metres.
    flag_within_m: float = Field(ge=0)


class GuadianaColumns(Section):
    code: str = Field(min_length=1)
    station_code: str = Field(min_length=1)
    x: str = Field(min_length=1)
    y: str = Field(min_length=1)
    ground: str = Field(min_length=1)
    body_label: str = Field(min_length=1)


class GuadianaBasin(Section):
    """CH Guadiana's monthly spreadsheet: one row per piezometer and one column per month,
    holding the depth to water below the ground (m); the stations sheet gives the ground
    elevation that turns a depth into a level."""

    format: Literal["guadiana_monthly_depths"]
    service: str = Field(min_length=1)
    input: Path
    crs: str = Field(min_length=1)
    levels_sheet: str = Field(min_length=1)
    # 1-based row of the levels sheet whose month cells are dates.
    header_row: PositiveInt
    stations_sheet: str = Field(min_length=1)
    columns: GuadianaColumns
    # Legend labels of the levels sheet whose fill colour marks a month's reading as one
    # to leave out (a dynamic level, a doubtful or a wrong one), with the national reading
    # of that piezometer and month. A label missing from the sheet is a read error.
    left_out_legend: list[str] = Field(min_length=1)
    # Another source's reading of that month is the same one within this many metres;
    # None: any (one reading a month).
    flag_within_m: float | None = Field(ge=0)


class TrendSettings(Section):
    """A piezometer's trend and seasonality, and the depth scenarios at a spot built from
    them (decision 0049)."""

    # "The last N years": the window before a piezometer's last measurement.
    window_years: PositiveFloat
    # Fewer years between the window's first and last month, or fewer months with a
    # reading, give "not enough years" / "too few months".
    min_years: PositiveFloat
    min_months: PositiveInt
    # A last measurement older than this gives "too old".
    max_age_years: PositiveFloat
    # The moving-block bootstrap of the monthly residuals.
    block_months: PositiveInt
    samples: PositiveInt
    confidence: float = Field(gt=0, lt=1)
    seed: int = Field(ge=0)
    # The scenario's horizons; never past 20 years (decision 0049).
    horizons_years: list[Annotated[int, Field(ge=1, le=20)]] = Field(min_length=1)

    @model_validator(mode="after")
    def _window(self) -> Self:
        if self.min_years > self.window_years:
            raise ValueError("trend.min_years fits inside trend.window_years")
        if sorted(set(self.horizons_years)) != self.horizons_years:
            raise ValueError("trend.horizons_years are distinct and ascending")
        return self


BasinSettings = Annotated[ChjBasin | GuadianaBasin, Field(discriminator="format")]


class OddMonths(Section):
    months: PositiveInt
    deviations: PositiveFloat
    least_m: PositiveFloat


class UsualDrought(Section):
    """What a piezometer's fall and yearly swing usually are where the water is ``depth_m``
    deep; both grow with the depth to the power ``power``."""

    drop_m: PositiveFloat
    yearly_m: PositiveFloat
    depth_m: PositiveFloat
    least_depth_m: PositiveFloat
    power: float = Field(ge=0)
    # It weighs as a piezometer at this distance.
    distance_m: PositiveFloat


class DroughtRange(Section):
    low: float = Field(gt=0, le=1)
    high: float = Field(ge=1)


class CourseSettings(Section):
    falling_from: float = Field(gt=0, le=1)
    not_falling_below: float = Field(ge=0, lt=1)

    @model_validator(mode="after")
    def _apart(self) -> Self:
        if self.not_falling_below >= self.falling_from:
            raise ValueError("drought.course: not_falling_below < falling_from")
        return self


class DroughtCheck(Section):
    """How often each figure held on the piezometers left out, as ``subphora piezometry
    check-drought`` measures it."""

    piezometers: PositiveInt
    range_holds: float = Field(ge=0, le=1)
    safe_holds: float = Field(ge=0, le=1)
    falling_right: float = Field(ge=0, le=1)
    not_falling_right: float = Field(ge=0, le=1)


class DroughtSettings(Section):
    """How far the water falls in a drought, at a piezometer and at a spot (decision 0071)."""

    from_year: PositiveInt
    min_years: PositiveFloat
    min_months: PositiveInt
    # The month (1-12) the hydrological year starts, the months a year needs to count in the
    # yearly swing, and the years that swing needs.
    year_starts: int = Field(ge=1, le=12)
    year_months: PositiveInt
    min_full_years: PositiveInt
    odd: OddMonths
    max_distance_m: PositiveFloat
    min_piezometers: PositiveInt
    max_piezometers: PositiveInt
    least_distance_m: PositiveFloat
    same_place_m: PositiveFloat
    least_m: PositiveFloat
    usual: UsualDrought
    range: DroughtRange
    safe_drops: float = Field(ge=0)
    # The most years of the lowest months that are named with an outlook.
    worst_years: PositiveInt
    course: CourseSettings
    check: DroughtCheck

    @model_validator(mode="after")
    def _enough(self) -> Self:
        if self.min_piezometers > self.max_piezometers:
            raise ValueError("drought: min_piezometers <= max_piezometers")
        return self


class PiezometrySettings(Section):
    service: str = Field(min_length=1)
    # Relative to the repository root unless absolute.
    input: Path
    output: Path
    mdb_export: str = Field(min_length=1)
    tables: PiezometryTables
    columns: PiezometryColumns
    zones: dict[str, str] = Field(min_length=1)
    # Characters some files use in a body code where the groundwater-bodies layer has
    # `body_separator` ("ES080MSBT080.115" for "ES080MSBT080-115").
    body_separator: str = Field(min_length=1, max_length=1)
    body_separator_aliases: list[str]
    basins: list[BasinSettings]
    summary: LevelSummary
    trend: TrendSettings
    drought: DroughtSettings
    water_table: WaterTableSettings
    old_wells: OldWellsSettings
    karst_labels: list[str]

    def input_path(self, root: Path) -> Path:
        return self.input if self.input.is_absolute() else root / self.input

    def output_path(self, root: Path) -> Path:
        return self.output if self.output.is_absolute() else root / self.output

    def body_code(self, code: str) -> str:
        """A body code written as the groundwater-bodies layer writes it."""
        text = code.strip()
        for alias in self.body_separator_aliases:
            text = text.replace(alias, self.body_separator)
        return text

    def is_karst(self, label: str) -> bool:
        upper = label.strip().upper()
        return any(upper.startswith(k.upper()) for k in self.karst_labels)


class CostRange(Section):
    low: Decimal = Field(ge=0)
    high: Decimal = Field(ge=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.low > self.high:
            raise ValueError("low must not exceed high")
        return self


class DrillingSettings(Section):
    currency: Literal["EUR"]
    per_metre: CostRange
    fixed: CostRange
    below_water_table_m: float = Field(ge=0)
    source: str = Field(min_length=1)
    priced_on: date
