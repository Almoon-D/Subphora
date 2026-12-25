# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Whether the water lasts through a drought, at a piezometer and at a spot (decision 0070).

- A piezometer's record is read on its months' median levels since ``from_year``, without
  the months that stand far off those around them (a wrong reading, or one taken while a well
  nearby pumped): how far the lowest one fell below its usual level (the recent median its
  depth uses), and how far an ordinary year goes up and down.
- At a spot, the logarithm of those falls is averaged over the nearest piezometers of its
  groundwater body, by the inverse of their distance, together with what is usual in Spain for
  water at that depth (deeper water falls more). The range is a factor each way.
- The depth a well needs to stay in the water is the deep end of the depth's range plus
  ``safe_drops`` times the fall.
- The level around has been falling when enough of those piezometers, weighted alike, have a
  trend whose whole interval falls (decision 0049); not falling when few do; else not clear.
- The water is of the recent rains, a reserve of years, or follows no rain, where most of those
  piezometers say the same (``model.rain_memory``, decision 0071); else that is not clear.
- ``held_out`` estimates each piezometer from the others and tells how often each figure held.
"""

import math
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
from numpy.typing import NDArray

from subphora.config.depth import DroughtSettings, WaterTableSettings
from subphora.config.rain_memory import RainMemorySettings
from subphora.domain.depth import DepthEstimate, WaterTable
from subphora.domain.drought import (
    DroughtOutlook,
    DroughtRecord,
    DroughtUnknown,
    LevelCourse,
    RainMemory,
)
from subphora.model.depth import PiezometerPoint, nearest_piezometers, relief_near, water_table

_MONTHS = 12
_DAYS_PER_YEAR = 365.25
# Turns a median deviation into a standard one, for normal residuals.
_MAD_TO_SD = 1.4826


def _day(month: int) -> date:
    return date(month // _MONTHS, month % _MONTHS + 1, 1)


def monthly_levels(
    levels: Sequence[tuple[date, float]], settings: DroughtSettings
) -> tuple[NDArray[np.int64], NDArray[np.float64]]:
    """The months since ``from_year`` (counted from year 0) and their median level, without
    those far off the months around them."""
    months: dict[int, list[float]] = defaultdict(list)
    for day, value in levels:
        if day.year >= settings.from_year:
            months[day.year * _MONTHS + day.month - 1].append(value)
    keys = np.array(sorted(months), dtype=np.int64)
    values = np.array([float(np.median(months[int(k)])) for k in keys], dtype=np.float64)
    if not len(keys):
        return keys, values
    half = settings.odd.months // 2
    around = np.array(
        [np.median(values[max(0, i - half) : i + half + 1]) for i in range(len(values))]
    )
    off = np.abs(values - around)
    allowed = settings.odd.deviations * _MAD_TO_SD * (float(np.median(off)) + settings.odd.least_m)
    kept = off < allowed
    return keys[kept], values[kept]


def drought_record(
    levels: Sequence[tuple[date, float]], usual_m: float, settings: DroughtSettings
) -> DroughtRecord | None:
    """The record of a piezometer whose usual level is ``usual_m`` (m a.s.l.), or None when
    its months are too few or span too few years."""
    months, values = monthly_levels(levels, settings)
    if len(months) < settings.min_months:
        return None
    if (months[-1] - months[0]) / _MONTHS < settings.min_years:
        return None
    # The hydrological year starts in October: a summer is not split in two.
    years = (months + _MONTHS - (settings.year_starts - 1)) // _MONTHS
    swings = [
        float(np.ptp(values[years == year]))
        for year in np.unique(years)
        if int((years == year).sum()) >= settings.year_months
    ]
    if len(swings) < settings.min_full_years:
        return None
    lowest = int(np.argmin(values))
    return DroughtRecord(
        drop_m=max(0.0, usual_m - float(values[lowest])),
        lowest=_day(int(months[lowest])),
        yearly_m=float(np.median(swings)),
        first=_day(int(months[0])),
        last=_day(int(months[-1])),
    )


@dataclass(frozen=True, slots=True)
class _Around:
    """What the piezometers around a spot give for it."""

    drop_m: float
    yearly_m: float
    # The weighted share whose level falls; None when too few have a trend.
    falling: float | None
    # The weighted share of each kind of rain; empty when too few were measured.
    rain: dict[RainMemory, float]
    wells: tuple[tuple[float, PiezometerPoint], ...]


def _falls(point: PiezometerPoint) -> bool | None:
    trend = point.trend
    if trend is None or trend.state != "computed" or trend.slope_high is None:
        return None
    return trend.slope_high < 0


def _around(
    x: float,
    y: float,
    body: str,
    depth_m: float | None,
    piezometers: Sequence[PiezometerPoint],
    settings: DroughtSettings,
) -> _Around | None:
    near = sorted(
        (
            (math.hypot(p.x - x, p.y - y), p)
            for p in piezometers
            if p.body == body and p.drought is not None
        ),
        key=lambda pair: pair[0],
    )
    near = [pair for pair in near if pair[0] <= settings.max_distance_m]
    near = near[: settings.max_piezometers]
    if len(near) < settings.min_piezometers:
        return None
    weights = np.array([1 / max(d, settings.least_distance_m) for d, _ in near])
    prior = 1 / settings.usual.distance_m
    deep = settings.usual.depth_m if depth_m is None else max(depth_m, settings.usual.least_depth_m)
    scale = (deep / settings.usual.depth_m) ** settings.usual.power

    def average(values: list[float], usual_m: float) -> float:
        logs = np.log(np.maximum(values, settings.least_m))
        total = float((weights * logs).sum()) + prior * math.log(usual_m * scale)
        return math.exp(total / (float(weights.sum()) + prior))

    records = [p.drought for _, p in near if p.drought is not None]
    falls = [
        (w, f) for w, (_, p) in zip(weights, near, strict=True) if (f := _falls(p)) is not None
    ]
    return _Around(
        drop_m=average([r.drop_m for r in records], settings.usual.drop_m),
        yearly_m=average([r.yearly_m for r in records], settings.usual.yearly_m),
        falling=float(sum(w for w, f in falls if f) / sum(w for w, _ in falls))
        if len(falls) >= settings.min_piezometers
        else None,
        rain=_rain_shares(list(zip(weights, (p.rain for _, p in near), strict=True)), settings),
        wells=tuple(near),
    )


def _rain_shares(
    kinds: Sequence[tuple[float, RainMemory | None]], settings: DroughtSettings
) -> dict[RainMemory, float]:
    known = [(weight, kind) for weight, kind in kinds if kind is not None]
    if len(known) < settings.min_piezometers:
        return {}
    total = sum(weight for weight, _ in known)
    return {k: float(sum(w for w, kind in known if kind is k) / total) for k in RainMemory}


def _rain(shares: Mapping[RainMemory, float], min_share: float) -> RainMemory | None:
    """The rain most of the piezometers around follow, or None when they do not agree."""
    return next((kind for kind, share in shares.items() if share >= min_share), None)


def _course(share: float | None, settings: DroughtSettings) -> LevelCourse:
    if share is None:
        return LevelCourse.UNCLEAR
    if share >= settings.course.falling_from:
        return LevelCourse.FALLING
    if share < settings.course.not_falling_below:
        return LevelCourse.NOT_FALLING
    return LevelCourse.UNCLEAR


def _safe_depth(high_m: float, drop_m: float, settings: DroughtSettings) -> float:
    return high_m + settings.safe_drops * drop_m


def drought_outlook(
    x: float,
    y: float,
    body: str | None,
    depth: DepthEstimate,
    piezometers: Sequence[PiezometerPoint],
    settings: DroughtSettings,
    memory: RainMemorySettings,
) -> DroughtOutlook:
    """The outlook at (x, y) over the groundwater body ``body``, whose depth is ``depth``."""
    if body is None:
        return DroughtOutlook(state="unknown", reason=DroughtUnknown.NO_BODY)
    found = _around(x, y, body, depth.depth_m, piezometers, settings)
    if found is None:
        old = any(not p.drought_read for p in piezometers)
        reason = DroughtUnknown.NOT_COMPUTED if old else DroughtUnknown.NO_RECORD_NEARBY
        return DroughtOutlook(state="unknown", reason=reason)
    course = _course(found.falling, settings)
    rain = _rain(found.rain, memory.min_share)
    check = settings.check
    measured = depth.state == "estimated" and depth.old_wells is None and depth.high_m is not None
    lowest = Counter(p.drought.lowest.year for _, p in found.wells if p.drought is not None)
    return DroughtOutlook(
        state="estimated",
        drop_m=found.drop_m,
        drop_low_m=found.drop_m * settings.range.low,
        drop_high_m=found.drop_m * settings.range.high,
        range_holds=check.range_holds,
        yearly_m=found.yearly_m,
        safe_depth_m=_safe_depth(depth.high_m, found.drop_m, settings)
        if measured and depth.high_m is not None
        else None,
        safe_holds=check.safe_holds if measured else None,
        course=course,
        course_right={
            LevelCourse.FALLING: check.falling_right,
            LevelCourse.NOT_FALLING: check.not_falling_right,
            LevelCourse.UNCLEAR: None,
        }[course],
        rain=rain,
        rain_right=None if rain is None else memory.right[rain],
        from_year=settings.from_year,
        piezometers=len(found.wells),
        nearest_m=found.wells[0][0],
        worst_years=tuple(year for year, _ in sorted(lowest.items(), key=lambda i: (-i[1], i[0])))[
            : settings.worst_years
        ],
    )


@dataclass(frozen=True, slots=True)
class DroughtHeldOut:
    """A piezometer's record against what the others of its body give for its place."""

    drop_m: float
    estimated_m: float
    nearest_m: float
    # Its lowest level and the safe depth there, below the ground; None where no piezometer is
    # near enough for the depth, or its ground elevation is unknown.
    lowest_depth_m: float | None
    safe_depth_m: float | None
    # Whether its own level falls; None without a trend.
    falls: bool | None
    course: LevelCourse
    # The rain its own level follows, and the one the others give; None: not known.
    follows: RainMemory | None
    rain: RainMemory | None


def _table_without(
    point: PiezometerPoint, others: Sequence[PiezometerPoint], settings: WaterTableSettings
) -> WaterTable | None:
    if point.ground_m is None:
        return None
    near = [
        replace(p, relief=relief_near(p.x, p.y, others, settings.relief))
        for _, p in nearest_piezometers(point.x, point.y, point.body, others, settings)
    ]
    return water_table(point.x, point.y, point.ground_m, point.body, point.body, near, settings)


def held_out(
    body: Sequence[PiezometerPoint],
    table: WaterTableSettings,
    settings: DroughtSettings,
    memory: RainMemorySettings,
) -> list[DroughtHeldOut]:
    """Each piezometer of one body with a record estimated from the others, the depth to its
    water included. Those within ``same_place_m`` are left out with it: at a new spot there
    is none."""
    checks = []
    for point in body:
        if point.drought is None:
            continue
        others = [
            p for p in body if math.hypot(p.x - point.x, p.y - point.y) >= settings.same_place_m
        ]
        level = _table_without(point, others, table)
        ground = point.ground_m
        depth = high = None
        if level is not None and ground is not None:
            depth, high = max(0.0, ground - level.elevation_m), max(0.0, ground - level.low_m)
        found = _around(point.x, point.y, point.body, depth, others, settings)
        if found is None:
            continue
        checks.append(
            DroughtHeldOut(
                drop_m=point.drought.drop_m,
                estimated_m=found.drop_m,
                nearest_m=found.wells[0][0],
                lowest_depth_m=None
                if high is None or ground is None
                else ground - point.level_m + point.drought.drop_m,
                safe_depth_m=None if high is None else _safe_depth(high, found.drop_m, settings),
                falls=_falls(point),
                course=_course(found.falling, settings),
                follows=point.rain,
                rain=_rain(found.rain, memory.min_share),
            )
        )
    return checks


@dataclass(frozen=True, slots=True)
class DroughtShares:
    """How often each figure held on the piezometers left out: ``drought.check``."""

    piezometers: int
    error_m: float
    range_holds: float
    with_depth: int
    safe_holds: float
    falling: int
    falling_right: float
    not_falling: int
    not_falling_right: float
    unclear: int
    # Per kind of rain the others give: how many, and how many of them are right.
    rain: dict[RainMemory, tuple[int, int]]


def held_out_shares(
    checks: Sequence[DroughtHeldOut], settings: DroughtSettings
) -> DroughtShares | None:
    """The shares over ``checks``, or None where one of them has nothing to be measured on."""
    deep = [
        c.lowest_depth_m <= c.safe_depth_m
        for c in checks
        if c.lowest_depth_m is not None and c.safe_depth_m is not None
    ]
    falling = [c.falls for c in checks if c.course is LevelCourse.FALLING and c.falls is not None]
    steady = [
        not c.falls for c in checks if c.course is LevelCourse.NOT_FALLING and c.falls is not None
    ]
    if not deep or not falling or not steady:
        return None
    # A fall under ``least_m`` counts as one of that much, as in the estimate.
    inside = [
        settings.range.low * c.estimated_m
        <= max(c.drop_m, settings.least_m)
        <= settings.range.high * c.estimated_m
        for c in checks
    ]
    return DroughtShares(
        piezometers=len(checks),
        error_m=float(np.median([abs(c.drop_m - c.estimated_m) for c in checks])),
        range_holds=sum(inside) / len(inside),
        with_depth=len(deep),
        safe_holds=sum(deep) / len(deep),
        falling=len(falling),
        falling_right=sum(falling) / len(falling),
        not_falling=len(steady),
        not_falling_right=sum(steady) / len(steady),
        unclear=sum(c.course is LevelCourse.UNCLEAR for c in checks),
        rain={
            kind: (
                sum(c.rain is kind and c.follows is not None for c in checks),
                sum(c.rain is kind and c.follows is kind for c in checks),
            )
            for kind in RainMemory
        },
    )
