# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Water-table trends per piezometer and depth scenarios per spot (decision 0049).

- A trend is fitted on monthly means (a month with many readings weighs as much as one
  with a single reading) over the ``window_years`` before the last measurement: a straight
  line plus one annual harmonic, by least squares. Its slope is metres per year (positive
  rises); its seasonal cycle is the harmonic's amplitude, half the peak-to-trough range.
- The interval comes from a moving-block bootstrap of the residuals in time order (blocks
  of ``block_months`` keep the series' autocorrelation), seeded per piezometer so a
  re-import gives the same figures. The percentile interval is widened to hold the point
  figure where the bootstrap's skew would leave it outside.
- Not enough years between the window's first and last month, too few months, or a last
  measurement too old: no trend, and the reason. Nothing is filled in.
- A spot's scenario takes the public piezometers its depth uses, keeps those with a trend,
  and weights their slopes and intervals as the depth weights their levels; it moves the
  water table and its range by that slope and interval at each horizon. It is what the trend
  would give if it held, not a prediction.
"""

import math
import zlib
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from subphora.config.depth import TrendSettings, WaterTableSettings
from subphora.domain.depth import DepthEstimate
from subphora.domain.trend import (
    DepthScenario,
    LevelTrend,
    ScenarioHorizon,
    ScenarioUnknown,
    TrendUnknown,
)
from subphora.model.depth import PiezometerPoint, nearest_piezometers, piezometer_weight

_DAYS_PER_YEAR = 365.25
_MONTHS = 12


def _monthly(
    levels: Sequence[tuple[date, float]],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Each month's mean level and the month's centre in decimal years, in time order."""
    months: dict[tuple[int, int], list[float]] = defaultdict(list)
    for day, value in levels:
        months[(day.year, day.month)].append(value)
    keys = sorted(months)
    times = np.array([y + (m - 0.5) / _MONTHS for y, m in keys], dtype=np.float64)
    means = np.array([float(np.mean(months[k])) for k in keys], dtype=np.float64)
    return times, means


def _design(times: NDArray[np.float64]) -> NDArray[np.float64]:
    angle = 2 * math.pi * times
    return np.column_stack(
        (np.ones_like(times), times - times.mean(), np.sin(angle), np.cos(angle))
    )


def _block_indices(
    size: int, block: int, samples: int, rng: np.random.Generator
) -> NDArray[np.int64]:
    """``samples`` resamplings of ``size`` positions, as consecutive blocks of ``block``."""
    block = min(block, size)
    blocks = math.ceil(size / block)
    starts = rng.integers(0, size - block + 1, size=(samples, blocks))
    indices = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(samples, -1)
    return np.asarray(indices[:, :size], dtype=np.int64)


def level_trend(
    key: str,
    levels: Sequence[tuple[date, float]],
    settings: TrendSettings,
    today: date,
    left_out_flagged: int = 0,
) -> LevelTrend:
    """The trend of one piezometer's levels (m a.s.l.); ``key`` seeds its bootstrap."""

    def unknown(
        reason: TrendUnknown,
        first: date | None = None,
        last: date | None = None,
        months: int | None = None,
    ) -> LevelTrend:
        years = None if first is None or last is None else (last - first).days / _DAYS_PER_YEAR
        return LevelTrend(
            state="unknown",
            reason=reason,
            window_years=settings.window_years,
            left_out_flagged=left_out_flagged,
            first=first,
            last=last,
            years=years,
            months=months,
            confidence=settings.confidence,
            samples=settings.samples,
        )

    if not levels:
        return unknown(TrendUnknown.NOT_ENOUGH_YEARS, months=0)
    last = max(d for d, _ in levels)
    if (today - last).days > settings.max_age_years * _DAYS_PER_YEAR:
        return unknown(TrendUnknown.TOO_OLD, last=last)
    start = last - timedelta(days=settings.window_years * _DAYS_PER_YEAR)
    window = [(d, v) for d, v in levels if d > start]
    first = min(d for d, _ in window)
    times, means = _monthly(window)
    if times[-1] - times[0] < settings.min_years:
        return unknown(TrendUnknown.NOT_ENOUGH_YEARS, first, last, len(times))
    if len(times) < settings.min_months:
        return unknown(TrendUnknown.TOO_FEW_MONTHS, first, last, len(times))
    design = _design(times)
    solve = np.linalg.pinv(design)
    beta = solve @ means
    fitted = design @ beta
    residuals = means - fitted
    rng = np.random.default_rng([settings.seed, zlib.crc32(key.encode())])
    indices = _block_indices(len(times), settings.block_months, settings.samples, rng)
    resampled = fitted[None, :] + residuals[indices]
    betas = solve @ resampled.T
    slope, seasonal = float(beta[1]), float(math.hypot(beta[2], beta[3]))
    tail = (1 - settings.confidence) / 2
    slopes = np.quantile(betas[1], [tail, 1 - tail])
    cycles = np.quantile(np.hypot(betas[2], betas[3]), [tail, 1 - tail])
    # The cycle peaks where sin and cos combine to their maximum.
    peak = (math.atan2(beta[2], beta[3]) / (2 * math.pi)) % 1.0
    return LevelTrend(
        state="computed",
        window_years=settings.window_years,
        left_out_flagged=left_out_flagged,
        first=first,
        last=last,
        years=(last - first).days / _DAYS_PER_YEAR,
        months=len(times),
        slope_m_per_year=slope,
        slope_low=min(slope, float(slopes[0])),
        slope_high=max(slope, float(slopes[1])),
        seasonal_m=seasonal,
        seasonal_low=min(seasonal, float(cycles[0])),
        seasonal_high=max(seasonal, float(cycles[1])),
        high_month=int(peak * _MONTHS) % _MONTHS + 1,
        confidence=settings.confidence,
        samples=settings.samples,
    )


def depth_scenario(
    x: float,
    y: float,
    depth: DepthEstimate,
    piezometers: Sequence[PiezometerPoint],
    table: WaterTableSettings,
    settings: TrendSettings,
) -> DepthScenario:
    """The depth at (x, y) in each horizon if its piezometers' trends continue, or why
    there is no scenario."""
    if depth.state != "estimated" or depth.water_table is None or depth.ground_m is None:
        return DepthScenario(state="unknown", reason=ScenarioUnknown.DEPTH_UNKNOWN)
    near = nearest_piezometers(x, y, depth.water_table.body, piezometers, table)
    public = [(d, p) for d, p in near if p.well_id is None]
    trends = [
        (piezometer_weight(d, table), p.trend)
        for d, p in public
        if p.trend is not None and p.trend.state == "computed"
    ]
    if not trends:
        return DepthScenario(
            state="unknown",
            reason=ScenarioUnknown.NOT_ENOUGH_YEARS,
            window_years=settings.window_years,
            min_years=settings.min_years,
            piezometers=len(public),
        )
    total = sum(w for w, _ in trends)

    def weighted(figure: str) -> float:
        return sum(w * float(getattr(t, figure)) for w, t in trends) / total

    slope, low, high = weighted("slope_m_per_year"), weighted("slope_low"), weighted("slope_high")
    years = [float(t.years or 0.0) for _, t in trends]
    # The trend moves the water table itself, which may stand above the ground (confined
    # water): the depth is cut at 0 only once moved, as in the 3D block.
    ground, level = depth.ground_m, depth.water_table
    horizons = tuple(
        ScenarioHorizon(
            years=h,
            depth_m=max(0.0, ground - (level.elevation_m + slope * h)),
            # A rising trend (positive) brings the water nearer the surface.
            low_m=max(0.0, ground - (level.high_m + high * h)),
            high_m=max(0.0, ground - (level.low_m + low * h)),
        )
        for h in settings.horizons_years
    )
    return DepthScenario(
        state="scenario",
        window_years=settings.window_years,
        min_years=settings.min_years,
        piezometers=len(public),
        with_trend=len(trends),
        slope_m_per_year=slope,
        slope_low=low,
        slope_high=high,
        shortest_years=min(years),
        longest_years=max(years),
        first=min(t.first for _, t in trends if t.first is not None),
        last=max(t.last for _, t in trends if t.last is not None),
        confidence=settings.confidence,
        horizons=horizons,
    )
