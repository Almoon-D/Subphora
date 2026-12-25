# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The spots of one area compared with each other (decision 0060).

- The ground: the geological map's units, by the class of their materials. Units whose
  classes are close form one group; the group that gives water most easily comes first. A
  unit too small to trust joins the group nearest in class; one without a class is not
  compared.
- The water: inside a group it lies deeper under higher ground, so the group is split by
  height into bands at least ``min_relief_m`` apart, the lowest first.
- A zone is a group and a band. The ground goes first because the height only compares
  spots of one aquifer: the lowest marl of a farm is not better than its gravel terrace.
- The bands are cuts in a height that changes little by little, so a map draws the shade of
  the height itself; between two groups the ground does change, and so does the colour.
- One zone means that nothing tells the spots apart: there is then no rating at all.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import uniform_filter

from subphora.config.comparison import ComparisonSettings, GroundSettings

type FloatGrid = NDArray[np.float32]
type Mask = NDArray[np.bool_]

# The heights of a group are taken between these percentiles, so one odd cell sets nothing.
_LOWEST, _HIGHEST = 2.0, 98.0
# The shade of the line between two zones, and the top of a group's shades.
ZONE_LINE = -1.0
_BELOW_ONE = 0.999


@dataclass(frozen=True, slots=True)
class ZoneCells:
    """A zone: its group (0 the best ground), its band (0 the lowest) and its cells."""

    group: int
    band: int
    cells: Mask
    # The metres its group rises; None when the group is too flat to be split.
    relief_m: float | None


@dataclass(frozen=True, slots=True)
class Comparison:
    # Best first; empty when nothing tells the spots apart.
    zones: tuple[ZoneCells, ...]
    # Per unit, its group; None for a unit that is not compared.
    groups: tuple[int | None, ...]
    ground_differs: bool
    # The most a group rises, and the least height between neighbouring bands of a group
    # that is split; None when none is.
    relief_m: float
    step_m: float | None
    # 1 in the first zone to 0 in the last; NaN where not compared.
    rating: FloatGrid
    # Metres above the lowest ground of the same group; NaN where not compared and in a
    # group too flat to be split.
    above_m: FloatGrid
    # The area's cells that are not compared.
    left_out: Mask


def smoothed(ground_m: FloatGrid, cell_m: float, half_m: float) -> FloatGrid:
    """The mean height of the square around each cell, over the cells that have one."""
    size = 2 * round(half_m / cell_m) + 1
    valid = ~np.isnan(ground_m)
    total = uniform_filter(np.where(valid, ground_m, 0.0).astype(np.float64), size)
    share = uniform_filter(valid.astype(np.float64), size)
    result = np.full(ground_m.shape, np.nan)
    np.divide(total, share, out=result, where=valid)
    return result.astype(np.float32)


def ground_groups(
    classes: Sequence[float | None], shares: Sequence[float], settings: GroundSettings
) -> list[int | None]:
    """Each unit's group, 0 for the ground that gives water most easily. A group holds the
    classes less than ``min_class_gap`` below its best one."""
    trusted = sorted(
        {
            c
            for c, share in zip(classes, shares, strict=True)
            if c is not None and share >= settings.min_unit_share
        },
        reverse=True,
    )
    if not trusted:
        return [None] * len(classes)
    tops = [trusted[0]]
    for value in trusted[1:]:
        if tops[-1] - value >= settings.min_class_gap - 1e-9:
            tops.append(value)
    group_of = {v: sum(top >= v for top in tops) - 1 for v in trusted}
    result: list[int | None] = []
    for held in classes:
        if held is None:
            result.append(None)
        else:
            distances = [(abs(t - held), -t) for t in trusted]
            result.append(group_of[-min(distances)[1]])
    return result


def compare_spots(
    ground_m: FloatGrid,
    unit_codes: FloatGrid,
    classes: Sequence[float | None],
    inside: Mask,
    settings: ComparisonSettings,
) -> Comparison:
    """``ground_m`` is the smoothed height; ``unit_codes`` each cell's index in ``classes``
    (NaN where the map draws no unit). When no unit has a class, only the heights compare."""
    present = inside & ~np.isnan(ground_m)
    total = max(1, int(present.sum()))
    codes = np.where(np.isnan(unit_codes), -1, unit_codes).astype(np.int64)
    shares = [float((present & (codes == k)).sum()) / total for k in range(len(classes))]
    groups = ground_groups(classes, shares, settings.ground)
    known = [g for g in groups if g is not None]
    group_grid = np.full(ground_m.shape, -1, dtype=np.int64)
    if known:
        for unit, group in enumerate(groups):
            if group is not None:
                group_grid[present & (codes == unit)] = group
    else:
        group_grid[present] = 0
    count = max(known, default=0) + 1
    bands_each = max(1, settings.max_zones // count)
    water = settings.water
    heights = np.full(ground_m.shape, np.nan, dtype=np.float32)
    zones: list[ZoneCells] = []
    most_relief = 0.0
    step: float | None = None
    for group in range(count):
        cells = group_grid == group
        if not cells.any():
            continue
        low, high = (float(v) for v in np.percentile(ground_m[cells], [_LOWEST, _HIGHEST]))
        relief = high - low
        most_relief = max(most_relief, relief)
        bands = min(bands_each, math.floor(relief / water.min_relief_m))
        if bands < 2:
            zones.append(ZoneCells(group=group, band=0, cells=cells, relief_m=None))
            continue
        above = np.maximum(0.0, ground_m - low)
        heights[cells] = above[cells]
        width = relief / bands
        step = width if step is None else min(step, width)
        band_grid = np.zeros(ground_m.shape, dtype=np.int64)
        band_grid[cells] = np.minimum(bands - 1, np.floor(above[cells] / width).astype(np.int64))
        for band in range(bands):
            of_band = cells & (band_grid == band)
            if of_band.any():
                zones.append(ZoneCells(group=group, band=band, cells=of_band, relief_m=relief))
    rating = np.full(ground_m.shape, np.nan, dtype=np.float32)
    if len(zones) < 2:
        zones = []
    for place, zone in enumerate(zones):
        rating[zone.cells] = 1.0 - place / (len(zones) - 1)
    return Comparison(
        zones=tuple(zones),
        groups=tuple(groups),
        ground_differs=count > 1,
        relief_m=most_relief,
        step_m=step,
        rating=rating,
        above_m=heights,
        left_out=inside & (group_grid < 0),
    )


def zone_shades(
    zone_of: NDArray[np.int64],
    groups: Sequence[int],
    reliefs: Sequence[float | None],
    above_m: FloatGrid,
    line_share: float,
) -> FloatGrid:
    """What the map draws at each cell: its group plus how far up the group's own rise it
    lies (0 the lowest, just under 1 the highest, the middle in a flat group), so a shade
    changes with the height and a whole number is another ground. ``zone_of`` is each
    cell's place in ``groups`` and ``reliefs``, -1 where not compared (NaN here). Negative
    is the line between two zones, ``line_share`` of the longer side wide."""
    shades = np.full(zone_of.shape, np.nan, dtype=np.float32)
    for place, (group, relief) in enumerate(zip(groups, reliefs, strict=True)):
        cells = zone_of == place
        share = np.full(int(cells.sum()), 0.5) if relief is None else above_m[cells] / relief
        shades[cells] = group + np.clip(share, 0.0, _BELOW_ONE)
    width = max(1, round(line_share * max(zone_of.shape)))
    for axis in (0, 1):
        zones, drawn = np.moveaxis(zone_of, axis, 0), np.moveaxis(shades, axis, 0)
        for step in range(1, width + 1):
            here, there = zones[:-step], zones[step:]
            drawn[:-step][(here >= 0) & (there >= 0) & (here != there)] = ZONE_LINE
    return shades
