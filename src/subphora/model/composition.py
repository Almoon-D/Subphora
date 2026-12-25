# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The most probable composition of the ground, row by row (decision 0061).

What is estimated is the group of materials (gravel and sand, clay and silt, limestone…)
at a place and a depth. Two kinds of evidence are added up:

- **Boreholes near it with a log**: what each one crossed at the same depth below the
  ground, with a weight exp(-distance / ``kernel.distance_m``). A log that ends above that
  depth says nothing there.
- **What logs usually cross** at that depth, with the weight ``kernel.prior_weight``: those
  of the region (``regions``, decision 0064), the nearer the more, over Spain's under the
  material the geological map names at the surface (``table``).

The result is each group's share of the total weight. A share is not a probability: how
often the first group is right at each share was measured on boreholes left out of the sum
(``held_out``), and that measured frequency is what the page shows (``reliability``).
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from subphora.config.composition import UNNAMED, CompositionSettings, Region, RockGroup
from subphora.config.materials import MaterialsSettings
from subphora.model.materials import materials_in

# Per surface group (or "unnamed") and depth band, the share of each group.
type Table = Mapping[str, Sequence[Sequence[float]]]
# Rows x groups.
type Shares = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class LogLayer:
    """A stretch of a borehole: from ``top_m`` to ``bottom_m`` below the ground."""

    top_m: float
    bottom_m: float
    text: str


@dataclass(frozen=True, slots=True)
class LoggedWell:
    """A borehole with its log, in a projected CRS: each group's share per row (rows x
    groups), NaN where the log says nothing."""

    id: str
    x: float
    y: float
    rows: Shares


def groups_in(
    text: str | None, composition: CompositionSettings, materials: MaterialsSettings
) -> tuple[int, ...]:
    """The positions in ``composition.groups`` of the groups a text names, in its order. A
    word for how the ground was laid down counts only when no material is named."""
    of = {m: i for i, g in enumerate(composition.groups) for m in g.materials}
    named = materials_in(text, materials)
    rocks = [m for m in named if m.kind == "material"]
    return tuple(dict.fromkeys(of[m.id] for m in rocks or named))


def water_of(
    group: RockGroup, composition: CompositionSettings, materials: MaterialsSettings
) -> Literal["usual", "variable", "rare"]:
    """How often such ground gives water, from its materials' ``water_class``."""
    classes = [m.water_class for m in materials.materials if m.id in group.materials]
    mean = sum(classes) / len(classes)
    if mean >= composition.water_from.usual:
        return "usual"
    return "variable" if mean >= composition.water_from.variable else "rare"


def log_rows(
    layers: Sequence[LogLayer],
    row_m: float,
    rows: int,
    composition: CompositionSettings,
    materials: MaterialsSettings,
) -> Shares:
    """The groups' shares in each row of ``row_m``. A layer naming several groups counts
    for each in equal parts; layers over the same stretch are read together; a row is NaN
    unless named layers cover ``min_row_cover`` of it."""
    named: dict[tuple[float, float], dict[int, None]] = {}
    for layer in layers:
        found = named.setdefault((layer.top_m, layer.bottom_m), {})
        found.update(dict.fromkeys(groups_in(layer.text, composition, materials)))
    metres = np.zeros((rows, len(composition.groups)))
    for (top, bottom), groups in named.items():
        for row in range(rows):
            overlap = min(bottom, (row + 1) * row_m) - max(top, row * row_m)
            if overlap > 0 and groups:
                metres[row, list(groups)] += overlap / len(groups)
    covered = metres.sum(axis=1)
    shares = np.full_like(metres, math.nan)
    enough = covered >= composition.min_row_cover * row_m
    shares[enough] = metres[enough] / covered[enough, None]
    return shares


def band_of(value: float, starts: Sequence[float]) -> int:
    """The last band whose start ``value`` reaches."""
    return max(i for i, start in enumerate(starts) if value >= start)


def regional_table(
    x: float,
    y: float,
    composition: CompositionSettings,
    regions: Sequence[Region] | None = None,
    table: Table | None = None,
) -> Table:
    """The table for a place (in the CRS of the first national grid): Spain's, moved
    towards what the logs of the squares around crossed whatever lay at the surface. Far
    from every square it stays Spain's."""
    regions = composition.regions if regions is None else regions
    table = composition.table if table is None else table
    kernel = composition.kernel
    of = {g.id: i for i, g in enumerate(composition.groups)}
    crossed = np.zeros((len(composition.bands_m), len(composition.groups)))
    for region in regions:
        gap = math.hypot(region.east_m - x, region.north_m - y)
        weight = math.exp(-gap / kernel.region_distance_m)
        for group, rows in region.crossed.items():
            crossed[:, of[group]] += weight * np.array(rows)
    return {
        key: (
            (crossed + kernel.table_rows * np.array(bands))
            / (crossed.sum(axis=1, keepdims=True) + kernel.table_rows)
        ).tolist()
        for key, bands in table.items()
    }


def usual_rows(
    surface: Sequence[int],
    row_m: float,
    rows: int,
    composition: CompositionSettings,
    table: Table | None = None,
) -> Shares:
    """What logs usually cross under a surface whose text names these groups, the first
    being its main one (rows x groups): that group's rows of the table, and the
    named groups themselves carried down with the weight ``kernel.surface_share``."""
    table = composition.table if table is None else table
    key = composition.groups[surface[0]].id if surface else UNNAMED
    bands = [band_of((r + 0.5) * row_m, composition.bands_m) for r in range(rows)]
    usual: Shares = np.asarray(table[key], dtype=np.float64)[bands]
    usual = usual / usual.sum(axis=1, keepdims=True)
    if surface:
        carried = np.zeros(len(composition.groups))
        # Halved from one to the next: a text names its main material first.
        carried[list(surface)] = [0.5**i for i in range(len(surface))]
        share = composition.kernel.surface_share
        usual = share * carried / carried.sum() + (1 - share) * usual
    return usual


@dataclass(frozen=True, slots=True)
class Estimate:
    """At one place: the groups' shares per row (rows x groups), and how many logs reach
    each row."""

    shares: Shares
    logs: tuple[int, ...]
    nearest_m: float | None


def estimate(
    x: float,
    y: float,
    surface: Sequence[int],
    wells: Sequence[LoggedWell],
    row_m: float,
    rows: int,
    composition: CompositionSettings,
    table: Table | None = None,
) -> Estimate:
    kernel = composition.kernel
    total = kernel.prior_weight * usual_rows(surface, row_m, rows, composition, table)
    distances = [math.hypot(w.x - x, w.y - y) for w in wells]
    near = [
        (d, w)
        for d, w in zip(distances, wells, strict=True)
        if d <= composition.logs.max_distance_m
    ]
    if near:
        stack = np.stack([w.rows for _, w in near])
        weights = np.exp(-np.array([d for d, _ in near]) / kernel.distance_m)
        total = total + np.einsum("w,wrg->rg", weights, np.nan_to_num(stack))
        logs = tuple(int(n) for n in (~np.isnan(stack[:, :, 0])).sum(axis=0))
    else:
        logs = (0,) * rows
    return Estimate(
        shares=total / total.sum(axis=1, keepdims=True),
        logs=logs,
        nearest_m=min((d for d, _ in near), default=None),
    )


def right_share(share: float, logs: int, composition: CompositionSettings) -> float:
    """How often a first group with this share was right on the boreholes held out, with
    ``logs`` logs reaching the row or none."""
    bands = composition.reliability if logs else composition.map_reliability
    return next(r.right for r in reversed(bands) if share >= r.from_share)


__all__ = [
    "Estimate",
    "LogLayer",
    "LoggedWell",
    "Shares",
    "Table",
    "band_of",
    "estimate",
    "groups_in",
    "log_rows",
    "regional_table",
    "right_share",
    "usual_rows",
    "water_of",
]
