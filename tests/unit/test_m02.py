# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Known answers for synthetic ranking, leakage and the limits of the comparison."""

import json
from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from scripts.m01.__main__ import specification
from scripts.m01.scoring import Inputs
from scripts.m02.__main__ import experiment
from scripts.m02.cohort import Site, audit, distinct, split
from scripts.m02.maps import checked_inputs, screen
from scripts.m02.metrics import capture, discrimination, paired, verdict
from scripts.m02.study import fold_groups, scale_gain

from subphora.domain.potential import Variable as V
from subphora.geo.grid import GridWindow


@pytest.fixture
def site():
    return Site("A", "family", 1, (1, 1), date(2024, 1, 1), "positive", 1)


def test_one_visit_per_physical_site_or_refusal(site):
    repeat = replace(site, observed=date(2025, 1, 1))
    alias = replace(site, key="B", related="second")
    unique, flow = distinct([repeat, alias, site, site, alias, repeat])
    assert len(unique) == 1
    assert flow["duplicates"] == 5
    assert unique[0].observed == site.observed
    assert distinct([site, replace(site, observed=None)])[1]["undated"] == 1
    for other in (replace(site, xy=(2, 2)), replace(alias, outcome="dry")):
        with pytest.raises(ValueError, match="conflicting"):
            distinct([site, other])
    with pytest.raises(ValueError, match="precision"):
        distinct([replace(site, precision=np.nan)])


def test_split_excludes_related_farm_block_and_late_evidence(site):
    earlier = Site("B", "other", 2, (-10, 1), date(2023, 1, 1), "zero", 1)
    late = replace(earlier, observed=site.observed)
    same_block = replace(earlier, xy=(3, 3))
    same_farm = replace(earlier, farm=site.farm)
    train, removed = split([earlier, late, same_block, same_farm], [site], site.observed, 10000, 0)
    assert train == [earlier]
    assert removed == {"held_group": 2, "not_earlier": 1}
    assert not split([earlier], [site], site.observed, 10000, 10000)[0]
    with pytest.raises(ValueError, match="period"):
        split([earlier], [site], earlier.observed, 10000, 0)
    audit(train, [site], site.observed, 10000, ["B"])
    for bad in (late, same_block, same_farm, replace(earlier, related=site.related)):
        with pytest.raises(ValueError, match="leaked"):
            audit([bad], [site], site.observed, 10000, [])
    with pytest.raises(ValueError, match="derivative"):
        audit(train, [site], site.observed, 10000, ["A"])


def test_cached_skill_admission_and_opaque_derivatives_cannot_enter():
    w = GridWindow("EPSG:25830", 5, 0, 10, 2, 2)
    a = np.zeros(w.shape)
    inputs = Inputs(
        w,
        a,
        a,
        dict.fromkeys(
            (
                V.PERMEABILITY_CLASS,
                V.SLOPE_DEG,
                V.TWI,
                V.DRAINAGE_DISTANCE_M,
                V.GROUNDWATER_STATUS,
                V.CLAY_PCT,
                V.WATER_POINT_DISTANCE_M,
            ),
            a,
        ),
        {},
        {},
    )
    # Poison the template distance with a perfect self-hit. Rebuilding must erase it.
    clean = checked_inputs(inputs, [], None, 10000)
    assert np.all(clean.values[V.WATER_POINT_DISTANCE_M] == 10000)
    for poisoned in (
        replace(inputs, skill=a),
        replace(inputs, gates={"vegetation": a}),
        replace(inputs, values={**inputs.values, V.PAST_WATER_DISTANCE_M: a}),
    ):
        with pytest.raises(ValueError, match="opaque"):
            checked_inputs(poisoned, [], None, 10000)


def test_empty_support_missing_blocks_and_incomparable_scales(site):
    design = specification()["evaluation"]
    with pytest.raises(ValueError, match="missing blocks"):
        fold_groups({1: [site]}, 10000, design)
    with pytest.raises(ValueError, match="overlap"):
        fold_groups({1: [site], 2: [replace(site, farm=2)]}, 10000, design)
    with pytest.raises(ValueError, match="missing blocks"):
        paired({}, design, 100)
    with pytest.raises(ValueError, match="support"):
        scale_gain({1: None}, {}, None)
    with pytest.raises(ValueError, match="empty legal"):
        screen(np.array([1]), np.array([1]), {"excluded_xy": [1, 1], "unknown_xy": [101, 1]}, 100)
    with pytest.raises(ValueError, match="empty land"):
        capture(np.array([]), np.array([]), 0.1)


def test_full_budget_proportional_ties_and_bounds_respect_multiple_sites_in_one_cell():
    # 1.5 cells. One certain site then half a cell split between two tied cells.
    result = capture(np.array([3, 2, 2, 1, 0]), np.array([1, 4, 0, 0, 0]), 0.3)
    assert (result["tied"], result["hits"], result["worst"], result["best"]) == (2, 2, 1, 3)
    counts = np.array([3, 0, 1, 1, 0])
    for share in (0.05, 0.10, 0.20):
        assert capture(np.ones(5), counts, share)["hits"] == pytest.approx(share * 5)
    scores = np.full(5, np.nan)
    refused = capture(scores, counts, 0.2)
    assert refused["hits"] == refused["served"] == 0
    assert refused["unserved"] == 5
    scores[0] = 1
    assert capture(scores, counts, 0.2)["hits"] == 3
    assert discrimination(np.ones(5), counts, np.zeros(5)) is None


def test_paired_resampling_and_the_programme_thresholds():
    design = specification()["evaluation"]
    pair = paired({1: (20, 5, 4), 2: (40, 4, 2)}, design, 400)
    assert pair["interval"] == [0.05, 0.05]
    assert paired({1: (20, 5, 4)}, design, 400)["interval"] is None
    assert verdict(design, pair, -0.05, [-0.05], adequate=True, geography=True, safety=True) == []
    failed = verdict(
        design,
        {"interval": [0, 0.1], "gain": 0.049},
        -0.051,
        [-0.051],
        adequate=False,
        geography=False,
        safety=False,
    )
    assert set(failed) == {
        "gain",
        "uncertainty",
        "service",
        "stratum",
        "underpowered",
        "geography",
        "safety",
    }


def test_complete_offline_experiment_is_aggregate_and_inconclusive():
    data = experiment()
    encoded = json.dumps(data, allow_nan=False)
    assert "alias-" not in encoded
    assert "inventory-" not in encoded
    assert data["final"] == "closed"
    assert data["field_skill"] == "pending"
    assert data["flow"] == {"duplicates": 40, "rows": 520, "undated": 40, "imprecise": 40}
    assert data["clustering"] == {"land_auc": 0.95, "density_matched_auc": 0.5}
    assert data["legacy"]["band"]["productive_rows"] == 70
    assert data["legacy"]["band"]["auc"]["value"] == pytest.approx(0.84285714)
    assert len(data["common_scale"]) == 8
    assert len(data["results"]) == 16
    for row in data["results"]:
        assert row["farms"] == row["blocks"] == 10
        assert row["usable_ha"] == 580
        assert row["sites"]["positive"] == 60
        assert row["sites"]["dry"] == row["sites"]["low"] == row["sites"]["unknown_yield"] == 10
        assert row["saturated_farms"] == (10 if row["scenario"] == "transfer" else 0)
        assert len(row["folds"]) == 5
        for fold in row["folds"]:
            assert fold["validation"]["productive_rows"] == (
                60 if row["period"] == "temporal" else 0
            )
        assert row["verdict"] == "field skill pending"
        assert {"geography", "underpowered", "stratum"} <= set(row["vetoes"])
        assert row["arms"]["uniform"]["budgets"][0.1]["capture"] == pytest.approx(0.1)
        challenger = row["arms"]["challenger"]
        assert challenger["paired"]["effective_blocks"] == 9
        if row["cell_m"] == 100:
            assert "service" in row["vetoes"]
            assert row["abstaining_farms"] == 10
            assert challenger["budgets"][0.1]["unserved_positive"] == 60
            assert challenger["within_farm_auc"]["dry"]["mean"] is None
        elif row["domain"] == "band":
            assert row["control"] == "permeability"
            assert challenger["paired"]["gain"] == pytest.approx(0.20271757)
        elif row["scenario"] == "inventory":
            assert row["control"] == "nearest"
            assert challenger["paired"]["gain"] == pytest.approx(-5 / 6)
        else:
            assert row["control"] == "uniform"
