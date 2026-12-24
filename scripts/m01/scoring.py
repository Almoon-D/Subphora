# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Apply the frozen perturbations to raw grids, leaving the installed model untouched."""

from dataclasses import asdict, dataclass, field

import numpy as np

from subphora.config.model import ModelSettings
from subphora.domain.potential import Variable as V
from subphora.geo.grid import GridWindow
from subphora.model.candidates import area_means
from subphora.model.evaluate import InputGrids, evaluate

from .metrics import select


@dataclass
class Inputs:
    window: GridWindow
    inside: np.ndarray
    member: np.ndarray
    values: dict
    categories: dict
    quality: dict
    gates: dict = field(default_factory=dict)
    skill: np.ndarray | None = None

    def evaluate(self, model, arm):
        values = self.values.copy()
        evidence = values[V.WATER_POINT_DISTANCE_M]
        if arm in {"no_score", "neither", "wide_neither"}:
            del values[V.WATER_POINT_DISTANCE_M]
        if arm in {"no_evidence", "neither", "wide_neither"}:
            evidence = np.full_like(evidence, np.nan)
        return evaluate(
            model,
            InputGrids(values, self.categories),
            self.quality,
            evidence,
            self.skill,
            self.gates,
        )


def weights(model, arm, policy):
    if arm not in {"lighter", "heavier", "reduced_dem"}:
        return model
    if arm == "reduced_dem":
        factor, names = policy["dem_factor"], {"slope", "wetness", "drainage"}
    else:
        factor = policy["permeability_factors"][int(arm == "heavier")]
        names = {"permeability"}
    data = model.model_dump()
    for c in data["criteria"]:
        if c["id"] in names:
            c["weight"] *= factor
    total = sum(c["weight"] for c in data["criteria"] if c["admission"] == "always")
    for c in data["criteria"]:
        c["weight"] /= total
    return ModelSettings.model_validate(data)


def score(inputs, settings, policy, arm, model=None):
    model = weights(model or settings.model, arm, policy)
    result = inputs.evaluate(model, arm)
    index = result.index
    if arm == "uniform":
        index = np.where(np.isfinite(index), 1.0, np.nan)
    if arm == "permeability":
        index = result.suitability["permeability"]
    run = select(
        inputs.window,
        inputs.inside,
        inputs.member,
        index,
        result.confidence,
        result.suitability,
        settings,
        policy,
        arm,
    )
    # References use the same eligibility screen. Do not assign them an invented confidence.
    means = area_means(model, result, inputs.inside)
    missing = {}
    for c in model.criteria:
        active = inputs.inside.copy()
        if c.gated:
            active &= inputs.gates.get(c.id, False)
        present = np.isfinite(result.suitability[c.id]) if c.id in result.suitability else False
        missing[c.id] = {
            "inapplicable": int((inputs.inside & ~active).sum()),
            "missing": int((active & np.logical_not(present)).sum()),
        }
    run.metrics.update(
        {
            "ranking": arm if arm in {"permeability", "uniform", "rounded"} else "index",
            "model_means": asdict(means),
            "missing": missing,
            "weights": {c.id: c.weight for c in model.criteria},
            "local_skill_measured": False,
            "high_without_local_skill": run.metrics["high"],
            "confidence_increases_vs_base": None,
        }
    )
    return run


def confidence_losses(runs):
    base = runs["base"]
    for key in ("missing", "no_score", "neither", "no_evidence"):
        if key in runs:
            r = runs[key]
            common = base.inside & r.inside
            r.metrics["confidence_increases_vs_base"] = int(
                (common & (r.confidence > base.confidence)).sum()
            )
