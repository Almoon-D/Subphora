# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The spots of an area compared with each other (decision 0060): zones where the ground or
the depth to water tells them apart, none where nothing does, and why each part says so."""

import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from subphora.config import Settings, load_settings
from subphora.config.comparison import ComparisonSettings
from subphora.domain.comparison import (
    AreaComparison,
    GroundComparison,
    GroundTest,
    GroundUnit,
    SpotComparison,
    WaterComparison,
    Zone,
)
from subphora.domain.layers import LayerDetail
from subphora.domain.potential import InputSource, Variable
from subphora.geo.grid import GridWindow
from subphora.model.candidates import select_candidates
from subphora.model.comparison import (
    ZONE_LINE,
    Comparison,
    compare_spots,
    ground_groups,
    smoothed,
    zone_shades,
)
from subphora.services.comparison import (
    ComparedArea,
    ComparisonInputs,
    compare_area,
    drawn_shades,
    spot_at,
)
from subphora.services.parcel_compute import _tie
from tests.national_support import FakeSpain
from tests.parcel_support import parcel_settings, point_area, serve
from tests.unit.test_parcel_jobs import analyse

SETTINGS = load_settings()
COMPARISON = SETTINGS.comparison
SOURCE = InputSource(
    service_id="test",
    publisher="Test",
    attribution="Test",
    retrieved_at=datetime(2026, 12, 24, tzinfo=UTC),
    detail=LayerDetail(cell_m=5),
    resolution_m=5,
)
SIDE = 40
WINDOW = GridWindow(crs="EPSG:25830", cell_m=5, west=0, north=200, width=SIDE, height=SIDE)
EVERYWHERE = np.ones((SIDE, SIDE), dtype=bool)


def slope(rise_m: float) -> np.ndarray:
    """Ground rising evenly from west to east."""
    return np.tile(np.linspace(100, 100 + rise_m, SIDE, dtype=np.float32), (SIDE, 1))


def halves(west: float = 0, east: float = 1) -> np.ndarray:
    codes = np.full((SIDE, SIDE), west, dtype=np.float32)
    codes[:, SIDE // 2 :] = east
    return codes


def compared(ground: np.ndarray, codes: np.ndarray, *classes: float | None) -> Comparison:
    return compare_spots(ground, codes, classes, EVERYWHERE, COMPARISON)


# ── The model ──────────────────────────────────────────────────────────────────────────


def test_flat_ground_of_one_unit_has_no_zones() -> None:
    found = compared(slope(4), halves(0, 0), 0.5)
    assert found.zones == ()
    assert found.step_m is None
    assert not found.ground_differs
    assert 3.5 < found.relief_m <= 4
    assert np.isnan(found.rating).all()
    assert np.isnan(found.above_m).all()


def test_the_lower_ground_of_one_unit_comes_first() -> None:
    found = compared(slope(13), halves(0, 0), 0.5)
    # 12.5 m between the percentiles: four bands of a little over 3 m.
    assert [(z.group, z.band) for z in found.zones] == [(0, 0), (0, 1), (0, 2), (0, 3)]
    assert found.step_m == pytest.approx(found.relief_m / 4)
    assert found.rating[0, 0] == 1
    assert found.rating[0, -1] == 0
    # Cells below the lowest percentile are not below the lowest ground.
    assert found.above_m[0, 0] == 0
    assert found.above_m[0, -1] == pytest.approx(13, abs=0.5)


def test_the_better_ground_comes_first_even_when_it_is_higher() -> None:
    # The gravel is the upper half: the lowest marl is not better than it.
    found = compared(slope(4), halves(), 0.1, 0.9)
    assert [z.group for z in found.zones] == [0, 1]
    assert found.zones[0].cells[0, -1]
    assert found.ground_differs
    # Each half rises 2 m: too little to say more inside it.
    assert found.step_m is None


def test_height_splits_each_ground_on_its_own() -> None:
    found = compared(slope(28), halves(), 0.1, 0.9)
    # Five zones shared by two groups: two bands each.
    assert [(z.group, z.band) for z in found.zones] == [(0, 0), (0, 1), (1, 0), (1, 1)]
    # Heights are above the lowest of the same ground.
    assert found.above_m[0, SIDE // 2] == 0
    assert found.above_m[0, 0] == 0


def test_a_ground_the_map_does_not_describe_is_left_out() -> None:
    found = compared(slope(13), halves(), 0.5, None)
    assert found.groups == (0, None)
    assert found.left_out.sum() == SIDE * SIDE / 2
    assert np.isnan(found.rating[0, -1])
    # With no description at all the heights are still compared, everywhere.
    heights = compared(slope(13), halves(), None, None)
    assert len(heights.zones) == 4
    assert not heights.left_out.any()


def test_a_cell_without_ground_height_is_not_compared() -> None:
    ground = slope(13)
    ground[0, 0] = np.nan
    found = compared(ground, halves(0, 0), 0.5)
    assert np.isnan(found.rating[0, 0])
    assert found.left_out[0, 0]


def test_units_close_in_class_are_one_ground_and_slivers_make_none() -> None:
    settings = COMPARISON.ground
    assert ground_groups([0.9, 0.7, 0.5, 0.1], [0.25] * 4, settings) == [0, 0, 1, 2]
    # A sliver of gravel joins the nearest class instead of being the best of the farm.
    assert ground_groups([0.9, 0.5, 0.1], [0.01, 0.5, 0.49], settings) == [0, 0, 1]
    assert ground_groups([None, 0.5], [0.5, 0.5], settings) == [None, 0]
    assert ground_groups([None], [1.0], settings) == [None]
    assert ground_groups([], [], settings) == []


def test_the_height_is_smoothed_over_the_cells_that_have_one() -> None:
    ground = np.full((9, 9), 10, dtype=np.float32)
    ground[4, 4] = 1
    ground[0, 0] = np.nan
    mean = smoothed(ground, 5, 5)
    assert mean[4, 4] == pytest.approx(9)
    assert mean[1, 1] == pytest.approx(10)
    assert math.isnan(mean[0, 0])


def test_candidates_sit_in_the_first_zone_away_from_its_edge() -> None:
    index = np.full((9, 9), 0.5)
    index[8, 8] = 0.9
    confidence = np.full((9, 9), 0.6)
    inside = np.ones((9, 9), dtype=bool)
    rating = np.zeros((9, 9))
    rating[2:7, 2:7] = 1
    rating[0, 0] = np.nan
    chosen = select_candidates(
        index, confidence, inside, 10, 81, 0.4, 0, neighbourhood_m=20, rating=rating
    )
    # The middle of the first zone, then the rest of it; the best index of the second zone
    # after them all; what is not compared, last.
    assert chosen[0] == (4, 4)
    assert all(rating[c] == 1 for c in chosen[:25])
    assert chosen[-1] == (0, 0)
    # No comparison: the index alone.
    nothing = np.full((9, 9), np.nan)
    assert select_candidates(index, confidence, inside, 10, 1, 0.4, 0, rating=nothing) == [(8, 8)]


def test_a_shade_follows_the_height_and_jumps_only_to_another_ground() -> None:
    # Two grounds in five columns each; the first is split in two zones, the second flat.
    zone_of = np.array([[0, 0, 0, 1, 1, 2, 2, 2, -1, -1]])
    above = np.array([[0, 2, 4, 6, 12, *[np.nan] * 5]], dtype=np.float32)
    shades = zone_shades(zone_of, [0, 0, 1], [10.0, 10.0, None], above, 0.001)[0]
    assert shades[:2] == pytest.approx([0, 0.2])
    # A line on the last cell of a zone; the shade goes on where it was across it.
    assert shades[2] == ZONE_LINE
    assert shades[3] == pytest.approx(0.6)
    # Above the ground's highest percentile it stays in its own ground's colours.
    assert shades[4] == ZONE_LINE
    assert zone_shades(zone_of[:, :5], [0, 0], [10.0] * 2, above[:, :5], 0.001)[0, 4] < 1
    # A flat ground has one shade, the middle of its own; what is not compared has none, and
    # no line against it.
    assert shades[5:8] == pytest.approx([1.5] * 3)
    assert np.isnan(shades[8:]).all()


def test_the_line_between_zones_grows_with_the_area() -> None:
    zone_of = np.repeat(np.array([[0] * 50 + [1] * 50]), 100, axis=0)
    above = np.zeros(zone_of.shape, dtype=np.float32)
    for share, cells in ((0.001, 1), (0.03, 3)):
        shades = zone_shades(zone_of, [0, 1], [None, None], above, share)
        assert ((shades == ZONE_LINE).sum(axis=1) == cells).all()
        # And across the other axis alike.
        turned = zone_shades(zone_of.T, [0, 1], [None, None], above.T, share)
        assert ((turned == ZONE_LINE).sum(axis=0) == cells).all()


# ── From the map and the terrain to the answer ─────────────────────────────────────────


def half_of_farm(west: float, east: float, text: str | None) -> dict[str, Any]:
    ring = [[west, 0], [east, 0], [east, 200], [west, 200], [west, 0]]
    label = SETTINGS.section.lithology.label_field
    return {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [ring]},
        "properties": {label: text},
    }


def farm(
    rise_m: float,
    texts: tuple[str | None, str | None] | None,
    bodies: np.ndarray | None = None,
) -> ComparedArea:
    lithology = None
    if texts is not None:
        lithology = [half_of_farm(0, 100, texts[0]), half_of_farm(100, 200, texts[1])]
    return compare_area(
        WINDOW,
        slope(rise_m),
        halves(0, 0) if bodies is None else bodies,
        (slice(0, SIDE), slice(0, SIDE)),
        EVERYWHERE,
        ComparisonInputs(
            lithology=lithology,
            failure="no answer" if texts is None else None,
            ground_source=None if texts is None else SOURCE,
            terrain_source=SOURCE,
        ),
        SETTINGS.section.lithology,
        SETTINGS.materials,
        COMPARISON,
    )


def test_a_terrace_beside_marl_is_the_first_zone() -> None:
    area = farm(2, ("Margas", "Gravas y arenas (TERRAZA)"))
    first, second = area.answer.zones
    assert first.ground == ("Gravas y arenas (TERRAZA)",)
    assert second.ground == ("Margas",)
    assert first.area_m2 + second.area_m2 == 200 * 200
    assert first.above_low_m is None
    assert area.answer.ground.state == "differs"
    # An order by ground carries how it did on real boreholes; without one, nothing is tested.
    tested = area.answer.ground.tested
    assert tested is not None
    assert tested.right == COMPARISON.ground.tested.right
    assert farm(2, ("Margas", "Margas")).answer.ground.tested is None
    assert area.answer.water.state == "flat"
    assert area.answer.water.agreement is None
    assert area.answer.not_compared_m2 == 0


def test_the_share_measured_at_the_zones_step_goes_with_the_zones() -> None:
    area = farm(40, ("Margas", "Margas"))
    water = area.answer.water
    assert area.answer.ground.state == "alike"
    assert water.state == "differs"
    # Five bands of some 7 m: the share measured from 5 m.
    assert water.agreement == COMPARISON.water.agreement[1].share
    assert water.measured_here
    highs = [z.above_high_m or 0 for z in area.answer.zones]
    assert highs == sorted(highs)


def test_metres_of_depth_are_only_for_one_groundwater_body() -> None:
    texts = ("Margas", "Margas")
    assert not farm(40, texts, bodies=halves()).answer.water.measured_here
    outside = np.full((SIDE, SIDE), np.nan, dtype=np.float32)
    assert not farm(40, texts, bodies=outside).answer.water.measured_here


def test_a_map_that_says_nothing_or_was_not_read_says_so() -> None:
    unknown = farm(2, (None, "Sin nombre")).answer
    assert unknown.zones == ()
    assert unknown.ground.state == "unknown"
    assert unknown.ground.units[0].materials == ()
    unread = farm(2, None).answer
    assert unread.ground.state == "unavailable"
    assert unread.ground.detail == "no answer"
    assert unread.zones == ()
    # The heights still tell the spots apart.
    assert len(farm(40, None).answer.zones) == COMPARISON.max_zones


def test_the_layer_draws_each_ground_in_its_own_ramp() -> None:
    area = farm(40, ("Margas", "Gravas y arenas (TERRAZA)"))
    rating, above = area.grids[Variable.SPOT_RATING], area.grids[Variable.ABOVE_LOWEST_M]
    row = drawn_shades(area.answer, rating, above, COMPARISON.layer.line_share)[0]
    assert [z.ground_group for z in area.answer.zones] == [1, 1, 2, 2]
    marl, gravel = row[: SIDE // 2], row[SIDE // 2 :]
    # The gravel, the first ground, below 1; the marl from 1 on; each darker where lower.
    assert (np.diff(gravel[gravel != ZONE_LINE]) >= 0).all()
    assert gravel.max() < 1
    drawn = marl[marl != ZONE_LINE]
    assert (np.diff(drawn) >= 0).all()
    assert 1 <= drawn.min() < drawn.max() < 2
    # One line inside each ground and one between them.
    assert (row == ZONE_LINE).sum() == 3


def test_a_ramp_runs_from_its_first_colour_to_its_last() -> None:
    layer = COMPARISON.layer
    for ground, ramp in enumerate(layer.ramps):
        shades = layer.shades(ground)
        assert (shades[0], shades[-1]) == (ramp[0], ramp[-1])
        assert len(set(shades)) == layer.steps
    assert len(layer.colours) == len(layer.breaks) + 1
    assert layer.breaks[0] == 0
    assert layer.breaks[layer.steps] == 1


def test_a_spot_says_its_zone_ground_and_height() -> None:
    area = farm(40, ("Margas", "Margas"))
    rating, above = area.grids[Variable.SPOT_RATING], area.grids[Variable.ABOVE_LOWEST_M]
    zones = {spot_at(area.answer, "Margas", float(v), 1.0).zone for v in np.unique(rating)}
    assert zones == {1, 2, 3, 4, 5}
    last = spot_at(area.answer, "Margas", float(rating[0, -1]), float(above[0, -1]))
    assert last.zone == last.zones == 5
    assert last.above_m == pytest.approx(37, abs=2)
    nowhere = spot_at(area.answer, None, math.nan, math.nan)
    assert (nowhere.zone, nowhere.ground, nowhere.above_m) == (None, None, None)


# ── The detailed map ───────────────────────────────────────────────────────────────────


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


async def test_a_tap_answers_the_same_zone_as_the_candidate(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
        first = body["job"]["analysis"]["candidates"][0]
        where = {"lon": first["longitude"], "lat": first["latitude"]}
        explained = await client.get(f"/api/parcel/{body['job']['id']}/explain", params=where)
        image = await client.get(f"/api/parcel/{body['job']['id']}/layers/farm-comparison")
    comparison = body["job"]["analysis"]["comparison"]
    assert [z["ground"] for z in comparison["zones"]] == [["Areniscas"], ["Margas"]]
    assert first["spot"] == {"zone": 1, "zones": 2, "ground": "Areniscas", "above_m": None}
    assert explained.json()["spot"] == first["spot"]
    # A view on one scale for every farm is seen first; the comparison is one tap away.
    assert [layer["id"] for layer in body["layers"] if layer["visible"]] == ["water-chance"]
    assert "farm-comparison" in [layer["id"] for layer in body["layers"]]
    assert image.content.startswith(b"\x89PNG")
    # The tie is the first zone.
    tie = body["job"]["analysis"]["tie"]
    assert tie["area_m2"] == comparison["zones"][0]["area_m2"]


async def test_where_nothing_differs_no_comparison_is_drawn_and_the_reason_is_told(
    tmp_path: Path,
) -> None:
    # A disc small enough for its ground to be flat.
    settings = parcel_settings(point_radius_m=50.0)
    async with serve(settings, tmp_path, FakeSpain(lithology=False)) as client:
        _, body = await analyse(client, point_area())
        image = await client.get(f"/api/parcel/{body['job']['id']}/layers/farm-comparison")
    comparison = body["job"]["analysis"]["comparison"]
    assert comparison["zones"] == []
    assert comparison["ground"]["state"] in {"unknown", "unavailable"}
    assert [layer["id"] for layer in body["layers"] if layer["visible"]] == ["water-chance"]
    assert "farm-comparison" not in [layer["id"] for layer in body["layers"]]
    # Nothing drawn: a transparent pixel, as for any layer without a value in the area.
    assert image.status_code == 200
    assert len(image.content) < 200


# ── What the domain and the configuration refuse ───────────────────────────────────────

ZONE = {"rank": 1, "area_m2": 1.0, "ground_group": 1, "ground": ()}
RISES = {"above_low_m": 2.0, "above_high_m": 5.0, "ground_relief_m": 9.0}
FLAT = {
    "state": "flat",
    "relief_m": 1.0,
    "metres_per_metre": 0.9,
    "measured_here": True,
    "source": SOURCE,
}
ALIKE = {"state": "alike", "source": SOURCE}


TESTED = {"pairs": 10, "within_m": 2000, "right": 0.6, "low": 0.4, "high": 0.7}


@pytest.mark.parametrize(
    ("model", "values", "match"),
    [
        (GroundUnit, {"text": "x", "materials": (), "water_class": 0.5}, "exactly when"),
        (
            GroundUnit,
            {"text": "x", "materials": (), "water_class": None, "group": 1},
            "only a unit with a class",
        ),
        (GroundComparison, {"state": "alike"}, "says why"),
        (GroundComparison, {"state": "unavailable"}, "says why"),
        (
            GroundComparison,
            {"state": "unavailable", "detail": "x", "tested": TESTED},
            "order of the grounds",
        ),
        (GroundTest, {**TESTED, "low": 0.9}, "within its interval"),
        (WaterComparison, {**FLAT, "agreement": 0.8}, "tells apart"),
        (WaterComparison, {**FLAT, "state": "differs"}, "tells apart"),
        (Zone, {**ZONE, **RISES, "above_high_m": 1.0}, "ordered ends"),
        (Zone, {**ZONE, **RISES, "above_high_m": None}, "ordered ends"),
        (Zone, {**ZONE, **RISES, "ground_relief_m": None}, "exactly when its ground rises"),
        (Zone, {**ZONE, "ground_relief_m": 9.0}, "exactly when its ground rises"),
        (AreaComparison, {"zones": (ZONE,)}, "compares nothing"),
        (AreaComparison, {"zones": (ZONE, ZONE)}, "ranked"),
        (AreaComparison, {"zones": (ZONE, {**ZONE, "rank": 2})}, "exactly when"),
        (SpotComparison, {"zone": 3, "zones": 2, "ground": None}, "one of the area's"),
    ],
)
def test_a_comparison_that_contradicts_itself_is_refused(
    model: type[Any], values: dict[str, Any], match: str
) -> None:
    extra: dict[str, Any] = {}
    if model is GroundUnit:
        extra = {"area_m2": 1.0, "group": None}
    if model is AreaComparison:
        extra = {"ground": ALIKE, "water": FLAT, "not_compared_m2": 0.0}
    with pytest.raises(ValidationError, match=match):
        model.model_validate({**extra, **values})


def test_a_map_not_read_has_no_units() -> None:
    unit = {"text": None, "materials": (), "water_class": None, "group": None, "area_m2": 1.0}
    with pytest.raises(ValidationError, match="has no units"):
        GroundComparison.model_validate({"state": "unavailable", "detail": "x", "units": (unit,)})


@pytest.mark.parametrize(
    ("section", "change", "match"),
    [
        ("water", {"agreement": [{"relief_m": 3, "share": 0.8}] * 2}, "must rise"),
        ("water", {"min_relief_m": 4}, "starts at"),
        ("water", {"pair_distance_m": [1000, 50]}, "near, far"),
        ("layer", {"variable": "index"}, "spot_rating"),
        ("layer", {"steps": 60}, "do not fit a palette"),
        ("layer", {"line_colour": "white"}, "should match pattern"),
        (None, {"max_zones": 6}, "more zones than ramps"),
    ],
)
def test_settings_that_cannot_be_met_are_refused(
    section: str | None, change: dict[str, Any], match: str
) -> None:
    values = COMPARISON.model_dump(mode="json")
    (values if section is None else values[section]).update(change)
    with pytest.raises(ValidationError, match=match):
        ComparisonSettings.model_validate(values)


def test_the_comparisons_layer_has_an_id_of_its_own() -> None:
    values = SETTINGS.model_dump(mode="json")
    values["comparison"]["layer"]["id"] = "potential-index"
    with pytest.raises(ValidationError, match=r"comparison\.layer: its id is already taken"):
        Settings.model_validate(values)


def test_candidates_only_where_nothing_is_compared_do_not_tie(settings: Settings) -> None:
    rating = np.array([[np.nan, np.nan, 1.0, 1.0, 0.0]], dtype=np.float32)
    confidence = np.full(rating.shape, 0.9, dtype=np.float32)
    inside = np.ones(rating.shape, dtype=bool)
    rules = settings.parcel.candidates
    assert _tie([(0, 0), (0, 1)], [rating], confidence, inside, rules, 10) is None
    assert _tie([], [rating], confidence, inside, rules, 10) is None
    assert _tie([(0, 2), (0, 4)], [rating], confidence, inside, rules, 10) is None
    together = _tie([(0, 2), (0, 3), (0, 4)], [rating], confidence, inside, rules, 10)
    assert together is not None
    assert (together.candidates, together.area_m2) == (2, 200)
