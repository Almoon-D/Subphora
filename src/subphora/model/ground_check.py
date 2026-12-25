# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Whether the ground the comparison puts first (decision 0060) is where a borehole gave
more water, on old pumping tests (decision 0069): of two boreholes near each other on
grounds whose classes differ as much as the comparison asks, how often the one on the better
ground gave more litres per metre the water fell."""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True, slots=True)
class TestedBorehole:
    x: float
    y: float
    # Of the ground the geological map names at its mouth (materials.yaml).
    water_class: float
    # Litres per second and metre of drawdown.
    specific_capacity: float


@dataclass(frozen=True, slots=True)
class GroundPairs:
    boreholes: int
    pairs: int
    # The share of pairs where the better ground gave more, and its interval.
    right: float
    low: float
    high: float


def ground_pairs(
    boreholes: Sequence[TestedBorehole],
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
            or a.specific_capacity == b.specific_capacity
        ):
            continue
        square = (int(a.x // block_m), int(a.y // block_m))
        right, pairs = squares.get(square, (0, 0))
        better = (a.water_class > b.water_class) == (a.specific_capacity > b.specific_capacity)
        squares[square] = (right + better, pairs + 1)
    if not squares:
        return None
    held = [squares[s] for s in sorted(squares)]

    def share(counts: Sequence[tuple[int, int]]) -> float:
        return sum(right for right, _ in counts) / sum(pairs for _, pairs in counts)

    # A seeded draw of squares, not a secret.
    chance = random.Random(seed)
    drawn = sorted(share(chance.choices(held, k=len(held))) for _ in range(resamples))
    tail = (1 - interval) / 2
    return GroundPairs(
        boreholes=len(boreholes),
        pairs=sum(pairs for _, pairs in held),
        right=share(held),
        low=drawn[int(tail * resamples)],
        high=drawn[min(int((1 - tail) * resamples), resamples - 1)],
    )


__all__ = ["GroundPairs", "TestedBorehole", "ground_pairs"]
