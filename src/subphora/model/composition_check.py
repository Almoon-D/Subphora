# Copyright (c) 2026 Almoon-D. All rights reserved.
"""How often the estimated composition is right, measured on boreholes it has not seen
(decision 0061), the table of what Spain's logs usually cross, and what those of each square
crossed (decision 0065).

Spain is cut into squares; whole squares are held out in turn. Each borehole held out is
estimated from the table and the regions of the other squares and from its neighbours' logs,
never its own nor one so near that it is the same borehole. A row is right when its first
group is among those the borehole crossed there.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from subphora.config.composition import UNNAMED, CompositionSettings, Region
from subphora.model.composition import (
    LoggedWell,
    Shares,
    band_of,
    estimate,
    regional_table,
    usual_rows,
)

# A share of nothing would make the loss infinite.
_LEAST_SHARE = 1e-4

Table = dict[str, list[list[float]]]


@dataclass(frozen=True, slots=True)
class SampleWell:
    """A borehole of the sample: its log and the groups the map names at its surface."""

    well: LoggedWell
    surface: tuple[int, ...]
    # Of the inventory, or of the land-reform institute (decision 0068).
    iryda: bool = False


@dataclass(frozen=True, slots=True)
class CheckBand:
    from_share: float
    rows: int
    right: float


@dataclass(frozen=True, slots=True)
class Check:
    wells: int
    rows: int
    right: float
    map_right: float
    surface_right: float
    commonest_right: float
    # The mean of -ln(share given to what was crossed): lower is better.
    log_loss: float
    # The share of rows right on the boreholes of each source; None without any.
    inventory_right: float | None
    iryda_right: float | None
    # Per band of the first group's share: rows a neighbour's log reaches, and every row
    # estimated without any log.
    by_share: tuple[CheckBand, ...]
    map_by_share: tuple[CheckBand, ...]
    # Rows and share right per depth band.
    by_depth: tuple[CheckBand, ...]
    table: Table
    regions: tuple[Region, ...]


def usual_table(
    sample: Sequence[SampleWell], row_m: float, composition: CompositionSettings
) -> Table:
    """Per surface group and depth band, the share of each group in the sample's logs, with
    ``smoothing_rows`` rows of what is assumed with no logs: the surface's own group
    carried down (under a text naming none, the commonest mix)."""
    count = len(composition.groups)
    keys = [*(g.id for g in composition.groups), UNNAMED]
    sums = {k: np.zeros((len(composition.bands_m), count)) for k in keys}
    everywhere = np.zeros(count)
    for item in sample:
        name = composition.groups[item.surface[0]].id if item.surface else UNNAMED
        for row, shares in enumerate(item.well.rows):
            if math.isnan(shares[0]):
                continue
            everywhere += shares
            band = band_of((row + 0.5) * row_m, composition.bands_m)
            sums[name][band] += shares
    # Half a row for every group: none is impossible.
    mix = (everywhere + 0.5) / (everywhere + 0.5).sum()
    smoothing = composition.calibration.smoothing_rows
    table = {}
    for index, key in enumerate(keys):
        own = mix if key == UNNAMED else np.eye(count)[index]
        rows = sums[key] + smoothing * own
        table[key] = (rows / rows.sum(axis=1, keepdims=True)).tolist()
    return table


def _squares(
    sample: Sequence[SampleWell], composition: CompositionSettings
) -> list[tuple[int, int]]:
    side = composition.calibration.block_m
    return [(int(s.well.x // side), int(s.well.y // side)) for s in sample]


def regions_of(
    sample: Sequence[SampleWell], row_m: float, composition: CompositionSettings
) -> tuple[Region, ...]:
    """What the logs of each square crossed, at their mean place."""
    grouped: dict[tuple[int, int], list[LoggedWell]] = {}
    for item, square in zip(sample, _squares(sample, composition), strict=True):
        if not np.isnan(item.well.rows).all():
            grouped.setdefault(square, []).append(item.well)
    regions = []
    for _, wells in sorted(grouped.items()):
        crossed = np.zeros((len(composition.bands_m), len(composition.groups)))
        for well in wells:
            for row, shares in enumerate(np.nan_to_num(well.rows)):
                crossed[band_of((row + 0.5) * row_m, composition.bands_m)] += shares
        regions.append(
            Region(
                east_m=float(np.mean([w.x for w in wells])),
                north_m=float(np.mean([w.y for w in wells])),
                crossed={
                    group.id: crossed[:, i].tolist()
                    for i, group in enumerate(composition.groups)
                    if crossed[:, i].any()
                },
            )
        )
    return tuple(regions)


def _folds(sample: Sequence[SampleWell], composition: CompositionSettings) -> list[int]:
    squares = _squares(sample, composition)
    order = sorted(set(squares))
    # A seeded shuffle of squares, not a secret.
    random.Random(composition.calibration.seed).shuffle(order)
    turn = {square: i % composition.calibration.folds for i, square in enumerate(order)}
    return [turn[s] for s in squares]


def _neighbours(
    sample: Sequence[SampleWell], composition: CompositionSettings
) -> list[list[LoggedWell]]:
    """Each well's neighbours, nearest first, as the page would use them."""
    places = np.array([(s.well.x, s.well.y) for s in sample])
    iryda = np.array([s.iryda for s in sample])
    calibration = composition.calibration
    found = []
    for (x, y), own in zip(places, iryda, strict=True):
        gaps = np.hypot(places[:, 0] - x, places[:, 1] - y)
        same = np.where(iryda == own, calibration.same_well_m, calibration.same_well_other_source_m)
        order = np.argsort(gaps, kind="stable")
        usable = [
            sample[i].well for i in order if same[i] < gaps[i] <= composition.logs.max_distance_m
        ]
        found.append(usable[: composition.logs.max_wells + composition.iryda.max_wells])
    return found


def check(sample: Sequence[SampleWell], row_m: float, composition: CompositionSettings) -> Check:
    if all(np.isnan(s.well.rows).all() for s in sample):
        raise ValueError("no borehole of the sample has a log with depths")
    folds = _folds(sample, composition)
    others = {
        fold: [s for s, f in zip(sample, folds, strict=True) if f != fold]
        for fold in sorted(set(folds))
    }
    tables = {fold: usual_table(rest, row_m, composition) for fold, rest in others.items()}
    regions = {fold: regions_of(rest, row_m, composition) for fold, rest in others.items()}
    usual = {
        fold: int(
            np.nansum(
                np.concatenate(
                    [s.well.rows for s, f in zip(sample, folds, strict=True) if f != fold]
                ),
                axis=0,
            ).argmax()
        )
        for fold in tables
    }
    neighbours = _neighbours(sample, composition)
    crossed: list[Shares] = []
    given: list[Shares] = []
    unaided: list[Shares] = []
    reached: list[bool] = []
    surfaces: list[int | None] = []
    depths: list[int] = []
    institute: list[bool] = []
    commonest: list[int] = []
    for item, fold, logs in zip(sample, folds, neighbours, strict=True):
        rows = item.well.rows
        table = regional_table(item.well.x, item.well.y, composition, regions[fold], tables[fold])
        result = estimate(
            item.well.x, item.well.y, item.surface, logs, row_m, len(rows), composition, table
        )
        alone = usual_rows(item.surface, row_m, len(rows), composition, table)
        for row, shares in enumerate(rows):
            if math.isnan(shares[0]):
                continue
            unaided.append(alone[row])
            reached.append(result.logs[row] > 0)
            crossed.append(shares)
            institute.append(item.iryda)
            given.append(result.shares[row])
            surfaces.append(item.surface[0] if item.surface else None)
            depths.append(band_of((row + 0.5) * row_m, composition.bands_m))
            commonest.append(usual[fold])
    truth, guess = np.stack(crossed), np.stack(given)
    index = np.arange(len(truth))
    right, share_band = _judged(truth, guess, composition)
    map_right, map_band = _judged(truth, np.stack(unaided), composition)
    near = np.array(reached)
    surface_right = [s is not None and t[s] > 0 for s, t in zip(surfaces, truth, strict=True)]

    starts = composition.calibration.reliability_from
    depth_band = np.array(depths)
    own = np.array(institute)
    return Check(
        wells=len(sample),
        rows=len(truth),
        right=float(right.mean()),
        map_right=float(map_right.mean()),
        surface_right=float(np.mean(surface_right)),
        commonest_right=float(np.mean(truth[index, commonest] > 0)),
        log_loss=float(-(truth * np.log(np.maximum(guess, _LEAST_SHARE))).sum(axis=1).mean()),
        inventory_right=None if own.all() else float(right[~own].mean()),
        iryda_right=float(right[own].mean()) if own.any() else None,
        by_share=_by_band(starts, share_band[near], right[near]),
        map_by_share=_by_band(starts, map_band, map_right),
        by_depth=_by_band(composition.bands_m, depth_band, right),
        table=usual_table(sample, row_m, composition),
        regions=regions_of(sample, row_m, composition),
    )


def _judged(
    truth: Shares, guess: Shares, composition: CompositionSettings
) -> tuple[npt.NDArray[np.bool_], npt.NDArray[np.int_]]:
    """Per row: whether the first group was crossed, and the band of its share."""
    first = guess.argmax(axis=1)
    index = np.arange(len(truth))
    starts = composition.calibration.reliability_from
    bands = np.array([band_of(float(s), starts) for s in guess[index, first]])
    return truth[index, first] > 0, bands


def _by_band(
    starts: Sequence[float], bands: npt.NDArray[np.int_], right: npt.NDArray[np.bool_]
) -> tuple[CheckBand, ...]:
    return tuple(
        CheckBand(start, int((bands == i).sum()), float(right[bands == i].mean()))
        for i, start in enumerate(starts)
        if (bands == i).any()
    )


__all__ = ["Check", "CheckBand", "SampleWell", "check", "regions_of", "usual_table"]
