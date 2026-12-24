# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Water-table trends per piezometer and depth scenarios per spot (decision 0049): made-up
series with a known slope and cycle, every reason there is no trend, and the scenario's
rules (only public piezometers with a trend, weighted as the depth weights them, never
past 20 years)."""

from datetime import date

import pytest
from pydantic import ValidationError

from subphora.config import load_settings
from subphora.config.depth import TrendSettings
from subphora.domain.depth import DepthEstimate
from subphora.domain.trend import (
    NOT_COMPUTED,
    DepthScenario,
    LevelTrend,
    ScenarioHorizon,
    ScenarioUnknown,
    TrendUnknown,
)
from subphora.model.depth import PiezometerPoint, depth_at
from subphora.model.trend import depth_scenario, level_trend
from tests.parcel_support import falling_series, no_trend
from tests.unit.test_depth import SOURCE

SETTINGS = load_settings()
TREND = SETTINGS.piezometry.trend
TABLE = SETTINGS.piezometry.water_table
TODAY = date(2026, 11, 26)


def test_a_known_slope_and_cycle_are_recovered_with_an_interval() -> None:
    trend = level_trend("a", falling_series(600.0, 15, -0.4), TREND, TODAY)
    assert trend.state == "computed"
    assert trend.slope_m_per_year == pytest.approx(-0.4, abs=0.01)
    assert trend.slope_low is not None
    assert trend.slope_high is not None
    assert trend.slope_low <= trend.slope_m_per_year <= trend.slope_high < 0
    assert trend.seasonal_m == pytest.approx(1.0, abs=0.05)
    # The made-up cycle peaks in January.
    assert trend.high_month == 1
    assert trend.months == 15 * 12
    assert trend.years == pytest.approx(14.9, abs=0.1)
    assert (trend.confidence, trend.samples) == (TREND.confidence, TREND.samples)
    # Seeded by the piezometer: a re-import gives the same interval.
    assert level_trend("a", falling_series(600.0, 15, -0.4), TREND, TODAY) == trend


def test_only_the_last_window_years_count_and_a_month_counts_once() -> None:
    old = [(day.replace(year=day.year - 15), 900.0) for day, _ in falling_series(0, 5, 0)]
    dense = [(date(2020, 6, d), 1e3) for d in range(1, 29)]
    levels = falling_series(600.0, 15, -0.4)
    trend = level_trend("a", [*old, *levels], TREND, TODAY)
    assert trend.first == levels[0][0]
    assert trend.slope_m_per_year == pytest.approx(-0.4, abs=0.01)
    # 28 readings in one month weigh as one mean, not 28 points.
    with_dense = level_trend("a", [*levels, *dense], TREND, TODAY)
    assert with_dense.months == trend.months


@pytest.mark.parametrize(
    ("levels", "reason"),
    [
        ([], TrendUnknown.NOT_ENOUGH_YEARS),
        (falling_series(600.0, 5, -0.4), TrendUnknown.NOT_ENOUGH_YEARS),
        # Twelve years, but only every sixth month: 24 months.
        (falling_series(600.0, 12, -0.4)[::6], TrendUnknown.TOO_FEW_MONTHS),
        (
            [(day.replace(year=day.year - 10), v) for day, v in falling_series(600, 15, 0)],
            TrendUnknown.TOO_OLD,
        ),
    ],
)
def test_without_enough_years_months_or_recent_levels_there_is_no_trend(
    levels: list[tuple[date, float]], reason: TrendUnknown
) -> None:
    trend = level_trend("a", levels, TREND, TODAY, left_out_flagged=3)
    assert (trend.state, trend.reason) == ("unknown", reason)
    assert trend.slope_m_per_year is None
    assert trend.left_out_flagged == 3


def test_a_trend_says_why_or_has_every_figure() -> None:
    computed = level_trend("a", falling_series(600.0, 15, -0.4), TREND, TODAY)
    with pytest.raises(ValidationError, match="every figure"):
        LevelTrend.model_validate(computed.model_dump() | {"seasonal_m": None})
    with pytest.raises(ValidationError, match="inside its interval"):
        LevelTrend.model_validate(computed.model_dump() | {"slope_m_per_year": 1.0})
    with pytest.raises(ValidationError, match="names its window"):
        LevelTrend.model_validate(computed.model_dump() | {"months": None})
    with pytest.raises(ValidationError, match="says why"):
        LevelTrend.model_validate(computed.model_dump() | {"state": "unknown"})
    with pytest.raises(ValidationError, match="ends after"):
        LevelTrend.model_validate(
            computed.model_dump() | {"first": date(2025, 1, 1), "last": date(2024, 1, 1)}
        )


def test_the_settings_never_reach_past_20_years() -> None:
    data = TREND.model_dump()
    for wrong in (
        {"horizons_years": [10, 25]},
        {"horizons_years": [20, 10]},
        {"horizons_years": []},
        {"min_years": 20},
        {"confidence": 1.0},
    ):
        with pytest.raises(ValidationError):
            TrendSettings.model_validate(data | wrong)
    with pytest.raises(ValidationError):
        ScenarioHorizon(years=21, depth_m=1, low_m=0, high_m=2)


# ── The scenario at a spot ─────────────────────────────────────────────────────


def _point(
    x: float, level: float, trend: LevelTrend | None, well: str | None = None
) -> PiezometerPoint:
    return PiezometerPoint(
        x=x,
        y=0.0,
        body="B",
        level_m=level,
        low_m=level - 1,
        high_m=level + 1,
        sources=() if well else (SOURCE.service_id,),
        well_id=well,
        trend=trend,
    )


FALLING = level_trend("f", falling_series(560.0, 15, -0.5), TREND, TODAY)
RISING = level_trend("r", falling_series(560.0, 15, 0.3), TREND, TODAY)


def _depth(points: list[PiezometerPoint], ground: float = 600.0) -> DepthEstimate:
    return depth_at(
        0.0, 0.0, ground, ("B", "Body"), points, TABLE, False, {SOURCE.service_id: SOURCE}
    )


def test_a_scenario_moves_the_depth_by_the_trend_at_each_horizon() -> None:
    points = [_point(1000.0, 560.0, FALLING), _point(-1000.0, 560.0, no_trend(SETTINGS))]
    depth = _depth(points)
    scenario = depth_scenario(0.0, 0.0, depth, points, TABLE, TREND)
    assert scenario.state == "scenario"
    assert (scenario.piezometers, scenario.with_trend) == (2, 1)
    assert scenario.slope_m_per_year == FALLING.slope_m_per_year
    assert scenario.window_years == TREND.window_years
    assert scenario.shortest_years == scenario.longest_years == FALLING.years
    assert depth.depth_m is not None
    assert depth.low_m is not None
    assert depth.high_m is not None
    assert FALLING.slope_low is not None
    assert FALLING.slope_high is not None
    ten, twenty = scenario.horizons
    assert (ten.years, twenty.years) == (10, 20)
    assert ten.depth_m == pytest.approx(depth.depth_m + 0.5 * 10, abs=0.2)
    assert twenty.depth_m == pytest.approx(depth.depth_m + 0.5 * 20, abs=0.4)
    # The range takes the depth's and the trend's interval.
    assert twenty.low_m == pytest.approx(depth.low_m - FALLING.slope_high * 20)
    assert twenty.high_m == pytest.approx(depth.high_m - FALLING.slope_low * 20)


def test_trends_are_weighted_as_the_depth_weights_their_levels() -> None:
    near, far = _point(500.0, 560.0, FALLING), _point(-1500.0, 560.0, RISING)
    scenario = depth_scenario(0.0, 0.0, _depth([near, far]), [near, far], TABLE, TREND)
    assert FALLING.slope_m_per_year is not None
    assert RISING.slope_m_per_year is not None
    w_near, w_far = 1 / 500**TABLE.power, 1 / 1500**TABLE.power
    expected = (w_near * FALLING.slope_m_per_year + w_far * RISING.slope_m_per_year) / (
        w_near + w_far
    )
    assert scenario.slope_m_per_year == pytest.approx(expected)
    assert scenario.with_trend == 2


def test_a_rising_water_table_never_reads_above_the_ground() -> None:
    point = _point(100.0, 599.0, RISING)
    scenario = depth_scenario(0.0, 0.0, _depth([point]), [point], TABLE, TREND)
    assert scenario.horizons[-1].depth_m == 0.0
    assert scenario.horizons[-1].low_m == 0.0


def test_a_falling_water_table_starts_from_its_level_not_from_the_ground() -> None:
    # 5 m above the ground today and falling 0.5 m a year: still at the surface in 10 years,
    # 5 m down in 20, not 5 and 10.
    point = _point(0.0, 605.0, FALLING)
    scenario = depth_scenario(0.0, 0.0, _depth([point]), [point], TABLE, TREND)
    ten, twenty = scenario.horizons
    assert ten.depth_m == pytest.approx(0, abs=0.2)
    assert twenty.depth_m == pytest.approx(5, abs=0.4)


def test_without_a_trend_or_a_depth_there_is_no_scenario_and_it_says_why() -> None:
    points = [_point(1000.0, 560.0, no_trend(SETTINGS)), _point(500.0, 570.0, None, "w1")]
    scenario = depth_scenario(0.0, 0.0, _depth(points), points, TABLE, TREND)
    # The owner's well is no public piezometer: one piezometer, no trend.
    assert (scenario.state, scenario.reason) == ("unknown", ScenarioUnknown.NOT_ENOUGH_YEARS)
    assert (scenario.piezometers, scenario.with_trend) == (1, 0)
    assert scenario.min_years == TREND.min_years
    assert not scenario.horizons
    unknown = DepthEstimate(state="unknown", reason="no_piezometer_nearby")
    none = depth_scenario(0.0, 0.0, unknown, points, TABLE, TREND)
    assert none.reason == ScenarioUnknown.DEPTH_UNKNOWN
    assert NOT_COMPUTED.reason == ScenarioUnknown.NOT_COMPUTED


def test_a_scenario_has_every_figure_or_none() -> None:
    point = _point(100.0, 560.0, FALLING)
    scenario = depth_scenario(0.0, 0.0, _depth([point]), [point], TABLE, TREND)
    data = scenario.model_dump()
    for wrong, match in (
        ({"horizons": ()}, "every figure"),
        ({"with_trend": 0}, "at least one trend"),
        ({"with_trend": 2}, "only the piezometers used"),
        ({"slope_m_per_year": 5.0}, "inside its interval"),
        ({"horizons": tuple(reversed(scenario.horizons))}, "ascending"),
        ({"state": "unknown", "reason": "not_enough_years"}, "says why and has no figures"),
    ):
        with pytest.raises(ValidationError, match=match):
            DepthScenario.model_validate(data | wrong)
    with pytest.raises(ValidationError, match="inside its range"):
        ScenarioHorizon(years=10, depth_m=5, low_m=6, high_m=7)
