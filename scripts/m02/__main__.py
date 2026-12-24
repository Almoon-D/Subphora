# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Offline m02 synthetic comparison. Print only after a complete, valid run."""

import argparse
import json
from pathlib import Path

import numpy as np
import yaml
from scripts.m01.__main__ import SPEC, digest, specification

from subphora.config import CONFIG_DIR, REPO_ROOT, load_settings
from subphora.model.validation import weighted_auc

from .maps import Maps
from .metrics import matched
from .study import run


def clustering(strips):
    # All records fall in one surveyed strip. Every strip has the same physical potential.
    effort = np.arange(strips) == 0
    score = effort.astype(float)
    return {
        "land_auc": weighted_auc(score[effort], score),
        "density_matched_auc": matched(score, effort.astype(int), effort),
    }


def experiment():
    cfg_path = CONFIG_DIR / "experiments/m02.yaml"
    cfg = yaml.safe_load(cfg_path.read_bytes())
    if digest(SPEC) != cfg["m01_sha256"] or yaml.safe_load(
        (CONFIG_DIR / "owner.yaml").read_bytes()
    ):
        raise ValueError("unrecognised contract or settings")
    spec = specification()
    maps = Maps(cfg, spec, load_settings())
    data = run(maps)
    files = [
        cfg_path,
        SPEC,
        REPO_ROOT / "uv.lock",
        *Path(__file__).parent.glob("*.py"),
        *(REPO_ROOT / "scripts/m01").glob("*.py"),
        *(REPO_ROOT / "src/subphora").rglob("*.py"),
        *(CONFIG_DIR / "defaults").glob("*.yaml"),
    ]
    data.update(
        version=cfg["version"],
        dates={
            k: cfg[k].isoformat() for k in ("edition", "development", "temporal", "closed_from")
        },
        base=cfg["base"],
        synthetic=True,
        final="closed",
        field_skill="pending",
        contract=spec["evaluation"],
        cache="no external derivatives",
        clustering=clustering(cfg["strips"]),
        sha256={str(p.relative_to(REPO_ROOT)): digest(p) for p in files},
    )
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="full aggregate diagnostics")
    args = parser.parse_args()
    data = experiment()
    result = json.dumps(data, sort_keys=True, allow_nan=False)
    if args.json:
        print(result)
        return
    budget = data["primary"]
    print("Solo simulación · validación empírica pendiente · prueba final cerrada")
    print(
        "Periodo     Escenario Dominio   m  Referencia    Captura   m01    Δ [IC 95%]       ha m01"
    )
    for row in data["results"]:
        arm = row["arms"]["challenger"]
        ref = row["arms"][row["control"]]
        point = arm["budgets"][budget]
        pair = arm["paired"]
        lo, hi = pair["interval"]
        print(
            f"{row['period']:11} {row['scenario']:9} {row['domain']:7} {row['cell_m']:3g}  "
            f"{row['control']:12} {ref['budgets'][budget]['capture']:6.1%}  "
            f"{point['capture']:6.1%} {pair['gain']:+6.1%} [{lo:+6.1%}, {hi:+6.1%}] "
            f"{point['served_ha']:5g}/{row['usable_ha']:g}"
        )


if __name__ == "__main__":
    main()
