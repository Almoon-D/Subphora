# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The depth to water from the inventory's old wells (decision 0063), where no piezometer of
the spot's groundwater body is near enough.

- Each well's depth is moved to the spot's height: the water follows the land only in part
  (``relief``), so it lies deeper under higher ground. A well without its ground height
  keeps its depth.
- The estimate is the weighted median of the nearest ``max_wells`` within the maximum
  distance (the weight falls with the distance): one odd well, or a dug well on a small
  perched water, does not move it. Fewer than ``min_wells`` say nothing.
- Its half-range adds up a base, how far the wells lie from the estimate (their weighted
  median deviation), a share of the depth and an allowance per kilometre to the nearest,
  set on piezometers estimated from the old wells around them.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import cKDTree

from subphora.config.depth import OldWellsSettings
from subphora.domain.old_wells import OldWell

type Values = NDArray[np.float64]

# Spots estimated at once, to bound the memory of a large grid.
_CHUNK = 100_000


@dataclass(frozen=True, slots=True)
class OldWellDepths:
    """Per spot: the depth to the water and its half-range (NaN where too few wells are
    near), and the wells used, nearest first (spots x ``max_wells``, -1 for none) with the
    distance to the nearest."""

    depth: Values
    half: Values
    used: NDArray[np.int64]
    nearest_m: Values


def _weighted_median(values: Values, weights: Values) -> Values:
    """Per row; a value of weight 0 does not count."""
    order = np.argsort(np.where(weights > 0, values, np.inf), axis=1, kind="stable")
    reached = np.take_along_axis(weights, order, axis=1).cumsum(axis=1)
    at = (reached >= reached[:, -1:] / 2).argmax(axis=1)
    rows = np.arange(len(values))
    return np.asarray(values[rows, order[rows, at]], dtype=np.float64)


def old_well_depths(
    xs: Values, ys: Values, ground: Values, wells: Sequence[OldWell], settings: OldWellsSettings
) -> OldWellDepths:
    """The estimate at each spot (1-D arrays)."""
    parts = [
        _estimated(xs[i : i + _CHUNK], ys[i : i + _CHUNK], ground[i : i + _CHUNK], wells, settings)
        for i in range(0, max(len(xs), 1), _CHUNK)
    ]
    return OldWellDepths(
        depth=np.concatenate([p.depth for p in parts]),
        half=np.concatenate([p.half for p in parts]),
        used=np.concatenate([p.used for p in parts]),
        nearest_m=np.concatenate([p.nearest_m for p in parts]),
    )


def _estimated(
    xs: Values, ys: Values, ground: Values, wells: Sequence[OldWell], settings: OldWellsSettings
) -> OldWellDepths:
    spots, most = len(xs), settings.max_wells
    if not wells or not spots:
        nothing = np.full(spots, np.nan)
        return OldWellDepths(nothing, nothing, np.full((spots, most), -1), nothing)
    k = min(most, len(wells))
    found = cKDTree(np.array([(w.x, w.y) for w in wells])).query(
        np.column_stack((xs, ys)), k=k, distance_upper_bound=settings.max_distance_m
    )
    distances = np.asarray(found[0], dtype=np.float64).reshape(spots, k)
    near = np.isfinite(distances)
    wells_at = np.where(near, np.asarray(found[1], dtype=np.int64).reshape(spots, k), 0)
    weights = np.where(
        near, 1 / np.maximum(np.where(near, distances, 1.0), settings.least_distance_m), 0.0
    )
    heights = np.array([np.nan if w.ground_m is None else w.ground_m for w in wells])[wells_at]
    rise = np.nan_to_num(ground[:, None] - heights)
    depths = np.array([w.depth_m for w in wells])[wells_at] + (1 - settings.relief) * rise
    middle = _weighted_median(depths, weights)
    allowed = settings.range
    depth = np.maximum(0.0, middle)
    half = (
        allowed.base_m
        + allowed.disagreement * _weighted_median(np.abs(depths - depth[:, None]), weights)
        + allowed.depth_share * depth
        + allowed.growth_m_per_km * np.where(near[:, 0], distances[:, 0], 0.0) / 1000
    )
    enough = (near.sum(axis=1) >= settings.min_wells) & ~np.isnan(ground)
    used = np.full((spots, most), -1, dtype=np.int64)
    used[:, :k] = np.where(near, wells_at, -1)
    return OldWellDepths(
        depth=np.where(enough, depth, np.nan),
        half=np.where(enough, half, np.nan),
        used=used,
        nearest_m=np.where(enough, distances[:, 0], np.nan),
    )


__all__ = ["OldWellDepths", "old_well_depths"]
