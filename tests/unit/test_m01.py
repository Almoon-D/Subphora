# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Known answers for the offline comparison, including the inherited overlap failure."""

import asyncio
import json
import os
from dataclasses import replace
from itertools import combinations

import numpy as np
import pytest
import rasterio
from scripts.m01 import __main__ as trial
from scripts.m01.fixtures import disc
from scripts.m01.geography import check
from scripts.m01.metrics import jaccard, reversals, top
from scripts.m01.replay import load
from scripts.m01.world import common_scale, experiment, plateau, valley

from subphora.config import load_settings
from tests.national_support import small_settings


@pytest.fixture(scope="module")
def spec():
    return trial.specification()


@pytest.fixture(scope="module")
def settings():
    return small_settings()


def test_plateau_never_interprets_a_stable_tie_as_a_unique_target(settings, spec):
    result, runs, core = plateau(settings, spec)
    assert runs["base"].picks[0] == (10, 10)
    assert runs["wide"].picks[0] == (20, 120)
    assert result["runs"]["wide"]["first_move_m"] == pytest.approx(552.27, abs=0.01)
    assert result["runs"]["wide"]["common_rank_jaccard"] == 1
    assert result["runs"]["base"]["component_m2"] == [42025, 11025]
    assert core.sum() == 2122
    assert result["zone_pass"]
    assert not result["unique_target"]
    flat, runs, core = plateau(settings, spec, flat=True)
    assert flat["median"] is None
    assert flat["unsupported_pairs"] == len(flat["pairs"])
    assert flat["suggestion"] == "no preference"
    assert not core.any()
    assert len(runs["base"].picks) == 5
    assert not runs["base"].chosen.any()


def test_empty_cutoff_ties_and_reversals():
    a = np.array([4, 3, 3, 2, 1], dtype="f4")
    b = np.array([1, 1, 3, 4, 2], dtype="f4")
    selected, ties = top(a, np.ones(5, bool), 0.4)
    assert ties == 2
    assert selected.tolist() == [True, True, True, False, False]
    assert jaccard(selected, np.zeros(5, bool)) is None
    diff = [(a[i] - a[j]) * (b[i] - b[j]) for i, j in combinations(range(len(a)), 2)]
    assert reversals(a, b) == {
        "comparable": np.count_nonzero(diff),
        "reversed": sum(x < 0 for x in diff),
    }
    many = np.tile(a, 4800)
    assert reversals(many, many)["reversed"] == 0
    assert reversals(many, -many)["reversed"] == reversals(many, many)["comparable"]


def test_farm_contours_competitors_and_applicability(settings, spec):
    result, runs, core = experiment(settings, spec, 5, [0, 0], farm=True)
    assert result["runs"]["base"]["cells"] == 1936
    bits = bytes.fromhex(result["runs"]["base"]["masks_hex"]["eligible"])
    recovered = np.unpackbits(np.frombuffer(bits, dtype="u1"), count=runs["base"].eligible.size)
    np.testing.assert_array_equal(recovered, runs["base"].eligible.ravel())
    assert result["runs"]["base"]["common_m2"] == 48400
    assert not runs["base"].inside[-10, 10]
    assert result["runs"]["overlap"]["first_member_changed"]
    assert result["runs"]["overlap"]["changed_common_scores"] == 0
    assert result["runs"]["overlap"]["common_rank_jaccard"] == 1
    assert result["runs"]["overlap"]["membership_jaccard"] is None
    assert result["runs"]["phase"]["common_m2"] == 47550
    assert not core.any()
    assert not result["zone_pass"]
    assert result["runs"]["complementary"]["preferred_area_refusal"] == "incomplete"
    assert result["runs"]["missing"]["lost_incomplete"] == 736
    gated = result["runs"]["gated"]["missing"]["vegetation"]
    assert gated["inapplicable"] > 0
    assert gated["missing"] > 0
    for arm in result["runs"].values():
        assert arm["cells"] * 25 == arm["chosen_m2"] + arm["discarded_m2"]


def test_scale_support_is_never_upsampled(settings, spec):
    fine, detail, _ = experiment(settings, spec, 5, [0, 0])
    coarse, regions, _ = experiment(settings, spec, 100, [0, 0])
    assert fine["zone_pass"]
    assert not coarse["zone_pass"]
    assert coarse["runs"]["base"]["high_without_local_skill"] == 60
    assert coarse["worst"]["common_rank_jaccard"] == pytest.approx(0.4)
    assert common_scale(detail["base"], regions["base"], 0.1)["footprints"] == 60
    assert common_scale(detail["uniform"], regions["uniform"], 0.1)["jaccard"] is None
    detail["base"].eligible[0, 0] = False
    assert common_scale(detail["base"], regions["base"], 0.1)["footprints"] == 59
    drift = replace(regions["base"].window, west=regions["base"].window.west + 1)
    with pytest.raises(ValueError, match="snapshot mismatch"):
        common_scale(detail["base"], replace(regions["base"], window=drift), 0.1)


def test_controlled_valley_is_sensitive_to_context(settings, spec):
    small, large, buffered = valley(settings, spec)
    assert small["ground_m"] == large["ground_m"] == buffered["ground_m"]
    assert [small["distance_m"], large["distance_m"], buffered["distance_m"]] == [550, 0, 50]
    for key in ("empty", "unknown"):
        assert small["legal"][key]["finding"] == "clear"
        assert large["legal"][key]["finding"] == "authorisation"


def test_overlapping_regions_disagree_in_both_orders(tmp_path, settings, spec):
    result = asyncio.run(check(tmp_path, settings, spec))
    assert result["mismatches"] == 16
    for sample in result["samples"]:
        conflict = sample["order"] != "single" and sample["probe"] in {"west", "east"}
        assert sample["agree"] != conflict


def test_read_only_replay_and_refusals(tmp_path, settings, spec, monkeypatch):
    snapshot = asyncio.run(disc(tmp_path, settings, spec, national=True, levels=True))
    _, analysis, _, m = snapshot
    assert settings.parcel == load_settings().parcel

    def stamps():
        return {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*")}

    before = stamps()
    result = trial.private(tmp_path)
    text = trial.dump(result)
    assert text == trial.dump(trial.private(tmp_path))
    assert stamps() == before
    for forbidden in (
        str(tmp_path),
        m.region_id,
        str(m.west),
        str(m.north),
        analysis.label,
        analysis.summary.validation[0].domain,
        "masks_hex",
        "affine",
        "picks",
    ):
        assert forbidden not in text
    runs = result["runs"]
    assert runs["base"]["maxima"] == 323
    assert runs["base"]["high"] == 7841
    assert runs["wide"]["cost_change_eur"] == ["49", "180"]
    assert runs["no_evidence"]["high"] == 0
    assert runs["no_evidence"]["changed_common_scores"] == 0
    assert runs["no_score"]["changed_common_scores"] > 0
    with monkeypatch.context() as patch:
        patch.setattr(trial, "__version__", "0.0.0")
        with pytest.raises(ValueError, match="snapshot mismatch"):
            trial.private(tmp_path)
    folder = settings.parcel.jobs.output_path(tmp_path)
    paths = [
        folder / "analyses" / f"{m.region_id}.json",
        folder / "outlines" / f"{m.region_id}.json",
        next((settings.national.build.output_path(tmp_path) / "regions").glob("*.json")),
    ]
    for path in paths:
        raw = path.read_bytes()
        data = json.loads(raw)
        if path == paths[0]:
            data["area_m2"] += 1
        elif path == paths[1]:
            data[0]["coordinates"][0][1][0] += 1
        else:
            data["cell_m"] += 1
        path.write_text(json.dumps(data))
        with pytest.raises(ValueError, match="snapshot mismatch"):
            load(tmp_path, settings)
        path.write_bytes(raw)
    levels = settings.piezometry.output_path(tmp_path)
    saved_levels = levels.read_bytes()
    stamp = levels.stat()
    data = json.loads(saved_levels)
    data["piezometers"][0]["level_m"] += 0.5
    levels.write_text(json.dumps(data))
    # Even keeping the original timestamps cannot hide a change to the supporting levels.
    os.utime(levels, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    with pytest.raises(ValueError, match="snapshot mismatch"):
        load(tmp_path, settings)
    levels.write_bytes(saved_levels)
    os.utime(levels, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    tif = folder / "regions" / f"{m.region_id}.tif"
    with rasterio.open(tif, "r+") as dataset:
        band = dataset.descriptions.index("confidence") + 1
        dataset.write(np.zeros((m.height, m.width), "f4"), band)
    with pytest.raises(ValueError, match="snapshot mismatch"):
        load(tmp_path, settings)


def test_private_error_does_not_name_input(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(trial, "COPY", tmp_path / "private")
    monkeypatch.setattr("sys.argv", ["m01", "--local"])
    with pytest.raises(SystemExit, match="Repetición rechazada") as error:
        trial.main()
    assert "private" not in str(error.value)
    assert capsys.readouterr() == ("", "")
