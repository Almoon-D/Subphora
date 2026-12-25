# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Whether the water lasts through a drought (decisions 0071 and 0072): a piezometer's record,
a spot's outlook from the piezometers around it and every reason there is none, how often its
figures held on piezometers left out, and which rain a level follows, on made-up series."""

import math
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from pydantic import ValidationError

from subphora.__main__ import main
from subphora.config import Settings, load_settings
from subphora.config.depth import DroughtSettings
from subphora.config.rain_memory import RainMemorySettings
from subphora.domain.depth import DepthEstimate, OldWellsUsed
from subphora.domain.drought import (
    DroughtOutlook,
    DroughtRecord,
    DroughtUnknown,
    LevelCourse,
    RainMemory,
)
from subphora.domain.trend import LevelTrend
from subphora.model.depth import PiezometerPoint, depth_at
from subphora.model.drought import (
    drought_outlook,
    drought_record,
    held_out,
    held_out_shares,
    monthly_levels,
)
from subphora.model.rain_memory import rain_memory, reservoir
from subphora.model.trend import level_trend
from subphora.services.piezometry import Series
from subphora.services.rain_memory import as_config, measure, read_recharge
from tests.parcel_support import falling_series, no_trend, write_levels
from tests.unit.test_depth import SOURCE
from tests.unit.test_old_wells import IGME

SETTINGS = load_settings()
DROUGHT = SETTINGS.piezometry.drought
TABLE = SETTINGS.piezometry.water_table
MEMORY = SETTINGS.rain_memory
TODAY = date(2026, 11, 26)


def _monthly(years: int, first: int = 2005) -> list[tuple[date, float]]:
    """Levels round 600 m, 1 m up in winter and down in summer."""
    return [
        (date(first + i // 12, i % 12 + 1, 15), 600 + math.cos(2 * math.pi * (i % 12) / 12))
        for i in range(years * 12)
    ]


# ── A piezometer's record ─────────────────────────────────────────────────────


def test_a_record_holds_the_fall_of_the_worst_month_and_the_yearly_swing() -> None:
    dry = {(2012, m): 594.0 for m in range(6, 12)}
    levels = [(day, dry.get((day.year, day.month), value)) for day, value in _monthly(15)]
    record = drought_record(levels, 600, DROUGHT)
    assert record is not None
    assert record.drop_m == pytest.approx(6)
    assert record.lowest == date(2012, 6, 1)
    assert record.yearly_m == pytest.approx(2, abs=0.1)
    assert (record.first, record.last) == (date(2005, 1, 1), date(2019, 12, 1))


def test_a_month_far_from_those_around_it_is_no_level() -> None:
    levels = [(day, 540.0 if day == date(2010, 4, 15) else value) for day, value in _monthly(15)]
    record = drought_record(levels, 600, DROUGHT)
    assert record is not None
    assert record.drop_m == pytest.approx(1, abs=0.1)
    assert record.lowest != date(2010, 4, 1)


def test_levels_before_the_first_year_do_not_count() -> None:
    months, values = monthly_levels([(date(1999, 1, 1), 1.0), *_monthly(3)], DROUGHT)
    assert len(months) == len(values) == 36
    assert monthly_levels([], DROUGHT)[0].size == 0


@pytest.mark.parametrize(
    "levels",
    [
        [],
        _monthly(4),
        # Enough months, over too few years.
        _monthly(9),
        # Long enough, with no year of four months.
        [level for level in _monthly(20) if level[0].month in {1, 5, 9}],
    ],
)
def test_too_short_or_too_sparse_a_series_has_no_record(levels: list[tuple[date, float]]) -> None:
    assert drought_record(levels, 600, DROUGHT) is None


def test_a_water_that_only_rose_has_fallen_nothing() -> None:
    record = drought_record(_monthly(15), 590, DROUGHT)
    assert record is not None
    assert record.drop_m == 0


def test_a_records_worst_month_lies_inside_it() -> None:
    with pytest.raises(ValidationError, match="inside the record"):
        _record(1, lowest=date(1990, 1, 1))


# ── A spot's outlook ──────────────────────────────────────────────────────────


def _record(drop: float, yearly: float = 2, lowest: date = date(2012, 9, 1)) -> DroughtRecord:
    return DroughtRecord(
        drop_m=drop,
        lowest=lowest,
        yearly_m=yearly,
        first=date(2005, 1, 1),
        last=date(2024, 12, 1),
    )


FALLING = level_trend("f", falling_series(580.0, 15, -0.5), SETTINGS.piezometry.trend, TODAY)
STEADY = level_trend("s", falling_series(580.0, 15, 0.3), SETTINGS.piezometry.trend, TODAY)


def _point(
    x: float,
    drop: float | None = 4,
    trend: LevelTrend | None = FALLING,
    rain: RainMemory | None = RainMemory.YEARS,
    y: float = 0,
    level: float = 580,
    lowest: int = 2012,
) -> PiezometerPoint:
    return PiezometerPoint(
        x=x,
        y=y,
        body="B",
        level_m=level,
        low_m=level - 1,
        high_m=level + 1,
        ground_m=600,
        sources=(SOURCE.service_id,),
        trend=trend,
        drought=None if drop is None else _record(drop, lowest=date(lowest, 9, 1)),
        rain=rain,
    )


def _depth(points: list[PiezometerPoint]) -> DepthEstimate:
    return depth_at(0, 0, 600.0, ("B", "Body"), points, TABLE, False, {SOURCE.service_id: SOURCE})


def _outlook(points: list[PiezometerPoint], body: str | None = "B") -> DroughtOutlook:
    return drought_outlook(0, 0, body, _depth(points), points, DROUGHT, MEMORY)


def test_an_outlook_says_how_deep_a_well_must_go_and_what_the_water_is() -> None:
    points = [_point(500), _point(-800), _point(900, lowest=2022)]
    outlook = _outlook(points)
    assert outlook.state == "estimated"
    assert outlook.drop_m == pytest.approx(4, abs=0.2)
    assert outlook.yearly_m == pytest.approx(2, abs=0.1)
    deep_end = _depth(points).high_m
    assert deep_end is not None
    assert outlook.safe_depth_m == pytest.approx(
        deep_end + DROUGHT.safe_drops * (outlook.drop_m or 0)
    )
    assert outlook.safe_holds == DROUGHT.check.safe_holds
    assert (outlook.course, outlook.course_right) == ("falling", DROUGHT.check.falling_right)
    assert (outlook.rain, outlook.rain_right) == ("years", MEMORY.right[RainMemory.YEARS])
    assert (outlook.piezometers, outlook.nearest_m) == (3, 500)
    assert outlook.worst_years == (2012, 2022)


def test_the_nearest_piezometers_weigh_most_and_deep_water_falls_more_where_few_are_near() -> None:
    near_small = _outlook([_point(600, drop=1), _point(-6000, drop=20)])
    near_large = _outlook([_point(6000, drop=1), _point(-600, drop=20)])
    assert (near_small.drop_m or 0) < (near_large.drop_m or 0) / 3
    far = [_point(9000, level=590), _point(-9000, level=590)]
    shallow = replace_depth(_depth([_point(100)]), 5)
    deep = replace_depth(_depth([_point(100)]), 80)
    falls = [
        drought_outlook(0, 0, "B", depth, far, DROUGHT, MEMORY).drop_m for depth in (shallow, deep)
    ]
    assert (falls[0] or 0) < (falls[1] or 0)


def replace_depth(depth: DepthEstimate, metres: float) -> DepthEstimate:
    return depth.model_copy(update={"depth_m": metres})


def test_where_the_piezometers_do_not_agree_it_is_not_clear() -> None:
    outlook = _outlook(
        [_point(500), _point(-500, trend=STEADY, rain=RainMemory.RECENT), _point(700, trend=None)]
    )
    assert (outlook.course, outlook.course_right) == (LevelCourse.UNCLEAR, None)
    both = _outlook([_point(500), _point(-500, rain=RainMemory.RECENT)])
    assert (both.rain, both.rain_right) == (None, None)
    # Only one of them was measured: too few.
    assert _outlook([_point(500), _point(-500, rain=None)]).rain is None


def test_a_level_that_does_not_fall_is_said_so() -> None:
    outlook = _outlook([_point(500, trend=STEADY), _point(-500, trend=STEADY)])
    assert (outlook.course, outlook.course_right) == (
        LevelCourse.NOT_FALLING,
        DROUGHT.check.not_falling_right,
    )
    too_few = no_trend(SETTINGS)
    assert _outlook([_point(500, trend=too_few), _point(-500)]).course is LevelCourse.UNCLEAR


def test_without_two_records_near_or_a_body_it_is_unknown_and_says_why() -> None:
    assert _outlook([_point(500), _point(-500)], body=None).reason is DroughtUnknown.NO_BODY
    for points in (
        [_point(500)],
        [_point(500), _point(-500, drop=None)],
        [_point(500), _point(DROUGHT.max_distance_m + 1)],
        [_point(500), replace(_point(-500), body="C")],
        [],
    ):
        outlook = _outlook(points)
        assert (outlook.state, outlook.reason) == ("unknown", DroughtUnknown.NO_RECORD_NEARBY)
        assert outlook.drop_m is None
    old = [replace(_point(500, drop=None), drought_read=False)] * 2
    assert _outlook(old).reason is DroughtUnknown.NOT_COMPUTED


def test_a_depth_of_old_wells_or_none_gives_no_safe_depth() -> None:
    points = [_point(500), _point(-500)]
    depth = _depth(points)
    old = OldWellsUsed(
        wells=3,
        nearest_m=400,
        first_year=1974,
        last_year=1980,
        provenance=IGME,
    )
    unknown = depth_at(0, 0, 600.0, ("B", "Body"), [], TABLE, False, {})
    for other in (depth.model_copy(update={"old_wells": old}), unknown):
        outlook = drought_outlook(0, 0, "B", other, points, DROUGHT, MEMORY)
        assert outlook.state == "estimated"
        assert (outlook.safe_depth_m, outlook.safe_holds) == (None, None)


def test_an_outlook_never_comes_without_how_often_it_holds() -> None:
    data = _outlook([_point(500), _point(-500)]).model_dump()
    for wrong, match in (
        ({"safe_holds": None}, "how often it held"),
        ({"rain_right": None}, "how often that is right"),
        ({"drop_m": 99}, "inside its range"),
        ({"range_holds": None}, "every figure"),
        ({"worst_years": ()}, "every figure"),
        ({"piezometers": 0}, "at least one"),
        ({"state": "unknown"}, "says why"),
        ({"course": "unclear"}, "measured frequency"),
    ):
        with pytest.raises(ValidationError, match=match):
            DroughtOutlook.model_validate(data | wrong)


# ── Checked on piezometers left out ───────────────────────────────────────────


def _body() -> list[PiezometerPoint]:
    """Ten falling piezometers in the west and ten rising ones in the east."""
    west = [_point(i * 900, y=(i % 3) * 700, drop=3 + i % 3) for i in range(10)]
    east = [
        _point(40_000 + i * 900, y=(i % 3) * 700, trend=STEADY, rain=RainMemory.RECENT)
        for i in range(10)
    ]
    return west + east


def test_each_piezometer_is_estimated_without_its_own_series() -> None:
    body = _body()
    checks = held_out(body, TABLE, DROUGHT, MEMORY)
    assert len(checks) == len(body)
    assert all(c.nearest_m > 0 for c in checks)
    shares = held_out_shares(checks, DROUGHT)
    assert shares is not None
    assert (shares.falling, shares.falling_right) == (10, 1)
    assert (shares.not_falling, shares.not_falling_right) == (10, 1)
    assert shares.safe_holds == 1
    assert shares.range_holds == 1
    assert shares.rain[RainMemory.YEARS] == (10, 10)
    assert shares.rain[RainMemory.NOT_RAIN] == (0, 0)


def test_one_that_fell_far_more_than_the_others_counts_as_a_miss() -> None:
    body = _body()
    body[4] = replace(body[4], drought=_record(90))
    shares = held_out_shares(held_out(body, TABLE, DROUGHT, MEMORY), DROUGHT)
    assert shares is not None
    assert shares.range_holds < 1
    assert shares.safe_holds < 1


def test_what_cannot_be_checked_is_left_out() -> None:
    lonely = [_point(0), _point(50_000), _point(100_000, drop=None)]
    assert held_out(lonely, TABLE, DROUGHT, MEMORY) == []
    assert held_out_shares([], DROUGHT) is None
    no_ground = [replace(p, ground_m=None) for p in _body()]
    checks = held_out(no_ground, TABLE, DROUGHT, MEMORY)
    assert all(c.safe_depth_m is None for c in checks)
    assert held_out_shares(checks, DROUGHT) is None


def test_the_check_command_needs_levels_and_neighbours(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("subphora.config.REPO_ROOT", tmp_path)
    assert main(["piezometry", "check-drought"]) == 1
    assert "no levels imported yet" in capsys.readouterr().out
    write_levels(SETTINGS, tmp_path)
    assert main(["piezometry", "check-drought"]) == 1
    assert "too few piezometers" in capsys.readouterr().out
    monkeypatch.setattr(
        "subphora.services.piezometry.held_out_droughts",
        lambda *_: held_out(_body(), TABLE, DROUGHT, MEMORY),
    )
    assert main(["piezometry", "check-drought"]) == 0
    printed = capsys.readouterr().out
    assert "safe_holds: 1.00" in printed
    assert "years: 1.00" in printed
    path = SETTINGS.piezometry.output_path(tmp_path)
    path.write_text("{}")
    assert main(["piezometry", "check-drought"]) == 1
    assert "import` again" in capsys.readouterr().out


# ── Which rain a level follows ────────────────────────────────────────────────

FIRST = 1990 * 12


def _recharge(seed: int = 5, years: int = 34) -> NDArray[np.float64]:
    """Made-up recharge: wet winters, dry summers, and years far apart from each other."""
    random = np.random.default_rng(seed)
    wet = np.repeat(random.gamma(1.2, 1.0, years), 12)
    winter = np.tile([1, 1, 0.8, 0.5, 0.2, 0, 0, 0, 0, 0.3, 0.6, 1], years)
    return np.asarray(20 * wet * winter)


def _follow(levels: NDArray[np.float64], recharge: NDArray[np.float64]) -> RainMemory | None:
    kept = np.arange(MEMORY.warm_up_months, len(recharge))
    return rain_memory(FIRST + kept, levels[kept], recharge, FIRST, MEMORY)


@pytest.mark.parametrize(
    ("months", "kind"), [(3, RainMemory.RECENT), (60, RainMemory.YEARS), (12, RainMemory.RECENT)]
)
def test_a_level_filled_by_the_rain_says_how_long_it_remembers(
    months: int, kind: RainMemory
) -> None:
    recharge = _recharge()
    noise = np.random.default_rng(1).normal(0, 0.2, len(recharge))
    water = reservoir(recharge, months, MEMORY.warm_up_months)
    levels = 600 + 3 * (water - water.mean()) / water.std() + noise
    assert _follow(levels, recharge) is kind


def test_a_level_that_does_not_go_with_the_rain_follows_none() -> None:
    recharge = _recharge()
    noise = np.random.default_rng(2).normal(0, 1, len(recharge))
    assert _follow(600 + noise, recharge) is RainMemory.NOT_RAIN
    assert _follow(600 - 0.05 * np.arange(len(recharge)), recharge) is RainMemory.NOT_RAIN
    # It fell when it rained.
    upside_down = 600 - reservoir(recharge, 6, MEMORY.warm_up_months) / 50
    assert _follow(upside_down, recharge) is RainMemory.NOT_RAIN


def test_without_recharge_or_enough_months_it_is_not_measured() -> None:
    recharge = _recharge()
    levels = 600 + recharge
    assert _follow(levels, np.zeros_like(recharge)) is None
    assert _follow(levels, np.where(np.arange(len(recharge)) == 7, np.nan, recharge)) is None
    assert _follow(np.full_like(recharge, 600), recharge) is None
    few = np.arange(100, 100 + MEMORY.min_months - 1)
    assert rain_memory(FIRST + few, levels[few], recharge, FIRST, MEMORY) is None


def _grids(folder: Path, recharge: NDArray[np.float64], skip: int | None = None) -> None:
    """Two-by-two monthly grids of 100 km cells round Madrid; the north-eastern has none."""
    head = (
        "ncols 2\nnrows 2\nxllcorner 400000\nyllcorner 4400000\ncellsize 100000\n"
        "NODATA_value -9999\n"
    )
    for index, value in enumerate(recharge):
        month = FIRST + index
        if index != skip:
            path = folder / f"infil{month // 12}_{month % 12 + 1}.asc"
            path.write_text(f"{head}1 -9999\n{value} 2\n")


def test_the_grids_are_read_month_by_month_at_each_point(tmp_path: Path) -> None:
    (tmp_path / "1990").mkdir()
    _grids(tmp_path / "1990", np.array([5.0, 6.0, 7.0]))
    (tmp_path / "notes.txt").write_text("not a grid")
    first, recharge = read_recharge(tmp_path, [(-3.7, 40.42), (0.0, 30.0), (-2.5, 41.0)], SETTINGS)
    assert first == FIRST
    assert recharge[:, 0].tolist() == [5, 6, 7]
    # Outside the grid, and where it has no value.
    assert np.isnan(recharge[:, 1:]).all()


def test_a_folder_without_every_month_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(ValueError, match="no monthly grid"):
        read_recharge(tmp_path, [(-3.7, 40.42)], SETTINGS)
    _grids(tmp_path, np.array([5.0, 6.0, 7.0]), skip=1)
    with pytest.raises(ValueError, match="1 months are missing"):
        read_recharge(tmp_path, [(-3.7, 40.42)], SETTINGS)
    monkeypatch.setattr("subphora.services.rain_memory.read_series", lambda *_: [_series("a")])
    assert main(["piezometry", "rain-memory", str(tmp_path)]) == 1
    assert "FAILED: 1 months are missing" in capsys.readouterr().out


def _series(code: str, levels: list[tuple[date, float]] | None = None) -> Series:
    return Series(code=code, longitude=-3.7, latitude=40.42, levels=levels or [])


def test_the_command_prints_the_codes_of_each_kind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recharge = _recharge()
    _grids(tmp_path, recharge)
    water = 600 + reservoir(recharge, 60, MEMORY.warm_up_months) / 100
    levels = [(date(1990 + i // 12, i % 12 + 1, 1), float(v)) for i, v in enumerate(water)]
    read = [
        _series("slow", levels),
        _series("short"),
        # A code of two stations, or with a space, names neither.
        _series("twice", levels),
        _series("twice", levels),
        _series("two words", levels),
    ]
    monkeypatch.setattr("subphora.services.rain_memory.read_series", lambda *_: read)
    kinds = measure(tmp_path, SETTINGS, tmp_path, lambda _: None)
    assert kinds == {RainMemory.YEARS: ["slow"]}
    assert as_config(kinds).splitlines()[:5] == [
        "piezometers:",
        "  recent: >-",
        "  years: >-",
        "    slow",
        "  not_rain: >-",
    ]
    assert main(["piezometry", "rain-memory", str(tmp_path)]) == 0
    assert "slow" in capsys.readouterr().out


# ── Settings ──────────────────────────────────────────────────────────────────


def test_the_settings_refuse_what_makes_no_sense() -> None:
    with pytest.raises(ValidationError, match="min_piezometers"):
        DroughtSettings.model_validate(DROUGHT.model_dump() | {"min_piezometers": 99})
    data = MEMORY.model_dump()
    for wrong, match in (
        ({"reservoirs_months": [3, 1]}, "rise"),
        ({"piezometers": {"recent": "a b", "years": "b"}}, "listed once"),
        ({"right": {"recent": 0.7, "years": 0.7}}, "a share for each"),
        ({"right": {"recent": 0.7, "years": 0.7, "not_rain": 1.7}}, "a share for each"),
    ):
        with pytest.raises(ValidationError, match=match):
            RainMemorySettings.model_validate(data | wrong)
    codes = MEMORY.by_code()
    assert set(codes.values()) == set(RainMemory)
    assert len(codes) > 3000


def test_the_grids_service_must_be_in_the_catalogue() -> None:
    data = SETTINGS.model_dump()
    data["rain_memory"]["grids"]["service"] = "nobody"
    with pytest.raises(ValidationError, match="nobody"):
        Settings.model_validate(data)
