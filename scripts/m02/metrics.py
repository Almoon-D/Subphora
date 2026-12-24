# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Paired, within-farm area budgets. Only the area, never a site, can be fractional."""

import math
from statistics import NormalDist

import numpy as np

from subphora.model.validation import weighted_auc


def capture(scores, counts, share):
    """One entry per lawful cell. NaN means unavailable, including complete abstention."""
    if scores.shape != counts.shape or not scores.size or not 0 < share <= 1:
        raise ValueError("invalid or empty land")
    valid = np.isfinite(scores)
    budget = share * scores.size
    served = int(valid.sum())
    if not served:
        return {
            "hits": 0,
            "best": 0,
            "worst": 0,
            "tied": 0,
            "served": 0,
            "unserved": int(counts.sum()),
        }
    rank = min(math.ceil(budget), served)
    cutoff = np.partition(scores[valid], -rank)[-rank]
    above = valid & (scores > cutoff)
    tie = valid & (scores == cutoff)
    room = min(budget, served) - int(above.sum())
    occupants = np.sort(counts[tie])
    certain = int(counts[above].sum())

    def bound(order):
        n = math.floor(room)
        extra = (room - n) * order[n] if n < len(order) else 0
        return float(certain + order[:n].sum() + extra)

    return {
        "hits": certain + room * int(occupants.sum()) / len(occupants),
        "best": bound(occupants[::-1]),
        "worst": bound(occupants),
        "tied": len(occupants),
        "served": served,
        "unserved": int(counts[~valid].sum()),
    }


def discrimination(scores, positives, other):
    """Separate observed classes. No background substitution when a class is missing."""
    valid = np.isfinite(scores)
    a, b = valid & (positives > 0), valid & (other > 0)
    if not a.any() or not b.any():
        return None
    return weighted_auc(scores[a], scores[b], positives[a], other[b])


def matched(scores, positives, density):
    """For each survey density, rank positives against land of that same density."""
    total, used = 0.0, 0
    for level in np.unique(density):
        cells = (density == level) & np.isfinite(scores)
        count = int(positives[cells].sum())
        if count:
            total += count * discrimination(scores, positives * cells, cells)
            used += count
    return total / used if used else None


def paired(blocks, design, samples):
    """Each block contributes (denominator, hits A, hits B), preserving paired site weights."""
    if not blocks:
        raise ValueError("missing blocks")
    data = np.asarray(list(blocks.values()), dtype=float)
    n, left, right = data.T
    if not np.isfinite(data).all() or np.any(n <= 0):
        raise ValueError("invalid block")
    delta = left - right
    result = {
        "gain": float(delta.sum() / n.sum()),
        "effective_blocks": float(n.sum() ** 2 / (n @ n)),
        "block_range": [float(x) for x in (min(delta / n), max(delta / n))],
        "interval": None,
    }
    if n.size > 1:
        rng = np.random.default_rng(design["seed"])
        draws = rng.integers(n.size, size=(samples, n.size))
        estimates = delta[draws].sum(axis=1) / n[draws].sum(axis=1)
        tail = (1 - design["confidence"]) / 2
        result["interval"] = np.quantile(estimates, [tail, 1 - tail]).tolist()
    return result


def power_floor(design, power):
    # Normal planning approximation for independent paired block means, SD at most one.
    z = NormalDist().inv_cdf
    return math.ceil(((z((1 + design["confidence"]) / 2) + z(power)) / design["minimum_gain"]) ** 2)


def verdict(design, pair, served_change, strata, *, adequate, geography, safety):
    """A positive arithmetic result never establishes field skill on synthetic data."""
    vetoes = []
    if not adequate:
        vetoes.append("underpowered")
    if pair["gain"] < design["minimum_gain"]:
        vetoes.append("gain")
    if not pair["interval"] or pair["interval"][0] <= design["lower_bound_above"]:
        vetoes.append("uncertainty")
    if any(change < -design["maximum_stratum_loss"] for change in strata):
        vetoes.append("stratum")
    if served_change < -design["maximum_served_loss"]:
        vetoes.append("service")
    if not geography:
        vetoes.append("geography")
    if not safety:
        vetoes.append("safety")
    return vetoes
