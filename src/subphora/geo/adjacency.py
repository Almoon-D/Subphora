# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Which outlines lie next to each other: the gap between two outlines in metres, and the
groups that outlines within a gap of each other form (decision 0050).

Outlines come in longitude and latitude and are measured in one projected CRS. The gap is
0 when a vertex of one lies inside the other; otherwise it is the shortest distance from a
vertex of either to an edge of the other. Two outlines whose edges cross with no vertex of
either inside the other (two bars laid in a cross) read as a small gap, not 0: cadastral
parcels do not overlap, so this never decides whether two parcels are neighbours.
"""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from subphora.domain.parcels import Polygon
from subphora.geo.areas import contains
from subphora.geo.grid import transform_points

_LON_LAT = "EPSG:4326"
# Vertices compared with every edge at once: bounds the memory of one comparison.
_CHUNK = 512

type Outline = Sequence[Polygon]


class _Projected:
    """An outline in metres: its vertices, its edges and its box."""

    def __init__(self, outline: Outline, crs: str) -> None:
        points: list[tuple[float, float]] = []
        starts: list[tuple[float, float]] = []
        ends: list[tuple[float, float]] = []
        rings: list[list[tuple[float, float]]] = []
        for polygon in outline:
            for ring in polygon:
                projected = transform_points(list(ring), _LON_LAT, crs)
                rings.append(projected)
                points.extend(projected)
                starts.extend(projected[:-1])
                ends.extend(projected[1:])
        self.outline = outline
        self.vertices: NDArray[np.float64] = np.asarray(points, dtype=np.float64)
        self.starts: NDArray[np.float64] = np.asarray(starts, dtype=np.float64)
        self.ends: NDArray[np.float64] = np.asarray(ends, dtype=np.float64)
        self.box = (
            float(self.vertices[:, 0].min()),
            float(self.vertices[:, 1].min()),
            float(self.vertices[:, 0].max()),
            float(self.vertices[:, 1].max()),
        )


def _box_gap(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return float(np.hypot(dx, dy))


def _vertex_edge_gap(points: NDArray[np.float64], other: _Projected) -> float:
    """The shortest distance from any of ``points`` to any edge of ``other``."""
    starts, edges = other.starts, other.ends - other.starts
    lengths = np.maximum((edges**2).sum(axis=1), np.finfo(np.float64).tiny)
    best = np.inf
    for begin in range(0, len(points), _CHUNK):
        chunk = points[begin : begin + _CHUNK, None, :]
        along = np.clip(((chunk - starts) * edges).sum(axis=2) / lengths, 0.0, 1.0)
        nearest = starts + along[..., None] * edges
        best = min(best, float(np.sqrt(((chunk - nearest) ** 2).sum(axis=2)).min()))
    return best


def _inside(points: NDArray[np.float64], outline: Outline) -> bool:
    """Whether the first vertex of any polygon of ``points`` (in degrees) is inside."""
    return any(contains(tuple(outline), float(x), float(y)) for x, y in points)


def _gap(a: _Projected, b: _Projected) -> float:
    firsts_a = np.asarray([polygon[0][0] for polygon in a.outline], dtype=np.float64)
    firsts_b = np.asarray([polygon[0][0] for polygon in b.outline], dtype=np.float64)
    if _inside(firsts_a, b.outline) or _inside(firsts_b, a.outline):
        return 0.0
    return min(_vertex_edge_gap(a.vertices, b), _vertex_edge_gap(b.vertices, a))


def outline_gap_m(a: Outline, b: Outline, crs: str) -> float:
    """The gap between two outlines in metres, measured in ``crs``."""
    return _gap(_Projected(a, crs), _Projected(b, crs))


def groups_within(outlines: Sequence[Outline], gap_m: float, crs: str) -> list[list[int]]:
    """The indices of ``outlines`` grouped so that each outline lies within ``gap_m`` of
    another of its group (a chain counts): every group in the order of its first index,
    each sorted."""
    projected = [_Projected(outline, crs) for outline in outlines]
    parent = list(range(len(projected)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for i, a in enumerate(projected):
        for j in range(i + 1, len(projected)):
            b = projected[j]
            if root(i) == root(j) or _box_gap(a.box, b.box) > gap_m:
                continue
            if _gap(a, b) <= gap_m:
                parent[root(j)] = root(i)
    groups: dict[int, list[int]] = {}
    for index in range(len(projected)):
        groups.setdefault(root(index), []).append(index)
    return sorted(groups.values(), key=lambda group: group[0])
