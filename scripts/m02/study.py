# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Synthetic development and later-period testing. The real final geography has no reader."""

from collections import Counter, defaultdict
from functools import cache

import numpy as np

from .cohort import audit, cohort, distinct, split
from .maps import Maps
from .metrics import capture, discrimination, matched, paired, power_floor, verdict


def fold_groups(farms, block_m, design):
    """Split only after linkage. Refuse a design with missing or shared blocks."""
    blocks = {}
    for farm, sites in farms.items():
        keys = {s.block(block_m) for s in sites}
        if len(keys) != 1 or next(iter(keys)) in blocks:
            raise ValueError("unresolved farm and block overlap")
        blocks[next(iter(keys))] = farm
    if len(blocks) < design["folds"]:
        raise ValueError("missing blocks")
    rng = np.random.default_rng(design["seed"])
    order = rng.permutation(sorted(blocks.values())).tolist()
    return [order[i :: design["folds"]] for i in range(design["folds"])]


def farm_sample(maps, cell, origin, sites, train, skill, design):
    grid = maps.templates[cell, False][0]
    usable = grid.inside
    flow = Counter(sites=len(sites), outside_screen=0, dry=0, low=0)
    counts = {k: np.zeros(grid.window.shape, dtype=int) for k in ("positive", "dry", "low")}
    for s in sites:
        k = maps.position(s, origin, cell)
        if not maps.supported(s, origin):
            flow["imprecise"] += 1
        elif not usable[k]:
            flow["outside_screen"] += 1
        elif s.outcome == "zero":
            flow["unknown_yield"] += 1
        else:
            counts[s.outcome][k] += 1
            flow[s.outcome] += 1
    if not flow["positive"]:
        raise ValueError("no eligible positives")
    # Translate training points into the m01 frame. Farther points cannot change a capped pixel.
    width, height = maps.spec["world"]["rectangle_m"]
    reach = maps.reach
    nearby = tuple(
        (x, y)
        for s in train
        for x, y in [tuple(np.subtract(s.xy, origin))]
        if -reach <= x <= width + reach and -reach <= y <= height + reach
    )
    ranks, density, checks = maps.ranks(cell, nearby, skill)
    positives = counts["positive"][usable]
    result = {}
    for arm, grid_scores in ranks.items():
        scores = grid_scores[usable]
        result[arm] = {
            "budgets": {b: capture(scores, positives, b) for b in design["budgets"]},
            "density": matched(scores, positives, density[usable]),
            "land": discrimination(scores, positives, np.ones_like(positives)),
            **{k: discrimination(scores, positives, counts[k][usable]) for k in ("dry", "low")},
        }
    return flow, result, checks


def summarize(samples, maps, cell, control):
    design = maps.spec["evaluation"]
    primary = maps.spec["selection"]["area_share"]
    total = sum((s[0] for s in samples.values()), Counter())
    n = total["positive"]
    area = cell**2 / 10000
    usable = int(maps.templates[cell, False][0].inside.sum()) * len(samples)
    arms = {}
    for name in next(iter(samples.values()))[1]:
        budgets = {}
        for share in design["budgets"]:
            totals = Counter()
            for _, results, _ in samples.values():
                totals.update(results[name]["budgets"][share])
            rate = totals["hits"] / n
            budgets[share] = {
                "capture": rate,
                "lift": rate / share,
                "best": totals["best"] / n,
                "worst": totals["worst"] / n,
                "tied_ha": totals["tied"] * area,
                "served_ha": totals["served"] * area,
                "unserved_positive": totals["unserved"],
            }
        auc = {}
        for kind in ("land", "density", "dry", "low"):
            values = [r[name][kind] for _, r, _ in samples.values() if r[name][kind] is not None]
            auc[kind] = {"farms": len(values), "mean": float(np.mean(values)) if values else None}
        arms[name] = {"budgets": budgets, "within_farm_auc": auc}

    def metric(name, key):
        return arms[name]["budgets"][primary][key]

    if control is None:
        # Tie order follows the frozen control list. Only development may select.
        control = max(("uniform", "permeability", "nearest"), key=lambda k: metric(k, "capture"))

    def hits(results, arm):
        return results[arm]["budgets"][primary]["hits"]

    for name in arms:
        blocks = {
            block: (flow["positive"], hits(results, name), hits(results, control))
            for block, (flow, results, _) in samples.items()
        }
        arms[name]["paired"] = paired(blocks, design, maps.settings.validation.bootstrap.samples)
    pair = arms["challenger"]["paired"]
    cfg = maps.cfg
    minimum = maps.settings.validation.minimum
    floor = power_floor(design, cfg["power"])
    viable = (
        n >= minimum.productive
        and len(samples) >= minimum.blocks
        and pair["effective_blocks"] >= cfg["min_effective_blocks"]
    )
    change = (metric("challenger", "served_ha") - metric(control, "served_ha")) / (usable * area)
    return {
        "arms": arms,
        "control": control,
        "sites": total,
        "blocks": len(samples),
        "farms": len(samples),
        "usable_ha": usable * area,
        "positive_per_ha": n / (usable * area),
        "surveys_per_farm": Counter(
            f["sites"] - f["imprecise"] - f["outside_screen"] for f, _, _ in samples.values()
        ),
        "survey_per_ha": (total["sites"] - total["imprecise"] - total["outside_screen"])
        / (usable * area),
        "served_change": change,
        "viable": viable,
        "planning_floor": floor,
        "adequate": viable and pair["effective_blocks"] >= floor,
        "abstaining_farms": sum(not checks["stable"] for _, _, checks in samples.values()),
        "saturated_farms": sum(checks["saturated"] for _, _, checks in samples.values()),
    }


def scale_gain(fine, coarse, maps):
    """Same farms and precise sites, native ranks on matching whole footprints."""
    if fine.keys() != coarse.keys() or any(fine[b][0] != coarse[b][0] for b in fine):
        raise ValueError("mismatched support")
    primary = maps.spec["selection"]["area_share"]

    def hits(sample, arm):
        return sample[1][arm]["budgets"][primary]["hits"]

    return {
        arm: paired(
            {b: (fine[b][0]["positive"], hits(fine[b], arm), hits(coarse[b], arm)) for b in fine},
            maps.spec["evaluation"],
            maps.settings.validation.bootstrap.samples,
        )
        for arm in next(iter(fine.values()))[1]
    }


def evaluate_folds(maps, origins, sites, pool, domain, period, buffer, cell, fit):
    cfg = maps.cfg
    design = maps.spec["evaluation"]
    size = design["block_m"]
    farms = defaultdict(list)
    for s in sites:
        if s.farm in origins and origins[s.farm][:2] == (domain, period):
            farms[s.farm].append(s)
    if len(farms) != cfg["blocks_per_domain_period"]:
        raise ValueError("missing farms")
    groups = fold_groups(farms, size, design)
    samples, folds = {}, []
    for group in groups:
        held = [s for farm in group for s in farms[farm]]
        train, lost = split(pool, held, cfg[period], size, buffer)
        history = tuple(s for s in train if s.farm in origins)
        audit(train, held, cfg[period], size, [s.key for s in history])
        validation = fit(domain, history, cfg[period])
        diagnostics = []
        for farm in group:
            origin = origins[farm][2]
            block = farms[farm][0].block(size)
            samples[block] = farm_sample(
                maps, cell, origin, farms[farm], train, validation["skill"], design
            )
            diagnostics.append(samples[block][2])
        folds.append(
            {
                "training": len(train),
                "removed": lost,
                "validation": validation,
                "screens": diagnostics,
            }
        )
    return samples, folds


def run(maps: Maps):
    cfg, spec = maps.cfg, maps.spec
    design = spec["evaluation"]
    origins, raw = cohort(cfg, spec)
    sites, flow = distinct(raw)
    size = design["block_m"]
    if not cfg["edition"] < cfg["development"] < cfg["temporal"] < cfg["closed_from"]:
        raise ValueError("invalid chronology")
    occupied = {}
    for s in sites:
        if s.farm not in origins and s.observed != cfg["edition"]:
            raise ValueError("wrong inventory edition")
        if s.observed >= cfg["closed_from"]:
            raise ValueError("closed period")
        if s.farm in origins:
            _, period, _ = origins[s.farm]
            if s.observed != cfg[period] or occupied.setdefault(s.block(size), s.farm) != s.farm:
                raise ValueError("mixed test groups")
    output = {
        "flow": flow,
        "legacy": {},
        "results": [],
        "grids": maps.manifest,
        "reach_m": maps.reach,
        "common_scale": [],
        "primary": spec["selection"]["area_share"],
    }
    # Remove uncertain locations from every training product, even at the coarser scale.
    pool = [
        s
        for s in sites
        if (
            maps.supported(s, origins[s.farm][2])
            if s.farm in origins
            else s.precision <= maps.fine / 2
        )
    ]
    flow["imprecise"] = len(sites) - len(pool)
    earlier = [s for s in raw if s.observed == cfg["development"]]
    for domain in cfg["domains"]:
        output["legacy"][domain] = maps.validate(domain, origins, earlier, cfg["temporal"])

    @cache
    def fit(domain, training, cutoff):
        return maps.validate(domain, origins, training, cutoff)

    controls = {}
    for period in ("development", "temporal"):
        for scenario, buffer in (("inventory", 0), ("transfer", maps.reach)):
            fine = {}
            for cell in (maps.fine, maps.coarse):
                rows = []
                for domain in cfg["domains"]:
                    samples, folds = evaluate_folds(
                        maps, origins, sites, pool, domain, period, buffer, cell, fit
                    )
                    if cell == maps.fine:
                        fine[domain] = samples
                    else:
                        output["common_scale"].append(
                            {
                                "domain": domain,
                                "period": period,
                                "scenario": scenario,
                                "fine_minus_coarse": scale_gain(fine[domain], samples, maps),
                            }
                        )
                    key = (domain, scenario, cell)
                    control = None if period == "development" else controls[key]
                    row = summarize(samples, maps, cell, control)
                    if period == "development":
                        controls[key] = row["control"]
                    row.update(
                        domain=domain, period=period, scenario=scenario, cell_m=cell, folds=folds
                    )
                    rows.append(row)
                strata = [r["arms"]["challenger"]["paired"]["gain"] for r in rows if r["viable"]]
                for row in rows:
                    row["vetoes"] = verdict(
                        design,
                        row["arms"]["challenger"]["paired"],
                        row["served_change"],
                        strata,
                        adequate=row["adequate"],
                        geography=False,
                        safety=True,
                    )
                    row["verdict"] = "field skill pending"
                output["results"].extend(rows)
    return output
