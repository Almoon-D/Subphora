# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Candidate spots and the area's means (MASTER_PLAN §4.3).

- Candidates: where the area's spots compare (decision 0060), the cells of the first zone,
  then of the next; inside a zone, or without zones, those with the highest index. All
  among those whose confidence reaches the minimum, each at least the minimum separation
  from every better one. A cell that lacks an input most of the area has is never a
  candidate: the weights renormalise over what is present, so a missing low-suitability
  input would raise its index. Equal indices are ordered by confidence, then by the mean
  index of their neighbourhood (a spot inside a good zone before one on its margin or on
  the area's edge), then north to south and west to east.
- The area's means over its scored cells: the index, each criterion's share of the weight
  (zero where its input is missing) and contribution, the share of cells where each input
  is present, and the confidence components. Means are linear, so the mean index is the
  sum of the mean contributions, as at a cell.
"""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import uniform_filter

from subphora.config.model import ModelSettings
from subphora.domain.potential import ComponentId
from subphora.model.evaluate import Evaluation

type Mask = NDArray[np.bool_]


def select_candidates(
    index: NDArray[np.floating],
    confidence: NDArray[np.floating],
    inside: Mask,
    cell_m: float,
    count: int,
    min_confidence: float,
    min_separation_m: float,
    complete: Mask | None = None,
    neighbourhood_m: float = 0.0,
    rating: NDArray[np.floating] | None = None,
) -> list[tuple[int, int]]:
    """The (row, column) of up to ``count`` candidates, best first.

    ``complete`` marks the cells that may be candidates for their inputs (see
    ``complete_cells``); ``neighbourhood_m`` is the half-width of the square whose mean
    index breaks ties, cells outside the area or unscored counting as zero. ``rating``
    is the zones' (1 the first), NaN where not compared: it orders before the index, and
    its neighbourhood before the index's, so a candidate sits inside its zone.
    """
    eligible = inside & ~np.isnan(index) & (np.nan_to_num(confidence, nan=-1.0) >= min_confidence)
    if complete is not None:
        eligible &= complete
    rows, columns = np.nonzero(eligible)
    if rows.size == 0:
        return []
    size = 2 * round(neighbourhood_m / cell_m) + 1

    def surround(values: NDArray[np.floating]) -> NDArray[np.float64]:
        held = np.where(inside, np.nan_to_num(values, nan=0.0), 0.0).astype(np.float64)
        filtered = uniform_filter(held, size=size, mode="constant", cval=0.0)
        return np.asarray(filtered[rows, columns], dtype=np.float64)

    # lexsort sorts by its last key first: index, then confidence, then the neighbourhood,
    # all descending; the row-major position (nonzero's order) breaks the remaining ties.
    keys = [-surround(index), -confidence[rows, columns], -index[rows, columns]]
    if rating is not None and not np.isnan(rating).all():
        zone = np.nan_to_num(rating[rows, columns], nan=-1.0)
        # Hundredths, so that rounding in the filter does not order equal surroundings.
        keys += [-np.round(surround(rating), 2), -zone]
    order = np.lexsort(keys)
    chosen: list[tuple[int, int]] = []
    separation_cells = min_separation_m / cell_m
    for position in order:
        row, column = int(rows[position]), int(columns[position])
        if all(np.hypot(row - r, column - c) >= separation_cells for r, c in chosen):
            chosen.append((row, column))
            if len(chosen) == count:
                break
    return chosen


def tied_cells(
    index: NDArray[np.floating],
    confidence: NDArray[np.floating],
    eligible: Mask,
    min_confidence: float,
    tie_index: float,
) -> int:
    """How many cells that may be candidates have an index within ``tie_index`` of the
    highest among them: the model cannot tell them apart."""
    allowed = eligible & ~np.isnan(index)
    allowed &= np.nan_to_num(confidence, nan=-1.0) >= min_confidence
    if not allowed.any():
        return 0
    values = index[allowed]
    return int((values >= values.max() - tie_index).sum())


def complete_cells(
    suitability: Mapping[str, NDArray[np.floating]], inside: Mask, share: float
) -> Mask:
    """The cells that hold every input present in at least ``share`` of the area."""
    complete = np.ones(inside.shape, dtype=bool)
    cells = int(inside.sum())
    if cells == 0:
        return complete
    for grid in suitability.values():
        present = ~np.isnan(grid)
        if int((present & inside).sum()) >= share * cells:
            complete &= present
    return complete


@dataclass(frozen=True, slots=True)
class CriterionMeans:
    mean_share: float
    mean_contribution: float
    present_share: float


@dataclass(frozen=True, slots=True)
class AreaMeans:
    cells: int
    scored_cells: int
    # None when no cell of the area is scored.
    mean_index: float | None
    mean_confidence: float | None
    components: dict[ComponentId, float]
    # Per criterion present at some scored cell.
    criteria: dict[str, CriterionMeans]


def area_means(model: ModelSettings, evaluation: Evaluation, inside: Mask) -> AreaMeans:
    scored = inside & ~np.isnan(evaluation.index)
    cells = int(inside.sum())
    count = int(scored.sum())
    if count == 0:
        return AreaMeans(cells, 0, None, None, {}, {})
    weights = {c.id: c.weight for c in model.criteria}
    present = {
        criterion: ~np.isnan(suitability[scored])
        for criterion, suitability in evaluation.suitability.items()
    }
    present_weight = sum(
        (np.where(mask, weights[criterion], 0.0) for criterion, mask in present.items()),
        np.zeros(count),
    )
    criteria = {}
    for criterion, mask in present.items():
        if not mask.any():
            continue
        share = np.where(mask, weights[criterion] / present_weight, 0.0)
        suitability = np.nan_to_num(evaluation.suitability[criterion][scored], nan=0.0)
        criteria[criterion] = CriterionMeans(
            mean_share=float(share.mean()),
            mean_contribution=float((share * suitability).mean()),
            present_share=float(mask.mean()),
        )
    components = {
        component: float(np.asarray(grid)[scored].mean())
        for component, grid in evaluation.components.items()
    }
    return AreaMeans(
        cells=cells,
        scored_cells=count,
        mean_index=float(evaluation.index[scored].mean()),
        mean_confidence=float(evaluation.confidence[scored].mean()),
        components=components,
        criteria=criteria,
    )
