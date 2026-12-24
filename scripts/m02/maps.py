# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Apply the m01 screen and all its stability arms to translated artificial farms."""

from dataclasses import replace
from datetime import UTC, datetime, time
from functools import cache
from hashlib import sha256

import numpy as np
from scripts.m01.metrics import compare
from scripts.m01.scoring import score
from scripts.m01.world import fields, perturb

from subphora.domain.potential import Variable as V
from subphora.geo.raster import distance_to_points
from subphora.model.validation import Labelled, skill_of, validate_domain


def mask_hash(mask):
    return sha256(np.packbits(mask).tobytes()).hexdigest()


def screen(x, y, cfg, coarse):
    def pixel(point):
        return (x // coarse == point[0] // coarse) & (y // coarse == point[1] // coarse)

    excluded, unknown = pixel(cfg["excluded_xy"]), pixel(cfg["unknown_xy"])
    if (excluded & unknown).any() or not (~(excluded | unknown)).any():
        raise ValueError("invalid or empty legal screen")
    return excluded, unknown


def checked_inputs(inputs, neighbours, skill, reach):
    """Only analytic non-inventory fields may pass through to the fold."""
    if (
        inputs.skill is not None
        or inputs.gates
        or set(inputs.values)
        != {
            V.PERMEABILITY_CLASS,
            V.SLOPE_DEG,
            V.TWI,
            V.DRAINAGE_DISTANCE_M,
            V.GROUNDWATER_STATUS,
            V.CLAY_PCT,
            V.WATER_POINT_DISTANCE_M,
        }
    ):
        raise ValueError("opaque derivative")
    distance = distance_to_points(inputs.window, neighbours, reach)
    return replace(
        inputs,
        values={**inputs.values, V.WATER_POINT_DISTANCE_M: distance},
        skill=None if skill is None else np.full(inputs.window.shape, skill, "f4"),
    )


class Maps:
    """Reuse identical analytic features. No external files, production jobs or private layers."""

    def __init__(self, cfg, spec, settings):
        self.cfg, self.spec, self.settings = cfg, spec, settings
        self.fine = settings.parcel.resolution_m
        self.coarse = settings.national.resolution_m
        self.reach = settings.parcel.water_points_radius_m
        self.templates, self.manifest = {}, {}
        world, policy = spec["world"], spec["selection"]
        masks = []
        for cell in (self.fine, self.coarse):
            for phase in (False, True):
                inputs, x, y = fields(settings, world, cell, world["development"], phase)
                excluded, unknown = screen(x, y, cfg, self.coarse)
                self.templates[cell, phase] = (replace(inputs, inside=~(excluded | unknown)), x, y)
                if phase:
                    continue
                base = score(inputs, settings, policy, "base")
                if mask_hash(base.eligible) != cfg["eligible_sha256"][cell]:
                    raise ValueError("m01 mask mismatch")
                w = inputs.window
                self.manifest[int(cell)] = {
                    "shape": w.shape,
                    "crs": w.crs,
                    "affine": list(w.transform)[:6],
                    "eligible": mask_hash(base.eligible),
                    "excluded": mask_hash(excluded),
                    "unknown": mask_hash(unknown),
                    "cells": x.size,
                    "excluded_cells": int(excluded.sum()),
                    "unknown_cells": int(unknown.sum()),
                    "quality": {k: (q.resolution, q.age) for k, q in inputs.quality.items()},
                    "missing": base.metrics["missing"],
                }
                masks.append(~(excluded | unknown))
        ratio = int(self.coarse / self.fine)
        if not np.array_equal(masks[0], masks[1].repeat(ratio, 0).repeat(ratio, 1)):
            raise ValueError("incomplete common footprints")
        # No proximity or skill in the domain validation index.
        coarse = self.templates[self.coarse, False][0]
        self.reference = coarse.evaluate(settings.model, "neither").index
        self.ranks = cache(self._ranks)

    def validate(self, domain, origins, sites, cutoff):
        """Decision 0030 on the artificial 100 m domain, separate from area capture."""
        config = self.settings.validation
        _, x, y = self.templates[self.coarse, False]
        farms = {s.farm for s in sites if s.farm in origins and origins[s.farm][0] == domain}
        positives, coords, background, centres = [], [], [], []
        for farm in sorted(farms):
            origin = origins[farm][2]
            for s in sites:
                if s.farm == farm and s.outcome == "positive" and s.precision <= self.coarse / 2:
                    k = self.position(s, origin, self.coarse)
                    positives.append(self.reference[k])
                    coords.append(s.xy)
            background.extend(self.reference.ravel())
            centres.extend(zip((x + origin[0]).ravel(), (y + origin[1]).ravel(), strict=True))
        rng = np.random.default_rng(config.seed)
        if len(centres) > config.background_per_domain:
            sample = rng.choice(len(centres), config.background_per_domain, replace=False)
            centres = [centres[i] for i in sample]
            background = [background[i] for i in sample]
        result = validate_domain(
            domain,
            domain,
            Labelled.of(positives, coords, config.block_m),
            Labelled.of([], [], config.block_m),
            Labelled.of(background, centres, config.block_m),
            config,
            datetime.combine(cutoff, time.min, UTC),
            rng,
        )
        return {
            "productive_rows": result.productive,
            "blocks": result.blocks,
            "background": result.background,
            "dry": result.dry,
            "auc": result.auc.model_dump() if result.auc else None,
            "skill": skill_of(result, self.settings.model.confidence),
        }

    def position(self, site, origin, cell):
        window = self.templates[cell, False][0].window
        x, y = np.subtract(site.xy, origin)
        k = window.cell_of(window.west + x, window.bounds[1] + y)
        if k is None:
            raise ValueError("outside farm")
        return k

    def supported(self, site, origin):
        # Both maps must place the whole uncertainty box in one cell.
        for cell in (self.fine, self.coarse):
            self.position(site, origin, cell)
            offsets = np.remainder(np.subtract(site.xy, origin), cell)
            if np.minimum(offsets, cell - offsets).min() < site.precision:
                return False
        return True

    def _ranks(self, cell, offsets, skill):
        policy, world = self.spec["selection"], self.spec["world"]
        points = [tuple(np.add(world["origin"], p)) for p in offsets]
        prepared = {}
        for phase in (False, True):
            template, x, y = self.templates[cell, phase]
            prepared[phase] = checked_inputs(template, points, skill, self.reach), x, y
        runs = {}
        for arm in [*policy["zone_arms"], "permeability", "uniform"]:
            inputs, x, y = prepared[arm == "phase"]
            runs[arm] = score(perturb(inputs, x, y, world, arm), self.settings, policy, arm)
        result, _ = compare(runs, policy, private=True)
        base = runs["base"]
        ranks = {
            k: np.where(runs[k].eligible, runs[k].index, np.nan)
            for k in ("uniform", "permeability", "base", "neither", "reduced_dem")
        }
        distance = prepared[False][0].values[V.WATER_POINT_DISTANCE_M]
        ranks["nearest"] = np.where(base.eligible, -distance, np.nan)
        ranks["challenger"] = np.where(result["zone_pass"], ranks["base"], np.nan)
        density = np.zeros(base.inside.shape, dtype=int)
        for point in points:
            density += (
                distance_to_points(base.window, [point], self.reach) <= self.cfg["density_radius_m"]
            )
        return (
            ranks,
            density,
            {
                "stable": result["zone_pass"],
                "eligible": mask_hash(base.eligible),
                "lost_incomplete": base.metrics["lost_incomplete"],
                "lost_confidence": base.metrics["lost_confidence"],
                "lost_no_index": base.metrics["lost_no_index"],
                "saturated": bool((distance[base.inside] >= self.reach).all()),
                "confidence": base.metrics["mean_confidence"],
                "median": result["median"],
                "worst": result["worst"]["common_rank_jaccard"] if result["worst"] else None,
            },
        )
