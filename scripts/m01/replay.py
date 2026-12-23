# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Replay one trusted, read-only snapshot. Keep paths, coordinates and all IDs in memory."""

from collections import Counter
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import rasterio

from subphora.domain.aoi import AreaOfInterest
from subphora.domain.potential import RESULTS
from subphora.domain.potential import Variable as V
from subphora.geo.grid import GridWindow, transform_bounds
from subphora.geo.raster import burn
from subphora.model.candidates import complete_cells
from subphora.model.depth import depth_at, drilling_cost
from subphora.model.evaluate import Category, Quality
from subphora.services.national_compute import _overlaps
from subphora.services.parcel import ParcelMapService, _rank
from subphora.services.parcel_compute import _candidates, _crop, _quality, _summary
from subphora.services.piezometry import piezometer_points
from subphora.services.validation import admitted_grids, domain_validations, skill_grid
from subphora.store.national import RegionManifest, read_bands, read_map, region_tif
from subphora.store.parcels import read_analysis, read_outline
from subphora.store.piezometry import read_piezometry

from .metrics import compare
from .scoring import Inputs, confidence_losses, score


def require(condition):
    if not condition:
        raise ValueError("snapshot mismatch")


def national_validations(root, plan, settings, built_at):
    """Match overlapping editions and the production tie-break without reading national TIFFs."""
    folder = settings.national.build.output_path(root)
    national = read_map(folder)
    require(national and national.rendered_at <= built_at)
    bbox = transform_bounds(plan.area_bounds, plan.window.crs, "EPSG:4326")
    best = {}
    for item in sorted(national.regions, key=lambda x: x.region_id):
        if not _overlaps(item.bbox, bbox):
            continue
        path = folder / "regions" / f"{item.region_id}.json"
        require(path.parent == folder / "regions")
        m = RegionManifest.model_validate_json(path.read_bytes())
        require(m.model == settings.model and m.cell_m == settings.national.resolution_m)
        require(m.built_at <= national.rendered_at and m.grid != "parcel")
        require(all(getattr(m, k) == v for k, v in item))
        for val in m.validation:
            if val.domain not in best or _rank(val) > _rank(best[val.domain]):
                best[val.domain] = val
    require(best)
    return best


def load(root, settings, *, national=True, levels=True):
    """Use production geometry and job fingerprint, including original file mtimes."""
    area = AreaOfInterest.model_validate_json((root / "area.json").read_bytes())
    for path in (
        settings.parcel.jobs.output_path(root),
        settings.national.build.output_path(root),
        settings.piezometry.output_path(root),
    ):
        require(path.resolve().is_relative_to(root.resolve()))
    service = ParcelMapService(Mock(), settings, Mock(), root, Mock(), Mock())
    plan = service.plan(area)
    (path,) = (service.root / "regions").glob("*.json")
    m = RegionManifest.model_validate_json(path.read_bytes())
    require(path.stem == m.region_id == plan.area_id and m.grid == "parcel")
    require(
        m.crs == plan.window.crs and m.cell_m == plan.window.cell_m and m.model == settings.model
    )
    a = read_analysis(service.root, m.region_id)
    outline = read_outline(service.root, m.region_id)
    require(a and a.id == m.region_id and a.built_at == m.built_at and outline == plan.area)
    require(a.crs == m.crs and a.cell_m == m.cell_m and a.area_m2 == plan.area_m2)
    w = GridWindow(m.crs, m.cell_m, m.west, m.north, m.width, m.height)
    inside_full = burn(plan.window, [(p, 1.0) for p in outline], fill=0.0) == 1

    cropped, view = _crop(plan.window, inside_full)
    require(cropped == w)
    inside = inside_full[view]
    members = burn(w, [(p, i) for i, p in enumerate(outline, 1)], fill=0)
    require(np.array_equal(inside, members > 0))
    tif = region_tif(service.root, m.region_id)
    with rasterio.open(tif) as src:
        require(src.descriptions == tuple(v.value for v in m.bands))
    bands, transform, crs = read_bands(tif, [v.value for v in m.bands])
    require(transform == w.transform and crs == w.crs)
    require(
        m.distance_caps
        == {
            V.DRAINAGE_DISTANCE_M: settings.parcel.buffer_m,
            V.WATER_POINT_DISTANCE_M: settings.parcel.water_points_radius_m,
            V.PAST_WATER_DISTANCE_M: settings.parcel.past_water.radius_m,
        }
    )
    require(all(g.shape == w.shape and np.isnan(g[~inside]).all() for g in bands.values()))
    grids = {v: bands[v.value] for v in m.bands}
    cat = {v: [Category(c.cls, c.label) for c in items] for v, items in m.categories.items()}
    quality = {k: Quality(q.resolution, q.age) for k, q in m.quality.items()}
    found = national_validations(root, plan, settings, m.built_at) if national else {}
    bodies = cat[V.GROUNDWATER_BODY]
    require(domain_validations(bodies, found) == m.validation)
    validations = {v.domain: v for v in m.validation}
    args = grids[V.GROUNDWATER_BODY], bodies, validations, m.model
    inputs = Inputs(
        w,
        inside,
        members,
        {k: v for k, v in grids.items() if k not in RESULTS},
        cat,
        quality,
        admitted_grids(*args),
        skill_grid(*args),
    )
    e = inputs.evaluate(m.model, "base")
    for var, expected in (
        (V.INDEX, e.index),
        (V.CONFIDENCE, e.confidence),
        (V.SKILL, np.where(np.isnan(e.index), np.nan, inputs.skill)),
    ):
        require(np.array_equal(grids[var], expected.astype("f4"), equal_nan=True))
    dataset = read_piezometry(settings.piezometry.output_path(root))
    require((dataset is not None) == levels)
    if dataset:
        require(all(s.imported_at <= m.built_at for s in dataset.sources))
    spec = SimpleNamespace(
        model=m.model,
        window=w,
        national=settings.national,
        metres_per_scale_unit=settings.regional.rule.metres_per_scale_unit,
        sources=a.sources,
        parcel=settings.parcel,
        piezometry=settings.piezometry,
        drilling=settings.drilling,
        legal=settings.legal.texts,
        built_at=m.built_at,
        piezometers=piezometer_points(
            dataset, w.crs, plan.area_bounds, settings.piezometry.water_table.max_distance_m
        )
        if dataset
        else [],
        levels=dataset.source_map() if dataset else None,
    )
    require(_quality(spec) == quality)
    require(_summary(spec, e, inside, m.sources, grids, bodies, validations) == a.summary)

    complete = complete_cells(e.suitability, inside, settings.parcel.candidates.min_input_share)
    candidates, reason = _candidates(spec, w, grids, inside, complete, cat, quality, validations)
    require(reason == a.no_candidates and len(candidates) == len(a.candidates))
    for fresh, saved in zip(candidates, a.candidates, strict=True):
        # Legal evidence was collected separately, never request it again.
        require(fresh.model_copy(update={"legal": saved.legal}) == saved)
    return inputs, a, spec, m


def consequences(run, inputs, a, spec):
    """Only use stored legal assessments at their exact cells. Recompute cost from levels."""

    if not run.picks:
        return {"depth": None, "cost_change_eur": None, "legal_changed": None}
    p = run.picks[0]
    x, y = run.position(p)

    def category(v):
        value = inputs.values[v][p]
        return inputs.categories[v][int(value)] if np.isfinite(value) and value >= 0 else None

    body, rock = category(V.GROUNDWATER_BODY), category(V.PERMEABILITY_CLASS)
    d = depth_at(
        x,
        y,
        float(inputs.values[V.ELEVATION_M][p]),
        (body.cls, body.label) if body else None,
        spec.piezometers,
        spec.piezometry.water_table,
        bool(rock and spec.piezometry.is_karst(rock.label)),
        spec.levels,
    )
    cost = drilling_cost(d, spec.drilling)
    old = a.candidates[0] if a.candidates else None
    saved = next((c for c in a.candidates if (c.local.x, c.local.y) == (x, y)), None)
    return {
        "depth": d.reason or d.state,
        "cost_change_eur": [str(cost.low - old.cost.low), str(cost.high - old.cost.high)]
        if cost and old and old.cost
        else None,
        "legal_changed": saved.legal.state != old.legal.state if saved and old else None,
    }


def replay(snapshot, settings, policy, *, private=False):
    inputs, a, spec, _ = snapshot
    require(settings.parcel.candidates.neighbourhood_m == policy["half_widths_m"][0])
    runs = {}
    for arm in policy["replay_arms"]:
        run = score(inputs, settings, policy, arm)
        if arm == "base":
            require(
                run.picks == [inputs.window.cell_of(c.local.x, c.local.y) for c in a.candidates]
            )
        run.metrics.update(consequences(run, inputs, a, spec))
        runs[arm] = run
    confidence_losses(runs)
    result, core = compare(runs, policy, private=private)
    result.update(
        {
            "replay": "matched",
            "depth_states": dict(Counter(c.depth.reason or c.depth.state for c in a.candidates)),
            "legal_states": dict(Counter(c.legal.state for c in a.candidates)),
            "summary_missing": {m.criterion: m.reason for m in a.summary.missing},
            "validation": [
                {
                    "productive": v.productive,
                    "dry": v.dry,
                    "blocks": v.blocks,
                    "background": v.background,
                    "state": v.state,
                    "auc": v.auc.model_dump() if v.auc else None,
                }
                for v in a.summary.validation
            ],
        }
    )
    return result, runs, core
