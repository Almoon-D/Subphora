# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The old boreholes against what the maps say of their ground.

- Whether the ground the comparison puts first (decision 0060) is where a borehole did
  better: of two near each other on grounds whose classes differ as much as the comparison
  asks, how often the one on the better ground gave more litres per metre the water fell
  (decision 0069), or was the one of the two that found water (decision 0070).
- How many of those on each kind of ground found water (decision 0070), the shares that the
  chance view draws.

Every interval draws whole squares again: the boreholes of one valley are not independent."""

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import combinations

from subphora.domain.views import ChanceKind


@dataclass(frozen=True, slots=True)
class ComparedBorehole:
    x: float
    y: float
    # Of the ground the geological map names at its mouth (materials.yaml).
    water_class: float
    # How well it did: litres per second and metre of drawdown, or 1 with water and 0 without.
    gave: float


@dataclass(frozen=True, slots=True)
class GroundPairs:
    boreholes: int
    pairs: int
    # The share of pairs where the better ground gave more, and its interval.
    right: float
    low: float
    high: float


def ground_pairs(
    boreholes: Sequence[ComparedBorehole],
    distance_m: tuple[float, float],
    min_class_gap: float,
    block_m: float,
    interval: float,
    resamples: int,
    seed: int,
) -> GroundPairs | None:
    """None without any pair to compare. The interval draws whole squares of ``block_m``
    again: the pairs of one valley are not independent."""
    near, far = distance_m
    squares: dict[tuple[int, int], tuple[int, int]] = {}
    for a, b in combinations(boreholes, 2):
        apart = math.hypot(a.x - b.x, a.y - b.y)
        if (
            not near <= apart <= far
            or abs(a.water_class - b.water_class) < min_class_gap
            or a.gave == b.gave
        ):
            continue
        square = (int(a.x // block_m), int(a.y // block_m))
        right, pairs = squares.get(square, (0, 0))
        better = (a.water_class > b.water_class) == (a.gave > b.gave)
        squares[square] = (right + better, pairs + 1)
    if not squares:
        return None
    held = [squares[s] for s in sorted(squares)]
    low, high = _interval(held, interval, resamples, seed)
    return GroundPairs(
        boreholes=len(boreholes),
        pairs=sum(pairs for _, pairs in held),
        right=_share(held),
        low=low,
        high=high,
    )


def _share(counts: Sequence[tuple[int, int]]) -> float:
    return sum(yes for yes, _ in counts) / sum(total for _, total in counts)


def _interval(
    squares: Sequence[tuple[int, int]], interval: float, resamples: int, seed: int
) -> tuple[float, float]:
    """The interval of the share over squares, each its count of yes and its total."""
    # A seeded draw of squares, not a secret.
    chance = random.Random(seed)
    drawn = sorted(_share(chance.choices(squares, k=len(squares))) for _ in range(resamples))
    tail = (1 - interval) / 2
    return drawn[int(tail * resamples)], drawn[min(int((1 - tail) * resamples), resamples - 1)]


@dataclass(frozen=True, slots=True)
class DrilledBorehole:
    x: float
    y: float
    # Whether a groundwater body lies under it, and the class of the ground at its mouth.
    on_body: bool
    water_class: float | None
    found: bool


@dataclass(frozen=True, slots=True)
class FoundShare:
    boreholes: int
    share: float
    low: float
    high: float


def found_shares(
    boreholes: Sequence[DrilledBorehole],
    kind_of: Callable[[DrilledBorehole], ChanceKind | None],
    block_m: float,
    interval: float,
    resamples: int,
    seed: int,
) -> dict[ChanceKind, FoundShare]:
    """Per kind of ground with a borehole, the share of them that found water."""
    squares: dict[ChanceKind, dict[tuple[int, int], tuple[int, int]]] = {}
    for borehole in boreholes:
        kind = kind_of(borehole)
        if kind is None:
            continue
        held = squares.setdefault(kind, {})
        square = (int(borehole.x // block_m), int(borehole.y // block_m))
        yes, total = held.get(square, (0, 0))
        held[square] = (yes + borehole.found, total + 1)
    result = {}
    for kind in ChanceKind:
        if kind in squares:
            counts = [squares[kind][s] for s in sorted(squares[kind])]
            low, high = _interval(counts, interval, resamples, seed)
            result[kind] = FoundShare(sum(n for _, n in counts), _share(counts), low, high)
    return result


__all__ = [
    "ComparedBorehole",
    "DrilledBorehole",
    "FoundShare",
    "GroundPairs",
    "found_shares",
    "ground_pairs",
]
