# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Analytic controls anchored in one projected world. No request-relative mock features."""

import math
from dataclasses import replace

import numpy as np

from subphora.config.model import ModelSettings
from subphora.domain.potential import Variable as V
from subphora.geo.grid import GridWindow, buffered, window_around
from subphora.geo.raster import burn, distance_to_points
from subphora.geo.terrain import derive
from subphora.model.evaluate import Category, Quality

from .metrics import compare, jaccard, reversals, select, top
from .replay import require
from .scoring import Inputs, confidence_losses, score


def plateau(settings, spec, flat=False):
    world, policy = spec["world"], spec["selection"]
    p = world["plateau"]
    cell = settings.parcel.resolution_m
    x, y = world["origin"]
    w = GridWindow(world["crs"], cell, x, y + p["rows"] * cell, p["cols"], p["rows"])
    index = np.full(w.shape, p["low"], "f4")
    if not flat:
        index[: p["small"], : p["small"]] = index[:, p["east_start"] :] = p["high"]
    inside = np.ones(w.shape, bool)
    runs = {
        arm: select(
            w,
            inside,
            inside,
            index,
            np.full_like(index, p["confidence"]),
            {"synthetic": index},
            settings,
            policy,
            arm,
        )
        for arm in ("base", "wide", "reverse", "wide_reverse")
    }
    result, core = compare(runs, policy)
    result["source"] = "constructed index and confidence only"
    return result, runs, core


def plots(world):
    x, y = world["origin"]
    p = world["plots"]

    def box(west, south, east, north):
        return [
            (x + u, y + v)
            for u, v in [(west, south), (east, south), (east, north), (west, north), (west, south)]
        ]

    side = p["side_m"]
    shapes = [
        {"type": "Polygon", "coordinates": [box(dx, 0, dx + side, side)]} for dx in p["offsets"]
    ]
    a, b = p["hole_m"]
    shapes[0]["coordinates"].append(box(a, a, b, b)[::-1])
    return shapes


def terrain(window, settings, world, offset):
    v = world["valley"]
    cx, cy = np.add(world["origin"], v["centre_m"]) + offset
    dx = np.abs(window.west + (np.arange(window.width) + 0.5) * window.cell_m - cx)
    dy = window.north - (np.arange(window.height)[:, None] + 0.5) * window.cell_m - cy
    a, b = v["gradient"]
    dem = (v["ground_m"] + a * np.minimum(dx, v["ridge_m"] - dx) + b * dy).astype("f4")
    t = settings.national.datasets.terrain
    return dem, derive(dem, window, t.channel_area_km2, t.min_slope_deg, settings.parcel.buffer_m)


def valley(settings, spec):
    from tests.unit.test_legal import Distance, LayerAnswer, facts, finding, run

    world = spec["world"]
    v = world["valley"]
    x, y = world["origin"]
    centre = np.add(world["origin"], v["centre_m"])
    small, large = v["north_m"]
    buffer = settings.parcel.buffer_m
    samples = []
    for north, reach in [(small, buffer), (large, buffer), (small, buffer + v["extra_buffer_m"])]:
        bounds = buffered((x, y, x + v["width_m"], y + north), reach)
        w = window_around(world["crs"], settings.parcel.resolution_m, bounds)
        dem, t = terrain(w, settings, world, (0, 0))
        k = w.cell_of(*centre)
        distance = float(t.drainage_distance_m[k])
        checks = {}
        for state, features in [("empty", ()), ("unknown", None)]:
            place = facts(
                layers={"public-water-domain": LayerAnswer(features=features)},
                channel=Distance(distance, buffer, "terrain"),
            )
            legal = run(place, settings.legal)
            check = finding(legal, v["rule"])
            checks[state] = {
                "overall": legal.state,
                "finding": check.outcome,
                "source": check.source.model_dump(mode="json"),
                "disclaimer": legal.disclaimer,
            }
        samples.append(
            {
                "north_m": north,
                "buffer_m": reach,
                "ground_m": float(dem[k]),
                "slope_deg": float(t.slope_deg[k]),
                "upstream_km2": float(t.upstream_km2[k]),
                "twi": float(t.twi[k]),
                "distance_m": distance,
                "legal": checks,
            }
        )
    return samples


def fields(settings, world, cell, offset, phase=False, farm=False):
    x, y = world["origin"]
    width, height = world["rectangle_m"]
    buffer = settings.parcel.buffer_m
    bounds = (x, y, x + width, y + height)
    w = window_around(world["crs"], cell, bounds)
    full = window_around(w.crs, cell, buffered(bounds, buffer))
    if phase:
        shift = cell * world["phase_cells"]
        w, full = replace(w, west=x + shift), replace(full, west=full.west + shift)
    _, t = terrain(full, settings, world, offset)
    margin = round(buffer / cell)
    crop = np.s_[margin : margin + w.height, margin : margin + w.width]
    xs = np.broadcast_to(w.west - x + (np.arange(w.width) + 0.5) * cell, w.shape)
    ys = np.broadcast_to(height - (np.arange(w.height)[:, None] + 0.5) * cell, w.shape)
    lo, hi = world["high_band_m"]
    high = (xs - offset[0] >= lo) & (xs - offset[0] < hi)
    well = tuple(np.add(world["origin"], world["well_m"]) + offset)
    values = {
        V.PERMEABILITY_CLASS: high.astype("f4"),
        V.SLOPE_DEG: t.slope_deg[crop].copy(),
        V.DRAINAGE_DISTANCE_M: t.drainage_distance_m[crop].copy(),
        V.TWI: t.twi[crop].copy(),
        V.WATER_POINT_DISTANCE_M: distance_to_points(
            w, [well], settings.parcel.water_points_radius_m
        ),
        V.GROUNDWATER_STATUS: np.zeros(w.shape, "f4"),
        V.CLAY_PCT: np.full(w.shape, settings.model.criterion("soil").lookup.breaks[1], "f4"),
    }
    categories = {
        V.PERMEABILITY_CLASS: [Category("BAJA", "low"), Category("ALTA", "high")],
        V.GROUNDWATER_STATUS: [Category("Bueno", "good")],
    }
    quality = {c.id: Quality(1.0, 1.0) for c in settings.model.criteria}
    quality["permeability"] = Quality(
        min(
            1,
            cell
            / (
                settings.national.datasets.permeability.detail.scale_denominator
                * settings.regional.rule.metres_per_scale_unit
            ),
        ),
        1.0,
    )
    quality["soil"] = Quality(min(1, cell / settings.national.datasets.soil.detail.cell_m), 1.0)
    if farm:
        member = burn(w, [(p, i) for i, p in enumerate(plots(world), 1)], fill=0)
        if not phase:
            require(int((member > 0).sum()) == world["plots"]["cells"])
    else:
        member = np.ones(w.shape)
    return Inputs(w, member > 0, member, values, categories, quality), xs, ys


def perturb(base, x, y, world, arm):
    inside = base.inside.copy()
    values = base.values.copy()
    gates = {}
    if arm == "clip":
        inside &= x <= world["clip_east_m"]
    if arm == "overlap":
        inside &= x > world["overlap_west_m"]
    if arm == "gated":
        gates["vegetation"] = x > world["vegetation_gate_m"]
        values[V.VEGETATION_ANOMALY] = np.where(x > world["clip_east_m"], 0, np.nan)
    if arm == "missing":
        values[V.PERMEABILITY_CLASS] = np.where(
            x <= world["missing_east_m"], np.nan, values[V.PERMEABILITY_CLASS]
        )
    if arm == "complementary":
        split = np.median(y[inside])
        for v, mask in [(V.PERMEABILITY_CLASS, y > split), (V.CLAY_PCT, y <= split)]:
            values[v] = np.where(mask, values[v], np.nan)
    return replace(base, inside=inside, values=values, gates=gates)


def scaled_model(model, cell, reference):
    data = model.model_dump()
    wetness = next(c["lookup"] for c in data["criteria"] if c["id"] == "wetness")
    wetness["breaks"] = [v + math.log(cell / reference) for v in wetness["breaks"]]
    return ModelSettings.model_validate(data)


def experiment(settings, spec, cell, offset, *, farm=False):
    world, policy = spec["world"], spec["selection"]
    base, x, y = fields(settings, world, cell, offset, farm=farm)
    runs = {}
    for arm in policy["zone_arms"] + policy["diagnostics"]:
        inputs = (
            fields(settings, world, cell, offset, True, farm)[0]
            if arm == "phase"
            else perturb(base, x, y, world, arm)
        )
        runs[arm] = score(inputs, settings, policy, arm)
    scaled = scaled_model(settings.model, cell, world["twi_reference_m"])
    runs["scale_twi"] = score(base, settings, policy, "scale_twi", scaled)
    runs["scale_twi"].metrics["breaks"] = scaled.criterion("wetness").lookup.breaks
    confidence_losses(runs)
    result, core = compare(runs, policy)
    return result, runs, core


def common_scale(detail, coarse, share):
    """Compare one observation per fully served coarse footprint, never expand coarse ranks."""
    f, c = detail.window, coarse.window
    ratio = round(c.cell_m / f.cell_m)
    require(f.bounds == c.bounds and f.crs == c.crs and ratio * f.cell_m == c.cell_m)

    def blocks(grid):
        return grid.reshape(c.height, ratio, c.width, ratio)

    common = blocks(detail.eligible).all(axis=(1, 3)) & coarse.eligible
    means = blocks(detail.index.astype("f8")).mean(axis=(1, 3))
    a, _ = top(means, common, share)
    b, _ = top(coarse.index, common, share)
    return {
        "footprints": int(common.sum()),
        "lost": int(common.size - common.sum()),
        "common_m2": int(common.sum()) * c.cell_m**2,
        "jaccard": jaccard(a, b),
        "pairs": reversals(means[common], coarse.index[common]),
    }
