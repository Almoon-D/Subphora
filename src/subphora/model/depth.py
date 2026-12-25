# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The depth to water at a spot and the cost of drilling to it (MASTER_PLAN §4.3).

- The water table is interpolated only from piezometers of the spot's own groundwater
  body: inverse-distance weighting of the nearest ones within the maximum distance. A
  piezometer of another body is never used, however near.
- The water table follows the land from afar: each piezometer's level is carried to the
  spot with the difference in ground height between them, times its ``relief`` (how much
  the levels around it rise per metre the ground rises, ``relief_near``), times a factor
  that starts at 0 beside the piezometer, where the table is flat, and nears 1 a few
  kilometres away (decision 0063). A piezometer without its ground height is carried flat.
- Its half-range is the piezometers' weighted seasonal half-range, plus a part of how much
  their carried levels disagree (their weighted standard deviation), plus an allowance that
  grows with the distance to the nearest one and with the depth to the water; past the
  maximum distance the depth is "unknown".
- Piezometers at the spot itself are taken alone, all of them with the same weight, and
  their disagreement counts whole: two that disagree there (two screens, a wrong code)
  widen the range, whatever their order.
- The owner's wells read at rest are points like the piezometers, of their own body, that
  carry the well's id instead of a public source: the estimate lists them apart.
- Where no piezometer is near enough, the inventory's old wells give the depth
  (``model.old_wells``, decision 0064).
- Depth = ground elevation (the terrain model) - water table, never below 0; the range
  follows from the water table's. Carbonate rock (possible karst) is flagged.
- The same rules give a depth grid over a whole area (``depth_grid``), for the export
  pack; a cell where the depth is unknown has no value there.
- Cost = metres drilled (depth range + the drilling below the water table) x cost per
  metre + fixed costs, in ``Decimal`` euros rounded to the euro.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import cKDTree

from subphora.config.depth import (
    DrillingSettings,
    OldWellsSettings,
    ReliefSettings,
    WaterTableSettings,
)
from subphora.domain.depth import (
    DepthEstimate,
    DepthUnknown,
    DrillingCost,
    LevelsSource,
    OldWellsUsed,
    OwnLevel,
    WaterTable,
)
from subphora.domain.drought import DroughtRecord, RainMemory
from subphora.domain.old_wells import OldWellLevels
from subphora.domain.trend import LevelTrend
from subphora.model.old_wells import old_well_depths

# Nearer than this, a piezometer stands at the spot: its level is taken alone.
_AT_SPOT_M = 1.0
_EURO = Decimal(1)
_DECIMETRE = Decimal("0.1")


@dataclass(frozen=True, slots=True)
class PiezometerPoint:
    """A piezometer in the grid's CRS, with its level and seasonal range (m a.s.l.)."""

    x: float
    y: float
    body: str
    level_m: float
    low_m: float
    high_m: float
    # The height of the ground at it; None where its source does not say.
    ground_m: float | None = None
    # Metres the levels around it rise per metre the ground rises (``relief_near``).
    relief: float = 0.0
    # The services of the levels it summarises.
    sources: tuple[str, ...] = ()
    # The owner's well it is, for a private level (no public source).
    well_id: str | None = None
    # Its water-table trend, for a public piezometer (decision 0049).
    trend: LevelTrend | None = None
    # How its water fell in the droughts, where its series is long enough (decision 0070).
    drought: DroughtRecord | None = None
    # Which rain its level follows, where that was measured (decision 0071).
    rain: RainMemory | None = None
    # False when its levels were imported before droughts were read.
    drought_read: bool = True


def nearest_piezometers(
    x: float,
    y: float,
    body: str,
    piezometers: Sequence[PiezometerPoint],
    settings: WaterTableSettings,
) -> list[tuple[float, PiezometerPoint]]:
    """``body``'s piezometers used at (x, y): the nearest within the maximum distance, or
    those at the spot alone."""
    near = sorted(
        ((math.hypot(p.x - x, p.y - y), p) for p in piezometers if p.body == body),
        key=lambda pair: pair[0],
    )
    near = [pair for pair in near if pair[0] <= settings.max_distance_m][: settings.max_piezometers]
    return [pair for pair in near if pair[0] < _AT_SPOT_M] or near


def piezometer_weight(distance_m: float, settings: WaterTableSettings) -> float:
    """A piezometer's inverse-distance weight at a spot (1 when it stands there)."""
    return 1.0 if distance_m < _AT_SPOT_M else 1 / distance_m**settings.power


def _onset(distance_m: NDArray[np.float64], settings: ReliefSettings) -> NDArray[np.float64]:
    """How much of the relief counts at a distance from a piezometer: 0 beside it."""
    return np.asarray(1 - np.exp(-distance_m / settings.onset_m), dtype=np.float64)


def relief_near(
    x: float,
    y: float,
    around: Sequence[PiezometerPoint],
    settings: ReliefSettings,
) -> float:
    """Metres the water table rises per metre the ground rises around (x, y): the line
    through the differences between each two of ``around`` (one body's piezometers) within
    ``radius_m``, the nearer pairs weighing more, held to ``usual`` where their relief says
    little; between 0 (a flat table) and 1 (parallel to the ground)."""
    near = np.array(
        [
            (p.x, p.y, p.ground_m, p.level_m)
            for p in around
            if p.ground_m is not None and math.hypot(p.x - x, p.y - y) <= settings.radius_m
        ],
        dtype=np.float64,
    ).reshape(-1, 4)
    first, second = np.triu_indices(len(near), 1)
    gaps = near[first] - near[second]
    weights = 1 / np.maximum(np.hypot(gaps[:, 0], gaps[:, 1]), settings.least_pair_m)
    rise, higher = gaps[:, 2], gaps[:, 3]
    held = settings.usual_weight
    slope = (float((weights * rise * higher).sum()) + held * settings.usual) / (
        float((weights * rise**2).sum()) + held
    )
    return min(1.0, max(0.0, slope))


def water_table(
    x: float,
    y: float,
    ground_m: float,
    body: str,
    body_label: str,
    piezometers: Sequence[PiezometerPoint],
    settings: WaterTableSettings,
) -> WaterTable | None:
    """The water table at (x, y) from ``body``'s piezometers; None when none is within the
    maximum distance."""
    near = nearest_piezometers(x, y, body, piezometers, settings)
    if not near:
        return None
    nearest = near[0][0]
    distances = np.array([d for d, _ in near])
    weights = np.array([piezometer_weight(d, settings) for d, _ in near])
    weights = weights / weights.sum()
    rises = np.array([0.0 if p.ground_m is None else ground_m - p.ground_m for _, p in near])
    reliefs = np.array([p.relief for _, p in near])
    levels = np.array([p.level_m for _, p in near])
    levels = levels + _onset(distances, settings.relief) * reliefs * rises
    level = float((weights * levels).sum())
    seasonal = float((weights * np.array([(p.high_m - p.low_m) / 2 for _, p in near])).sum())
    spread = math.sqrt(float((weights * (levels - level) ** 2).sum()))
    allowance = settings.range
    if nearest < _AT_SPOT_M:
        half = seasonal + spread
    else:
        half = (
            seasonal
            + allowance.disagreement * spread
            + allowance.base_m
            + allowance.growth_m_per_km * nearest / 1000
            + allowance.depth_share * max(0.0, ground_m - level)
        )
    return WaterTable(
        elevation_m=level,
        low_m=level - half,
        high_m=level + half,
        body=body,
        body_label=body_label,
        piezometers=len(near),
        nearest_m=nearest,
    )


def depth_at(
    x: float,
    y: float,
    ground_m: float,
    body: tuple[str, str] | None,
    piezometers: Sequence[PiezometerPoint],
    settings: WaterTableSettings,
    karst: bool,
    sources: Mapping[str, LevelsSource] | None,
    own: Mapping[str, OwnLevel] | None = None,
    old: OldWellLevels | None = None,
    old_settings: OldWellsSettings | None = None,
) -> DepthEstimate:
    """The depth to water at a spot; ``body`` is its groundwater body (code, label) or
    None outside every body; ``sources`` (by service) is None when no levels were
    imported; ``own`` holds the owner's private levels (by well id) among the points.
    Where none of those is near enough, the depth comes from the ``old`` wells."""

    def unknown(reason: DepthUnknown) -> DepthEstimate:
        return DepthEstimate(state="unknown", reason=reason, karst=karst)

    own = own or {}
    imported = sources is not None or bool(own)
    if body is None or math.isnan(ground_m):
        if not imported:
            return unknown(DepthUnknown.NOT_IMPORTED)
        return unknown(
            DepthUnknown.OUTSIDE_BODIES if body is None else DepthUnknown.NO_GROUND_ELEVATION
        )
    table = (
        water_table(x, y, ground_m, body[0], body[1], piezometers, settings) if imported else None
    )
    if table is None:
        if old is not None and old_settings is not None:
            found = _from_old_wells(x, y, ground_m, body, old, old_settings, karst)
            if found is not None:
                return found
        return unknown(DepthUnknown.NO_PIEZOMETER_NEARBY if imported else DepthUnknown.NOT_IMPORTED)
    near = nearest_piezometers(x, y, body[0], piezometers, settings)
    used = {s for _, p in near for s in p.sources}
    wells = [
        own[p.well_id].model_copy(update={"distance_m": d})
        for d, p in near
        if p.well_id is not None and p.well_id in own
    ]
    return DepthEstimate(
        state="estimated",
        ground_m=ground_m,
        water_table=table,
        depth_m=max(0.0, ground_m - table.elevation_m),
        low_m=max(0.0, ground_m - table.high_m),
        high_m=max(0.0, ground_m - table.low_m),
        karst=karst,
        sources=tuple(s for key, s in (sources or {}).items() if key in used),
        own_levels=tuple(wells),
    )


def _from_old_wells(
    x: float,
    y: float,
    ground_m: float,
    body: tuple[str, str],
    old: OldWellLevels,
    settings: OldWellsSettings,
    karst: bool,
) -> DepthEstimate | None:
    found = old_well_depths(np.array([x]), np.array([y]), np.array([ground_m]), old.wells, settings)
    depth, half = float(found.depth[0]), float(found.half[0])
    if math.isnan(depth):
        return None
    used = [old.wells[i] for i in found.used[0] if i >= 0]
    nearest = float(found.nearest_m[0])
    return DepthEstimate(
        state="estimated",
        ground_m=ground_m,
        water_table=WaterTable(
            elevation_m=ground_m - depth,
            low_m=ground_m - depth - half,
            high_m=ground_m - depth + half,
            body=body[0],
            body_label=body[1],
            piezometers=0,
            nearest_m=nearest,
        ),
        depth_m=depth,
        low_m=max(0.0, depth - half),
        high_m=depth + half,
        karst=karst,
        old_wells=OldWellsUsed(
            wells=len(used),
            nearest_m=nearest,
            first_year=min(w.year for w in used),
            last_year=max(w.year for w in used),
            provenance=old.provenance,
        ),
    )


@dataclass(frozen=True, slots=True)
class DepthGrid:
    """Metres below ground to the water table at each cell, with its range; NaN where the
    depth is unknown."""

    depth: NDArray[np.float32]
    low: NDArray[np.float32]
    high: NDArray[np.float32]


def depth_grid(
    xs: NDArray[np.float64],
    ys: NDArray[np.float64],
    ground: NDArray[np.float32],
    body_codes: NDArray[np.float32],
    body_ids: Sequence[str],
    piezometers: Sequence[PiezometerPoint],
    settings: WaterTableSettings,
    old: OldWellLevels | None = None,
    old_settings: OldWellsSettings | None = None,
) -> DepthGrid:
    """``depth_at`` at every cell: ``xs`` and ``ys`` are the cells' centres, ``body_codes``
    the index of each cell's body in ``body_ids`` (-1 or NaN outside every body)."""
    shape = ground.shape
    depth = np.full(shape, np.nan, dtype=np.float32)
    low = np.full(shape, np.nan, dtype=np.float32)
    high = np.full(shape, np.nan, dtype=np.float32)
    codes = np.where(np.isnan(body_codes), -1, body_codes).astype(np.int64)
    # cKDTree's bound is strict; ``depth_at`` keeps a piezometer at exactly the maximum.
    reach = float(np.nextafter(settings.max_distance_m, math.inf))
    for code, body in enumerate(body_ids):
        points = [p for p in piezometers if p.body == body]
        cells = (codes == code) & ~np.isnan(ground)
        if not points or not cells.any():
            continue
        k = min(settings.max_piezometers, len(points))
        tree = cKDTree(np.array([(p.x, p.y) for p in points]))
        query = np.column_stack((xs[cells], ys[cells]))
        found = tree.query(query, k=k, distance_upper_bound=reach)
        distances = np.asarray(found[0], dtype=np.float64).reshape(len(query), k)
        indices = np.asarray(found[1], dtype=np.int64).reshape(len(query), k)
        used = np.isfinite(distances)
        # Piezometers at the spot are taken alone.
        at_spot = distances[:, 0] < _AT_SPOT_M
        used[at_spot] &= distances[at_spot] < _AT_SPOT_M
        with np.errstate(divide="ignore"):
            weights = np.where(distances < _AT_SPOT_M, 1.0, 1.0 / distances**settings.power)
        weights = np.where(used, weights, 0.0)
        safe = np.where(used, indices, 0)
        surface = ground[cells].astype(np.float64)
        # Without its ground height, a piezometer is carried flat: a relief of 0.
        heights = np.array([p.ground_m or 0.0 for p in points])[safe]
        reliefs = np.array([0.0 if p.ground_m is None else p.relief for p in points])[safe]
        away_m = np.where(used, distances, 0.0)
        levels = np.array([p.level_m for p in points])[safe]
        levels = levels + _onset(away_m, settings.relief) * reliefs * (surface[:, None] - heights)
        halves = np.array([(p.high_m - p.low_m) / 2 for p in points])[safe]
        known = used[:, 0]
        total = np.where(known, weights.sum(axis=1), 1.0)
        level = (weights * levels).sum(axis=1) / total
        variance = (weights * (levels - level[:, None]) ** 2).sum(axis=1) / total
        spread = np.sqrt(variance)
        allowance = settings.range
        half = (weights * halves).sum(axis=1) / total + np.where(
            at_spot,
            spread,
            allowance.disagreement * spread
            + allowance.base_m
            + allowance.growth_m_per_km * away_m[:, 0] / 1000
            + allowance.depth_share * np.maximum(0.0, surface - level),
        )
        rows = np.flatnonzero(cells.ravel())[known]
        for grid, values in (
            (depth, surface - level),
            (low, surface - (level + half)),
            (high, surface - (level - half)),
        ):
            grid.ravel()[rows] = np.maximum(0.0, values[known])
    left = (codes >= 0) & np.isnan(depth) & ~np.isnan(ground)
    if old is not None and old_settings is not None and left.any():
        found = old_well_depths(
            xs[left], ys[left], ground[left].astype(np.float64), old.wells, old_settings
        )
        depth[left] = found.depth
        low[left] = np.maximum(0.0, found.depth - found.half)
        high[left] = found.depth + found.half
    return DepthGrid(depth=depth, low=low, high=high)


@dataclass(frozen=True, slots=True)
class HeldOut:
    """A piezometer's level against the estimate its neighbours give for its place."""

    error_m: float
    half_width_m: float
    nearest_m: float
    # The estimated depth to the water.
    depth_m: float

    @property
    def inside(self) -> bool:
        return self.error_m <= self.half_width_m


def held_out(piezometers: Sequence[PiezometerPoint], settings: WaterTableSettings) -> list[HeldOut]:
    """Each piezometer estimated from the others of its body: what the range is worth where
    nobody has measured. Those at its own place are left out with it, because at a new spot
    there is none; one with no other within the maximum distance, or without its ground
    height, is not estimated. The others' relief is measured without it too."""
    bodies: dict[str, list[PiezometerPoint]] = {}
    for point in piezometers:
        bodies.setdefault(point.body, []).append(point)
    checks = []
    for body, points in bodies.items():
        for point in points:
            ground = point.ground_m
            if ground is None:
                continue
            others = [p for p in points if math.hypot(p.x - point.x, p.y - point.y) >= _AT_SPOT_M]
            near = [
                replace(p, relief=relief_near(p.x, p.y, others, settings.relief))
                for _, p in nearest_piezometers(point.x, point.y, body, others, settings)
            ]
            table = water_table(point.x, point.y, ground, body, body, near, settings)
            if table is not None:
                checks.append(
                    HeldOut(
                        # As it is shown: water above the ground reads as a depth of 0.
                        error_m=abs(min(table.elevation_m, ground) - point.level_m),
                        half_width_m=(table.high_m - table.low_m) / 2,
                        nearest_m=table.nearest_m,
                        depth_m=max(0.0, ground - table.elevation_m),
                    )
                )
    return checks


def drilling_cost(depth: DepthEstimate, settings: DrillingSettings) -> DrillingCost | None:
    """The cost range of drilling to an estimated depth; None for an unknown one."""
    if depth.state != "estimated" or depth.low_m is None or depth.high_m is None:
        return None
    below = Decimal(str(settings.below_water_table_m))
    drilled_low = (Decimal(str(depth.low_m)) + below).quantize(_DECIMETRE, ROUND_HALF_UP)
    drilled_high = (Decimal(str(depth.high_m)) + below).quantize(_DECIMETRE, ROUND_HALF_UP)
    per_metre, fixed = settings.per_metre, settings.fixed
    return DrillingCost(
        currency=settings.currency,
        low=(drilled_low * per_metre.low + fixed.low).quantize(_EURO, ROUND_HALF_UP),
        high=(drilled_high * per_metre.high + fixed.high).quantize(_EURO, ROUND_HALF_UP),
        drilled_low_m=drilled_low,
        drilled_high_m=drilled_high,
        per_metre_low=per_metre.low,
        per_metre_high=per_metre.high,
        fixed_low=fixed.low,
        fixed_high=fixed.high,
        source=settings.source,
        priced_on=settings.priced_on,
    )
