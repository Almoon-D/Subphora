# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The views of an area on one scale for every area (decision 0070): what each cell takes, and
what the area holds."""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from subphora.config.views import ChanceView, DepthView
from subphora.domain.views import AreaChance, Chance, ChanceKind, ChancePart, DepthRange
from subphora.model.depth import DepthGrid

type FloatGrid = NDArray[np.float32]


def chance_kind(on_body: bool, water_class: float | None, easy_class: float) -> ChanceKind | None:
    """None over a groundwater body whose ground has no class."""
    if not on_body:
        return ChanceKind.OUTSIDE
    if water_class is None:
        return None
    return ChanceKind.EASY if water_class >= easy_class else ChanceKind.OTHER


def chance_of(kind: ChanceKind, view: ChanceView) -> Chance:
    measured = {
        ChanceKind.EASY: view.shares.easy,
        ChanceKind.OTHER: view.shares.other,
        ChanceKind.OUTSIDE: view.shares.outside,
    }[kind]
    return Chance(
        kind=kind,
        share=measured.share,
        low=measured.low,
        high=measured.high,
        boreholes=measured.boreholes,
    )


def area_chance(
    body_codes: FloatGrid,
    unit_codes: FloatGrid,
    classes: Sequence[float | None],
    inside: NDArray[np.bool_],
    cell_m2: float,
    view: ChanceView,
) -> tuple[FloatGrid, AreaChance | None]:
    """Each cell's share (NaN where not told) and the area's parts. ``body_codes`` is -1
    outside every groundwater body; ``unit_codes`` is each cell's index in ``classes``, NaN
    where the geological map names no unit."""
    shares = np.full(body_codes.shape, np.nan, dtype=np.float32)
    known = inside & ~np.isnan(body_codes)
    on_body = known & (body_codes >= 0)
    kinds: dict[ChanceKind, NDArray[np.bool_]] = {ChanceKind.OUTSIDE: known & ~on_body}
    for code, value in enumerate(classes):
        kind = chance_kind(True, value, view.easy_class)
        if kind is not None:
            cells = on_body & (unit_codes == code)
            kinds[kind] = kinds.get(kind, np.zeros_like(inside)) | cells
    parts = []
    for kind, cells in kinds.items():
        if cells.any():
            chance = chance_of(kind, view)
            shares[cells] = chance.share
            parts.append(ChancePart(chance=chance, area_m2=float(cells.sum()) * cell_m2))
    if not parts:
        return shares, None
    untold = inside & np.isnan(shares)
    return shares, AreaChance(
        parts=tuple(sorted(parts, key=lambda p: -p.chance.share)),
        unknown_m2=float(untold.sum()) * cell_m2,
    )


def depth_range(grid: DepthGrid, inside: NDArray[np.bool_], view: DepthView) -> DepthRange | None:
    """None where no cell of the area has a depth."""
    known = inside & ~np.isnan(grid.depth)
    if not known.any():
        return None
    low, high = (float(v) for v in np.percentile(grid.depth[known], view.percentiles))
    return DepthRange(
        low_m=low,
        high_m=high,
        margin_m=float(np.median((grid.high[known] - grid.low[known]) / 2)),
        known_share=float(known.sum() / inside.sum()),
    )


__all__ = ["area_chance", "chance_kind", "chance_of", "depth_range"]
