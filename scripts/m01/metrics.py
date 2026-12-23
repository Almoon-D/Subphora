# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Offline selection and common-land comparisons. No candidate here is a recommendation."""

import math
from dataclasses import dataclass
from itertools import combinations
from statistics import median

import numpy as np
from scipy.ndimage import label
from scipy.stats import kendalltau

from subphora.geo.grid import GridWindow
from subphora.model.candidates import complete_cells, select_candidates


def top(scores, valid, share):
    """Include the entire boundary tie. A flat or empty map has no preferred subset."""
    values = scores[valid]
    empty = np.zeros_like(valid)
    if not values.size or values.min() == values.max():
        return empty, int(values.size)
    k = math.ceil(share * values.size)
    cutoff = np.partition(values, -k)[-k]
    chosen = valid & (scores >= cutoff)
    if np.array_equal(chosen, valid):
        chosen[:] = False
    return chosen, int((values == cutoff).sum())


def jaccard(a, b):
    if not a.any() or not b.any():
        return None
    return int((a & b).sum()) / int((a | b).sum())


def _untied(values):
    counts = np.unique(values, return_counts=True)[1]
    return (len(values) ** 2 - int(counts @ counts)) // 2


def reversals(a, b):
    """Exact strict reversals from tau-b and tie counts, without a quadratic matrix."""
    x, y = _untied(a), _untied(b)
    if not x or not y:
        return {"comparable": 0, "reversed": 0}
    joint = _untied(np.rec.fromarrays([a, b]))
    comparable = x + y - joint
    balance = round(kendalltau(a.astype("f8"), b.astype("f8")).statistic * math.sqrt(x * y))
    if abs(balance) > comparable or (comparable - balance) % 2:
        raise ArithmeticError("inconsistent pair counts")
    return {"comparable": comparable, "reversed": (comparable - balance) // 2}


@dataclass
class Run:
    window: GridWindow
    inside: np.ndarray
    member: np.ndarray
    index: np.ndarray
    confidence: np.ndarray
    eligible: np.ndarray
    picks: list
    chosen: np.ndarray
    tied: np.ndarray
    metrics: dict

    def position(self, pick):
        row, col = pick
        return self.window.transform @ (col + 0.5, row + 0.5)


def select(window, inside, member, index, confidence, suitability, settings, policy, arm):
    """Use production ordering, reversing traversal by reflecting both axes and mapping back."""
    opts = settings.parcel.candidates
    half = policy["half_widths_m"][int(arm.startswith("wide"))]
    index, confidence = index.astype("f4"), confidence.astype("f4")
    rounded = index.round(policy["round_digits"])
    if arm == "rounded":
        index = rounded
    complete = complete_cells(suitability, inside, opts.min_input_share)
    scored = inside & np.isfinite(index)
    confident = scored & (confidence >= opts.min_confidence)
    eligible = confident & complete
    reverse = arm.endswith("reverse")
    view = np.flip if reverse else np.asarray
    picks = select_candidates(
        view(index),
        view(confidence),
        view(inside),
        window.cell_m,
        opts.count,
        opts.min_confidence,
        opts.min_separation_m,
        view(complete),
        half,
    )
    if reverse:
        picks = [(window.height - 1 - r, window.width - 1 - c) for r, c in picks]
    chosen, at_cutoff = top(index, eligible, policy["area_share"])
    peak = float(index[eligible].max()) if eligible.any() else None
    tied = eligible & (index == peak) if eligible.any() else np.zeros_like(inside)
    components, n = label(tied)
    sizes = np.bincount(components.ravel())[1:]
    area = window.cell_m**2
    refusal = None
    if not scored.any():
        refusal = "unscored"
    elif not confident.any():
        refusal = "confidence"
    elif not eligible.any():
        refusal = "incomplete"
    elif np.array_equal(tied, eligible):
        refusal = "flat"
    elif not chosen.any():
        refusal = "cutoff covers all"
    metrics = {
        "half_width_m": half,
        "cells": int(inside.sum()),
        "scored": int(scored.sum()),
        "lost_no_index": int((inside & ~scored).sum()),
        "lost_confidence": int((scored & ~confident).sum()),
        "lost_incomplete": int((confident & ~complete).sum()),
        "eligible": int(eligible.sum()),
        "legal_unknown_m2": int(inside.sum()) * area,
        "legal_excluded_m2": 0,
        "pins": len(picks),
        "preferred_area_refusal": refusal,
        "eligible_peak_index": peak,
        "maxima": int(tied.sum()),
        "rounded_maxima": int((eligible & (rounded == rounded[eligible].max())).sum())
        if eligible.any()
        else 0,
        "mean_confidence": float(confidence[scored].mean(dtype="f8")) if scored.any() else None,
        "high": int((scored & (confidence >= settings.model.confidence.thresholds.high)).sum()),
        "tied_m2": int(tied.sum()) * area,
        "components": n,
        "component_m2": sorted((sizes * area).tolist(), reverse=True),
        "cutoff_tie_m2": at_cutoff * area,
        "chosen_m2": int(chosen.sum()) * area,
        "discarded_m2": int((inside & ~chosen).sum()) * area,
        "pin_footprint_m2": len(picks) * area,
        "unpinned_maxima_m2": (int(tied.sum()) - sum(bool(tied[p]) for p in picks)) * area,
    }
    return Run(window, inside, member, index, confidence, eligible, picks, chosen, tied, metrics)


def _align(a, b):
    """Two half-width strips per cell only for area integration across a half-cell shift."""
    if a.window == b.window:
        return a.index, b.index, a.eligible & b.eligible, a.chosen, b.chosen, 1
    w, v = a.window, b.window
    shift = round((v.west - w.west) * 2 / w.cell_m)
    if (w.crs, w.north, w.shape, w.cell_m) != (v.crs, v.north, v.shape, v.cell_m) or (
        abs(shift) != 1 or v.west - w.west != shift * w.cell_m / 2
    ):
        raise ValueError("unmatched support")

    def strip(grid, offset):
        result = grid.repeat(2, axis=1)
        if offset:
            result = np.roll(result, offset, axis=1)
            result[:, 0 if offset == 1 else -1] = 0
        return result

    return (
        strip(a.index, 0),
        strip(b.index, shift),
        strip(a.eligible, 0) & strip(b.eligible, shift),
        strip(a.chosen, 0),
        strip(b.chosen, shift),
        2,
    )


def overlap(a, b, share):
    x, y, common, left, right, parts = _align(a, b)
    # Compare membership under the original competition and after re-ranking common land.
    first, _ = top(x, common, share)
    second, _ = top(y, common, share)
    unit = a.window.cell_m**2 / parts
    return {
        "common_m2": int(common.sum()) * unit,
        "membership_m2": [int((v & common).sum()) * unit for v in (left, right)],
        "reranked_m2": [int(v.sum()) * unit for v in (first, second)],
        "membership_jaccard": jaccard(left & common, right & common),
        "common_rank_jaccard": jaccard(first, second),
    }


def changes(a, b, policy):
    paired = bool(a.picks and b.picks)
    distance = math.dist(a.position(a.picks[0]), b.position(b.picks[0])) if paired else None
    same_grid = a.window == b.window
    shared = a.eligible & b.eligible
    retained = set(a.picks) & set(b.picks) if same_grid else set()
    shared_metrics = overlap(a, b, policy["area_share"])
    return {
        **shared_metrics,
        "first_move_m": distance,
        "first_displaced_within_tie": bool(
            distance
            and same_grid
            and a.tied[b.picks[0]]
            and a.index[b.picks[0]] == b.index[b.picks[0]]
        ),
        "first_removed_by_mask": bool(not b.inside[a.picks[0]]) if same_grid and a.picks else None,
        "over_limit": distance is not None and distance > policy["max_move_m"],
        "first_member_changed": bool(a.member[a.picks[0]] != b.member[b.picks[0]])
        if paired
        else None,
        "pins_retained": len(retained),
        "first_still_eligible": bool(b.eligible[a.picks[0]]) if same_grid and a.picks else None,
        "pairs": reversals(a.index[shared], b.index[shared]) if same_grid else None,
        "changed_common_scores": int((shared & (a.index != b.index)).sum()) if same_grid else None,
        "lost_eligible_m2": int(a.eligible.sum()) * a.window.cell_m**2
        - shared_metrics["common_m2"],
        "gained_eligible_m2": int(b.eligible.sum()) * b.window.cell_m**2
        - shared_metrics["common_m2"],
    }


def compare(runs, policy, *, private=False):
    base = runs["base"]
    study = {k: v for k, v in runs.items() if k in policy["zone_arms"]}
    pairs = [
        {"arms": [k, other], **overlap(a, b, policy["area_share"])}
        for (k, a), (other, b) in combinations(study.items(), 2)
    ]
    supported = [p for p in pairs if p["common_rank_jaccard"] is not None]
    worst = min(supported, key=lambda p: p["common_rank_jaccard"], default=None)
    middle = median(p["common_rank_jaccard"] for p in supported) if supported else None
    core = base.chosen.copy()
    for run in study.values():
        _, _, _, _, projected, parts = _align(base, run)
        core &= projected.reshape(*core.shape, parts).all(axis=2)
    passes = bool(
        core.any()
        and worst
        and middle >= policy["median_jaccard"]
        and worst["common_rank_jaccard"] >= policy["worst_stratum"]
        and len(supported) == len(pairs)
    )
    comparisons = {
        name: {**run.metrics, **changes(base, run, policy)} for name, run in runs.items()
    }
    refusals = sum(not r.chosen.any() for r in study.values())
    for name, run in runs.items():
        if private:
            continue
        w = run.window
        comparisons[name]["grid"] = {
            "crs": w.crs,
            "affine": list(w.transform)[:6],
            "shape": w.shape,
            "cell_m": w.cell_m,
        }
        comparisons[name]["picks"] = run.picks
        comparisons[name]["masks_hex"] = {
            k: np.packbits(v).tobytes().hex()
            for k, v in (("inside", run.inside), ("eligible", run.eligible), ("decile", run.chosen))
        }
    moved = [k for k in study if comparisons[k]["over_limit"]]
    result = {
        "runs": comparisons,
        "pairs": pairs,
        "unsupported_pairs": len(pairs) - len(supported),
        "median": middle,
        "worst": worst,
        "core_m2": int(core.sum()) * base.window.cell_m**2,
        "zone_pass": passes,
        "unique_target": False,
        "unique_target_vetoes": {
            "movement": bool(moved),
            "tie": any(r.metrics["maxima"] > 1 for r in study.values()),
            "no_field_validation": True,
        },
        "core_discarded_m2": int((base.inside & ~core).sum()) * base.window.cell_m**2,
        "suggestion": "inspection areas" if passes else "no preference",
        "refusal_rates": {
            "current": sum(not r.picks for r in study.values()) / len(study),
            "equal_maxima": sum(
                not r.tied.any() or np.array_equal(r.tied, r.eligible) for r in study.values()
            )
            / len(study),
            "decile": refusals / len(study),
            "always_abstain": 1.0,
        },
        "over_limit_arms": moved,
        "largest_move": max(
            (v["first_move_m"] or 0 for k, v in comparisons.items() if k in study), default=0
        ),
    }
    return result, core
