# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Artificial observations only. Group identities before any date or spatial split."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from math import floor, isfinite

from scipy.cluster.hierarchy import DisjointSet


@dataclass(frozen=True)
class Site:
    key: str
    related: str
    farm: int
    xy: tuple[float, float]
    observed: date | None
    outcome: str
    precision: float

    def block(self, size):
        return tuple(floor(x / size) for x in self.xy)


def distinct(rows):
    """Transitive links. Discard ambiguous clusters instead of choosing a favourable visit."""
    groups = DisjointSet(range(len(rows)))
    links = {}
    for i, row in enumerate(rows):
        if (
            not row.key
            or not row.related
            or not all(map(isfinite, row.xy))
            or not isfinite(row.precision)
            or row.precision <= 0
        ):
            raise ValueError("missing site lineage or precision")
        for tag in (("id", row.key), ("family", row.related), ("position", row.xy)):
            groups.merge(i, links.setdefault(tag, i))
    sites = []
    flow = Counter(rows=len(rows), duplicates=len(rows) - groups.n_subsets)
    for indices in groups.subsets():
        group = [rows[i] for i in sorted(indices)]
        if any(s.observed is None for s in group):
            flow["undated"] += 1
        elif len({(s.farm, s.xy, s.outcome) for s in group}) != 1:
            raise ValueError("conflicting physical site")
        else:
            first = min(group, key=lambda s: s.observed)
            sites.append(replace(first, precision=max(s.precision for s in group)))
    return sites, flow


def cohort(cfg, spec):
    """One block per farm, with an independent, earlier inventory point across its edge."""
    world, design = spec["world"], spec["evaluation"]
    step = design["block_m"] * cfg["spacing_blocks"]
    n = cfg["blocks_per_domain_period"]
    origins, rows = {}, []
    for period in ("development", "temporal"):
        for domain, places in cfg["domains"].items():
            for i in range(n):
                farm = len(origins) + 1
                dy, dx = divmod(farm - 1, design["folds"])
                x = world["origin"][0] + dx * step
                y = world["origin"][1] + dy * step
                origins[farm] = (domain, period, (x, y))
                count = len(places) if i % 2 else cfg["sparse_sites"]
                for j, point in enumerate(places[:count]):
                    name = f"{farm}-{j}"
                    site = Site(
                        name,
                        name,
                        farm,
                        (x + point[0], y + point[1]),
                        cfg[period],
                        "positive",
                        cfg["precision_m"],
                    )
                    rows.append(site)
                    if j == 0:
                        rows.append(replace(site, key=f"alias-{name}"))
                for kind in ("dry", "low", "zero", "imprecise", "undated"):
                    name = f"{farm}-{kind}"
                    u, v = cfg[f"{kind}_xy"]
                    rows.append(
                        Site(
                            name,
                            name,
                            farm,
                            (x + u, y + v),
                            None if kind == "undated" else cfg[period],
                            "positive" if kind in {"imprecise", "undated"} else kind,
                            cfg["imprecise_m"] if kind == "imprecise" else cfg["precision_m"],
                        )
                    )
                u, v = world["well_m"]
                name = f"inventory-{farm}"
                rows.append(
                    Site(
                        name,
                        name,
                        -farm,
                        (x + u, y + v),
                        cfg["edition"],
                        "zero",
                        cfg["precision_m"],
                    )
                )
    return origins, rows


def split(sites, held, cutoff, block_m, buffered):
    """Exclude the whole held block and, for transfer, all blocks within reach of its edge."""
    if not held or any(s.observed is None or s.observed != cutoff for s in held):
        raise ValueError("invalid test period or empty fold")
    farms = {s.farm for s in held}
    blocks = {s.block(block_m) for s in held}
    train, removed = [], Counter()
    for s in sites:
        if s.observed is None or s.observed >= cutoff:
            removed["not_earlier"] += 1
        elif s.farm in farms or s.block(block_m) in blocks:
            removed["held_group"] += 1
        elif buffered and any(
            max(abs(a - b) for a, b in zip(s.block(block_m), block, strict=True))
            <= 1 + floor(buffered / block_m)
            for block in blocks
        ):
            removed["buffer"] += 1
        else:
            train.append(s)
    return train, removed


def audit(train, held, cutoff, block_m, lineage):
    """Check actual feature ancestry against the allowed training set, including aliases."""
    allowed = {s.key for s in train}
    if set(lineage) - allowed or any(s.observed is None or s.observed >= cutoff for s in train):
        raise ValueError("leaked derivative or late input")
    for attr in ("key", "related", "farm", "xy"):
        if {getattr(s, attr) for s in train} & {getattr(s, attr) for s in held}:
            raise ValueError("leaked group")
    if {s.block(block_m) for s in train} & {s.block(block_m) for s in held}:
        raise ValueError("leaked block")
