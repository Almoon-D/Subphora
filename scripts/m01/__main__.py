# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Generate the synthetic report, or replay a single local snapshot without writing files."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import tempfile
import time
import tracemalloc
import warnings
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import yaml

from subphora import __version__
from subphora.config import CONFIG_DIR, REPO_ROOT, load_settings
from tests.national_support import small_settings

from . import geography
from .fixtures import disc
from .replay import load, replay, require
from .report import panel, report
from .world import common_scale, experiment, plateau, valley

SPEC = CONFIG_DIR / "experiments/m01.yaml"
OUTPUT = REPO_ROOT / "data/m01"
COPY = REPO_ROOT / "data/m01-copy"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def specification():
    spec = yaml.safe_load(SPEC.read_bytes())
    require(__version__ == spec["runtime"])
    for key, expected in spec["defaults_sha256"].items():
        require(digest(CONFIG_DIR / f"defaults/{key}.yaml") == expected)
    return spec


def manifest(spec):
    files = [SPEC, *sorted(Path(__file__).parent.glob("*.py")), REPO_ROOT / "uv.lock"]
    return {
        "base": spec["base"],
        "version": __version__,
        "sha256": {p.name: digest(p) for p in files},
        "field_accuracy": "pending",
        "local_skill": "unmeasured",
        "decision": "No unique point. Withhold preference where the zone check fails.",
    }


@contextmanager
def measure(performance, name):
    """Memory tracked by the Python allocator, including NumPy buffers. Excludes native caches."""
    start = time.perf_counter()
    tracemalloc.start()
    try:
        yield
    finally:
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        performance[name] = {"seconds": time.perf_counter() - start, "peak_traced_bytes": peak}


def synthetic(spec, folder):
    require(not yaml.safe_load((CONFIG_DIR / "owner.yaml").read_bytes()))
    settings = small_settings()

    cases, performance, panels = {}, {}, []
    policy = spec["selection"]
    data = {
        "manifest": manifest(spec),
        "specification": spec,
        "cases": cases,
        "cache": "cold synthetic fixtures, no live services",
        "scale_comparisons": {},
        "synthetic_settings": {
            "candidate_selection": settings.parcel.candidates.model_dump(),
            "national_fixture_buffer_m": settings.national.buffer_m,
            "national_fixture_max_zoom": settings.national.tiles.max_zoom,
            "terrain_buffer_m": settings.parcel.buffer_m,
            "model": settings.model.model_dump(mode="json"),
            "palette": settings.national.tiles.layer("potential-index").model_dump(mode="json"),
        },
    }
    # Reproduce all stored jobs before evaluating an alternative on any one of them.
    snapshots = {}
    for key, national, levels in [
        ("disc", False, False),
        ("national", True, False),
        ("levels", True, True),
    ]:
        snapshots[key] = asyncio.run(
            disc(folder / key, settings, spec, national=national, levels=levels)
        )
    for key, snapshot in snapshots.items():
        case, runs, core = replay(snapshot, settings, policy)
        control = spec["disc"]
        require(case["runs"]["base"]["cells"] == control["cells"])
        require(case["runs"]["base"]["maxima"] == control["top"])
        require(list(runs["base"].picks[0]) == control["first"])
        require(list(runs["wide"].picks[0]) == control["wide_first"])
        case["sources"] = {k: v.model_dump(mode="json") for k, v in snapshot[3].sources.items()}
        legal = snapshot[1].candidates[0].legal
        case["legal_source"] = legal.source
        case["legal_date"] = legal.assessed_at.date().isoformat()
        cases[key] = case
        if key == "national":
            panels.append(
                panel("Disco con validación nacional sintética", case, runs, core, settings)
            )
    for key in ["plateau", "flat"]:
        case, runs, core = plateau(settings, spec, flat=key == "flat")
        cases[key] = case
        panels.append(
            panel("Mesetas" if key == "plateau" else "Control uniforme", case, runs, core, settings)
        )
    data["valley"] = valley(settings, spec)
    data["geography"] = asyncio.run(geography.check(folder / "boundary", settings, spec))
    world = spec["world"]
    fine, coarse = settings.parcel.resolution_m, settings.national.resolution_m
    case, runs, core = experiment(settings, spec, fine, world["development"], farm=True)
    cases["farm"] = case
    panels.insert(0, panel("Cinco parcelas y un hueco", case, runs, core, settings))
    for key, seed in [
        ("development", None),
        *((f"reserved_{i}", s) for i, s in enumerate(world["reserved_seeds"], 1)),
    ]:
        limit = world["translation_m"]
        offset = (
            world["development"]
            if seed is None
            else np.random.default_rng(seed).uniform(-limit, limit, 2)
        )
        scales = {}
        for cell in (fine, coarse):
            name = f"{key}_{cell:g}m"
            with measure(performance, name):
                case, runs, core = experiment(settings, spec, cell, offset)
            cases[name] = case
            scales[cell] = runs
        data["scale_comparisons"][key] = {
            arm: common_scale(scales[fine][arm], scales[coarse][arm], policy["area_share"])
            for arm in ("base", "scale_twi", "uniform", "permeability")
        }
    data["zone_refusal_rate"] = sum(not r["zone_pass"] for r in cases.values()) / len(cases)
    return data, performance, report(data, panels, settings)


def private(root):
    # No paths, timestamps, identifiers, per-cell values, coordinates or rasters leave this branch.
    spec = specification()
    settings = load_settings()
    snapshot = load(root, settings)
    result, _, _ = replay(snapshot, settings, spec["selection"], private=True)
    result["manifest"] = manifest(spec)
    return result


def dump(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True) + "\n"


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""uv run --locked --offline python -m scripts.m01 --local
Copia local de solo lectura en data/m01-copy/
  area.json
  data/parcels/regions/{id}.json y {id}.tif
  data/parcels/analyses/{id}.json
  data/parcels/outlines/{id}.json
  data/national/map.json y data/national/regions/*.json
  data/piezometry/piezometers.json
Conserve las fechas de modificación originales y la configuración del cálculo.
Incluye semianchos de 50 y 100 m y exclusión de proximidad del índice,
de la evidencia y de ambos.""",
    )
    parser.add_argument(
        "--local", action="store_true", help="read one trusted copy, aggregates only"
    )
    if parser.parse_args().local:
        # Even a native GDAL diagnostic can contain a private path. Silence it before opening data.
        with warnings.catch_warnings(), Path(os.devnull).open("w") as sink:
            warnings.simplefilter("ignore")
            previous = logging.root.manager.disable
            logging.disable()
            old = os.dup(2)
            try:
                os.dup2(sink.fileno(), 2)
                result = dump(private(COPY))
            except Exception:
                raise SystemExit(
                    "Repetición rechazada. Revise versión, configuración, archivos y fechas."
                ) from None
            finally:
                os.dup2(old, 2)
                os.close(old)
                logging.disable(previous)
        print(result, end="")
        return
    spec = specification()
    OUTPUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
        data, performance, html = synthetic(spec, Path(tmp))
    for name, content in [
        ("metrics.json", dump(data)),
        ("performance.json", dump(performance)),
        ("comparison.html", html),
    ]:
        (OUTPUT / name).write_text(content, encoding="utf-8")
    print("Comparación sintética en data/m01/comparison.html, metrics.json y performance.json.")
    print(
        "Precisión en campo pendiente. Repita con uv run --locked --offline python -m scripts.m01"
    )
    print(parser.format_help())


if __name__ == "__main__":
    main()
