# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Whether a point belongs to an outline in a projected CRS: inside one of its polygons and
none of its holes, or within a margin of an edge; and a polygon's area there."""

import math
from collections.abc import Sequence
from itertools import pairwise
from typing import Any

type Ring = Sequence[Sequence[float]]


def _within(x: float, y: float, ring: Ring) -> bool:
    inside = False
    for (x0, y0), (x1, y1) in pairwise(ring):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _edge_distance(x: float, y: float, ring: Ring) -> float:
    best = math.inf
    for (x0, y0), (x1, y1) in pairwise(ring):
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy
        along = 0.0 if length2 == 0 else ((x - x0) * dx + (y - y0) * dy) / length2
        along = min(1.0, max(0.0, along))
        best = min(best, math.hypot(x - x0 - along * dx, y - y0 - along * dy))
    return best


def belongs(x: float, y: float, polygons: Sequence[dict[str, Any]], margin_m: float) -> bool:
    """Whether (x, y) lies in any of the GeoJSON polygons, or within ``margin_m`` of one."""
    for polygon in polygons:
        outer, *holes = polygon["coordinates"]
        if _within(x, y, outer) and not any(_within(x, y, hole) for hole in holes):
            return True
        if any(_edge_distance(x, y, ring) <= margin_m for ring in (outer, *holes)):
            return True
    return False


def polygon_area(rings: Sequence[Ring]) -> float:
    """The planar area of a polygon in square metres: its outer ring less its holes."""

    def area(ring: Ring) -> float:
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairwise(ring))) / 2

    return area(rings[0]) - sum(area(hole) for hole in rings[1:])


__all__ = ["belongs", "polygon_area"]
