# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The most probable composition of the ground (decision 0061): IGME's log parser, reading a
log into rows, the estimate from the map and from boreholes, the check on boreholes held out
and the figures it prints, the models' consistency, and the service on the synthetic Spain:
logs used, absent, refused, late or unreadable, none of which fails the section."""

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from subphora.__main__ import main
from subphora.config import Settings, load_settings
from subphora.config.composition import CompositionSettings, Region
from subphora.config.section import SectionSettings
from subphora.domain.composition import Composition, CompositionColumn, LogStretch
from subphora.model.composition import (
    LoggedWell,
    LogLayer,
    estimate,
    groups_in,
    log_rows,
    regional_table,
    right_share,
    usual_rows,
    water_of,
)
from subphora.model.composition_check import SampleWell, check, regions_of, usual_table
from subphora.services.composition import LogReader
from subphora.services.composition_check import CompositionCheckService, as_config
from subphora.services.section import borehole_points
from subphora.sources import CatalogueClient
from subphora.sources.borehole_logs import LogRecord, parse_log
from subphora.sources.boundaries import BoundaryParseError
from subphora.store import FileCache
from subphora.store.file_cache import utc_now
from tests.national_support import FakeSpain
from tests.parcel_support import parcel_settings, serve

ROW_M = 10.0


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


@pytest.fixture
def composition(settings: Settings) -> CompositionSettings:
    return settings.composition


def _index(composition: CompositionSettings, group: str) -> int:
    return [g.id for g in composition.groups].index(group)


# ── The log ────────────────────────────────────────────────────────────────────────────


def _log(*rows: dict[str, Any]) -> bytes:
    return json.dumps({"result": list(rows)}).encode()


def test_a_log_keeps_the_layers_with_depths_in_order_and_once() -> None:
    layers = parse_log(
        _log(
            {"top": 12, "bottom": 30, "lithology": "Calizas ", "age": "MIOCENO"},
            {"top": None, "bottom": 12, "lithology": "Gravas", "age": None},
            {"top": None, "bottom": 12, "lithology": "Gravas", "age": None},
            {"top": None, "bottom": None, "lithology": "Margas"},  # only the unit's name
            {"top": 30, "bottom": 20, "lithology": "Arcillas"},  # upside down
            {"top": -5, "bottom": 20, "lithology": "Arcillas"},
            {"top": 30, "bottom": True, "lithology": "Arcillas"},
        )
    )
    assert layers == (
        LogRecord(0, 12, "Gravas", None),
        LogRecord(12, 30, "Calizas", "MIOCENO"),
    )
    assert parse_log(b"") == ()


@pytest.mark.parametrize("content", [b"<html>", b"[]", b'{"result": {}}', b'{"result": [3]}'])
def test_an_unexpected_log_is_refused(content: bytes) -> None:
    with pytest.raises(BoundaryParseError):
        parse_log(content)


def test_a_text_names_its_groups_and_a_deposit_only_without_a_material(settings: Settings) -> None:
    composition, materials = settings.composition, settings.materials

    def names(text: str | None) -> list[str]:
        return [composition.groups[i].id for i in groups_in(text, composition, materials)]

    assert names("Arcillas y gravas") == ["fine", "coarse"]
    assert names("Aluvial") == ["coarse"]
    assert names("Aluvial. Arcillas") == ["fine"]
    assert names("Sin datos") == []
    assert names(None) == []


def test_a_group_says_whether_such_ground_gives_water(settings: Settings) -> None:
    water = {
        g.id: water_of(g, settings.composition, settings.materials)
        for g in settings.composition.groups
    }
    assert water["coarse"] == "usual"
    assert water["carbonate"] == "usual"
    assert water["sandstone"] == "variable"
    assert water["fine"] == "rare"


def test_a_log_becomes_shares_per_row(settings: Settings) -> None:
    composition, materials = settings.composition, settings.materials
    coarse, fine = _index(composition, "coarse"), _index(composition, "fine")
    rows = log_rows(
        [
            LogLayer(0, 10, "Gravas"),
            LogLayer(10, 15, "Gravas"),
            LogLayer(15, 30, "Arcillas y gravas"),
            LogLayer(30, 34, "Arcillas"),  # under half of its row
            LogLayer(40, 50, "Sin datos"),
        ],
        ROW_M,
        6,
        composition,
        materials,
    )
    assert rows[0][coarse] == 1
    assert rows[1][coarse] == pytest.approx(0.75)
    assert rows[1][fine] == pytest.approx(0.25)
    assert rows[2][fine] == pytest.approx(0.5)
    assert np.isnan(rows[3:]).all()


def test_two_materials_of_one_stretch_count_once_together(settings: Settings) -> None:
    composition = settings.composition
    rows = log_rows(
        [LogLayer(0, 10, "Gravas"), LogLayer(0, 10, "Arcillas")],
        ROW_M,
        1,
        composition,
        settings.materials,
    )
    assert rows[0][_index(composition, "coarse")] == pytest.approx(0.5)
    assert rows[0].sum() == pytest.approx(1)


# ── The estimate ───────────────────────────────────────────────────────────────────────


def _well(composition: CompositionSettings, x: float, *groups: str | None) -> LoggedWell:
    """A borehole ``x`` metres east that crossed one group per row (None: not said)."""
    rows = np.zeros((len(groups), len(composition.groups)))
    for row, group in enumerate(groups):
        if group is None:
            rows[row] = math.nan
        else:
            rows[row][_index(composition, group)] = 1
    return LoggedWell(f"w{x}", x, 0.0, rows)


def test_without_logs_the_estimate_is_the_map_s(composition: CompositionSettings) -> None:
    schist = _index(composition, "schist")
    found = estimate(0, 0, (schist,), [], ROW_M, 3, composition)
    assert found.logs == (0, 0, 0)
    assert found.nearest_m is None
    assert found.shares == pytest.approx(usual_rows((schist,), ROW_M, 3, composition))
    assert found.shares.sum(axis=1) == pytest.approx(1)
    assert (found.shares.argmax(axis=1) == schist).all()


def test_near_logs_outweigh_the_map_and_far_ones_do_not(composition: CompositionSettings) -> None:
    schist, coarse = _index(composition, "schist"), _index(composition, "coarse")
    near = estimate(
        0, 0, (schist,), [_well(composition, 100, "coarse", None)], ROW_M, 2, composition
    )
    assert near.logs == (1, 0)
    assert near.nearest_m == 100
    assert near.shares[0].argmax() == coarse
    # The row its log does not reach stays the map's.
    assert near.shares[1].argmax() == schist
    reach = composition.logs.max_distance_m
    far = estimate(
        0, 0, (schist,), [_well(composition, reach + 1, "coarse")], ROW_M, 1, composition
    )
    assert far.logs == (0,)
    assert far.shares[0].argmax() == schist


def test_the_nearer_of_two_logs_weighs_more(composition: CompositionSettings) -> None:
    wells = [_well(composition, 200, "fine"), _well(composition, -2000, "carbonate")]
    shares = estimate(0, 0, (), wells, ROW_M, 1, composition).shares[0]
    assert shares[_index(composition, "fine")] > shares[_index(composition, "carbonate")] > 0


def test_the_logs_of_the_region_move_the_table_and_the_nearer_ones_more(
    composition: CompositionSettings,
) -> None:
    marl, granite = _index(composition, "marl"), _index(composition, "granite")
    bands = len(composition.bands_m)
    distance = composition.kernel.region_distance_m
    region = Region(east_m=0, north_m=0, crossed={"marl": [1000.0] + [0.0] * (bands - 1)})
    here = regional_table(0, 0, composition, [region])
    there = regional_table(distance, 0, composition, [region])
    far = regional_table(100 * distance, 0, composition, [region])
    # Whatever lies at the surface, and only in the depths those logs crossed.
    assert here["granite"][0][marl] > 0.9
    assert here["granite"][1] == pytest.approx(composition.table["granite"][1])
    # At region_distance_m its 1,000 rows count for 1,000 / e, beside Spain's table_rows.
    weight, spain = 1000 / math.e, composition.kernel.table_rows
    usual = composition.table["granite"][0]
    total = weight + spain
    assert there["granite"][0][marl] == pytest.approx((weight + spain * usual[marl]) / total)
    assert there["granite"][0][granite] == pytest.approx(spain * usual[granite] / total)
    # Far from every region, and with none, the table is Spain's.
    for table in (far, regional_table(0, 0, composition, [])):
        for key, shares in composition.table.items():
            for band, expected in zip(table[key], shares, strict=True):
                assert band == pytest.approx(expected, abs=0.01)


def test_a_place_with_no_log_near_takes_the_region_s_ground(
    composition: CompositionSettings,
) -> None:
    fine = _index(composition, "fine")
    region = Region(east_m=0, north_m=0, crossed={"fine": [500.0] * len(composition.bands_m)})
    table = regional_table(0, 0, composition, [region])
    alone = estimate(0, 0, (_index(composition, "coarse"),), [], ROW_M, 3, composition, table)
    assert (alone.shares.argmax(axis=1) == fine).all()


def test_a_share_s_measured_frequency_depends_on_having_logs(
    composition: CompositionSettings,
) -> None:
    last = composition.reliability[-1]
    assert right_share(1.0, 1, composition) == last.right
    assert right_share(1.0, 0, composition) == composition.map_reliability[-1].right
    assert right_share(0.0, 3, composition) == composition.reliability[0].right


# ── The check on boreholes held out ────────────────────────────────────────────────────


def _sample(composition: CompositionSettings) -> list[SampleWell]:
    """Squares of 50 km with four boreholes each: gravel over clay under gravel in the
    even ones, limestone throughout in the others."""
    side = composition.calibration.block_m
    sample = []
    for square in range(16):
        even = square % 2 == 0
        groups = ("coarse", "fine") if even else ("carbonate", "carbonate")
        surface = (_index(composition, groups[0]),)
        for k in range(4):
            well = _well(composition, square * side + 1000 + 300 * k, *groups)
            sample.append(SampleWell(well, surface))
    return sample


def test_the_check_estimates_each_borehole_without_its_own_log(
    composition: CompositionSettings,
) -> None:
    result = check(_sample(composition), ROW_M, composition)
    assert (result.wells, result.rows) == (64, 128)
    assert result.right == 1
    # The surface carried down misses the clay: a quarter of the rows.
    assert result.surface_right == pytest.approx(0.75)
    assert result.commonest_right == pytest.approx(0.5)
    assert sum(b.rows for b in result.by_share) == 128  # a neighbour's log reaches them all
    assert sum(b.rows for b in result.map_by_share) == 128


@pytest.mark.parametrize("two_sources", [False, True])
def test_a_borehole_at_the_same_place_is_no_evidence(
    composition: CompositionSettings, two_sources: bool
) -> None:
    side, calibration = composition.calibration.block_m, composition.calibration
    # Two archives put one borehole some hundred metres apart.
    apart = calibration.same_well_other_source_m if two_sources else calibration.same_well_m
    twins = [
        SampleWell(_well(composition, x, "gypsum"), (_index(composition, "marl"),), iryda)
        for x, iryda in ((1000.0, False), (1000.0 + apart, two_sources))
    ]
    others = [
        SampleWell(_well(composition, side * k + 5, "marl"), (_index(composition, "marl"),))
        for k in range(1, 9)
    ]
    result = check([*twins, *others], ROW_M, composition)
    assert result.right == pytest.approx(8 / 10)
    assert result.by_share == ()  # no usable neighbour anywhere
    assert result.inventory_right == pytest.approx(8 / 9 if two_sources else 8 / 10)
    assert result.iryda_right == (0 if two_sources else None)


def test_the_usual_table_carries_the_surface_down_where_no_log_speaks(
    composition: CompositionSettings,
) -> None:
    table = usual_table(_sample(composition), ROW_M, composition)
    granite = _index(composition, "granite")
    assert all(band[granite] == 1 for band in table["granite"])
    assert table["coarse"][1][_index(composition, "fine")] > 0.5
    assert all(sum(band) == pytest.approx(1) for bands in table.values() for band in bands)


def test_each_square_says_what_its_logs_crossed_and_where(
    composition: CompositionSettings,
) -> None:
    nothing = SampleWell(_well(composition, -10, None), ())
    first, second, *rest = regions_of([*_sample(composition), nothing], ROW_M, composition)
    assert len(rest) == 14  # the square whose only log says nothing is none
    assert (first.east_m, first.north_m) == (pytest.approx(1450), 0)
    # Four boreholes: 0-10 m of gravel, then 10-20 m (the second band) of clay.
    assert first.crossed["coarse"][:3] == [4, 0, 0]
    assert first.crossed["fine"][:3] == [0, 4, 0]
    assert set(second.crossed) == {"carbonate"}


def test_an_empty_sample_is_refused(composition: CompositionSettings) -> None:
    empty = SampleWell(_well(composition, 0, None), ())
    with pytest.raises(ValueError, match="no borehole"):
        check([empty], ROW_M, composition)


def test_the_printed_figures_are_the_configuration_s(
    settings: Settings, composition: CompositionSettings
) -> None:
    text = as_config(check(_sample(composition), ROW_M, composition), settings)
    figures = yaml.safe_load(text)
    changed = CompositionSettings.model_validate(composition.model_dump() | figures)
    assert changed.check.wells == 64
    assert len(changed.regions) == 16
    for bands in (changed.reliability, changed.map_reliability):
        assert bands[0].from_share == 0
        assert all(b.rows >= composition.calibration.min_band_rows for b in bands)


# ── Configuration and models ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "change",
    [
        {"bands_m": [10, 20]},
        {"water_from": {"usual": 0.3, "variable": 0.4}},
        {"table": {}},
        {"min_right": 0.8, "sure_right": 0.75},
        {"reliability": [{"from_share": 0.4, "right": 0.5, "rows": 10}]},
        {"regions": [{"east_m": 0, "north_m": 0, "crossed": {"lava": [1, 1, 1, 1, 1]}}]},
        {"regions": [{"east_m": 0, "north_m": 0, "crossed": {"fine": [1, 1]}}]},
        {"regions": [{"east_m": 0, "north_m": 0, "crossed": {"fine": [1, 1, 1, 1, -1]}}]},
        {"map_reliability": [{"from_share": f, "right": 0.5, "rows": 9} for f in (0, 0.5, 0.4)]},
    ],
)
def test_an_inconsistent_composition_is_refused(
    composition: CompositionSettings, change: dict[str, Any]
) -> None:
    with pytest.raises(ValidationError):
        CompositionSettings.model_validate(composition.model_dump() | change)


def test_a_table_s_shares_add_up(composition: CompositionSettings) -> None:
    data = composition.model_dump()
    data["table"]["marl"][0][0] += 0.5
    with pytest.raises(ValidationError, match="add up"):
        CompositionSettings.model_validate(data)
    data["table"]["marl"][0] = [1.0]
    with pytest.raises(ValidationError, match="per band and group"):
        CompositionSettings.model_validate(data)
    doubled = composition.model_dump()
    doubled["groups"].append(doubled["groups"][0])
    with pytest.raises(ValidationError, match="unique"):
        CompositionSettings.model_validate(doubled)


def test_every_material_has_one_group_and_the_logs_a_service(settings: Settings) -> None:
    data = settings.model_dump()
    data["composition"]["groups"][0]["materials"].pop()
    with pytest.raises(ValidationError, match="group"):
        Settings.model_validate(data)
    data = settings.model_dump()
    data["composition"]["logs"]["service"] = "nowhere"
    with pytest.raises(ValidationError, match="nowhere"):
        Settings.model_validate(data)


@pytest.mark.parametrize(
    "line",
    [
        {"length_m": 700, "lengths_m": [500, 1000], "turn_deg": 45},
        {"length_m": 500, "lengths_m": [1000, 500], "turn_deg": 45},
        {"length_m": 500, "lengths_m": [500, 9000], "turn_deg": 45},
    ],
)
def test_the_tapped_line_is_one_a_section_admits(settings: Settings, line: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        SectionSettings.model_validate(settings.section.model_dump() | {"from_tap": line})


def _column(**figures: Any) -> dict[str, Any]:
    return {
        "first": [0, 1],
        "first_share": [0.7, 0.5],
        "second": [1, 0],
        "second_share": [0.2, 0.3],
        "logs": [1, 0],
        "right": [0.8, 0.5],
        "nearest_log_m": 300.0,
    } | figures


def _composition(**figures: Any) -> dict[str, Any]:
    return {
        "groups": [
            {"index": 0, "id": "coarse", "water": "usual"},
            {"index": 1, "id": "fine", "water": "rare"},
        ],
        "min_right": 0.5,
        "sure_right": 0.75,
        "logs_used": 1,
        "logs_asked": 2,
        "check": {
            "wells": 10,
            "rows": 100,
            "right": 0.7,
            "map_right": 0.5,
            "surface_right": 0.4,
            "commonest_right": 0.3,
        },
        "columns": [_column(), None],
    } | figures


def test_a_composition_is_whole_and_says_what_it_rests_on() -> None:
    Composition.model_validate(_composition()).fits([True, False], 2)
    for wrong in (
        _column(right=[0.8]),
        _column(right=[1.2, 0.5]),
        _column(first_share=[1.7, 0.5]),
        _column(second_share=[0.9, 0.3]),
        _column(nearest_log_m=None),
    ):
        with pytest.raises(ValidationError):
            CompositionColumn.model_validate(wrong)
    for wrong in (
        _composition(logs_used=3),
        _composition(logs_used=0),
        _composition(columns=[_column(first=[5, 1])]),
        _composition(groups=[{"index": i, "id": "x", "water": "rare"} for i in (1, 0)]),
        _composition(label="measured"),
        _composition(sure_right=0.4),
    ):
        with pytest.raises(ValidationError):
            Composition.model_validate(wrong)
    whole = Composition.model_validate(_composition())
    with pytest.raises(ValueError, match="column for each"):
        whole.fits([True, True], 2)
    with pytest.raises(ValueError, match="row for each"):
        whole.fits([True, False], 3)
    with pytest.raises(ValidationError):
        LogStretch(top_m=5, bottom_m=5, text="", age=None, groups=())


# ── The service ────────────────────────────────────────────────────────────────────────

LINE = {"start": [-3.7118, 40.42], "end": [-3.6882, 40.42]}


async def _section(settings: Settings, root: Path, spain: FakeSpain) -> dict[str, Any]:
    async with serve(settings, root, spain) as client:
        answer = await client.post("/api/section", json=LINE)
    assert answer.status_code == 200
    body: dict[str, Any] = answer.json()
    return body


async def test_a_section_draws_on_the_log_of_a_near_borehole(
    settings: Settings, tmp_path: Path
) -> None:
    body = await _section(settings, tmp_path, FakeSpain())
    composition = body["composition"]
    assert composition["label"] == "estimate"
    assert (composition["logs_used"], composition["logs_asked"]) == (1, 1)
    assert "borehole_logs" in body["sources"]
    assert not {"no_borehole_logs", "logs_incomplete"} & set(body["gaps"])
    [borehole] = body["boreholes"]
    assert [(s["top_m"], s["bottom_m"], s["text"]) for s in borehole["log"]] == [
        (0, 40, "Gravas y arenas"),
        (40, 90, "Arcillas"),
        (90, 120, "Calizas"),
    ]
    ids = [g["id"] for g in composition["groups"]]
    # Beside the borehole the estimate is what it crossed, and below it only the map speaks.
    beside = min(
        range(len(body["columns"])),
        key=lambda i: abs(body["columns"][i]["distance_m"] - borehole["distance_m"]),
    )
    column = composition["columns"][beside]
    rows = [ids[g] for g in column["first"]]
    assert rows[:12] == ["coarse"] * 4 + ["fine"] * 5 + ["carbonate"] * 3
    assert column["logs"][:13] == [1] * 12 + [0]
    assert column["nearest_log_m"] < 50
    assert len(composition["columns"]) == len(body["columns"])


async def test_without_logs_the_map_alone_speaks_and_the_page_says_so(
    settings: Settings, tmp_path: Path
) -> None:
    body = await _section(settings, tmp_path, FakeSpain(logs=False))
    assert body["composition"]["logs_used"] == 0
    assert body["boreholes"][0]["log"] == []
    assert "no_borehole_logs" in body["gaps"]
    assert "logs_incomplete" not in body["gaps"]
    assert all(set(c["logs"]) == {0} for c in body["composition"]["columns"] if c)


@pytest.mark.parametrize(
    "spain",
    [
        lambda: FakeSpain(fail={"info.igme.es": 404}),
        lambda: FakeSpain(fail={"info.igme.es": 500}),
        lambda: FakeSpain(fail={"info.igme.es": 200}),  # not the expected JSON
        lambda: FakeSpain(timeout=frozenset({"info.igme.es"})),
    ],
    ids=["none", "error", "unreadable", "timeout"],
)
async def test_a_failing_log_service_never_fails_the_section(
    settings: Settings, tmp_path: Path, spain: Any, request: pytest.FixtureRequest
) -> None:
    body = await _section(settings, tmp_path, spain())
    assert "no_borehole_logs" in body["gaps"]
    absent = "none" in request.node.callspec.id
    assert ("logs_incomplete" in body["gaps"]) is not absent


async def test_the_time_budget_stops_the_reading(settings: Settings, tmp_path: Path) -> None:
    logs = settings.composition.logs.model_copy(update={"budget_s": 1e-9})
    hurried = settings.model_copy(
        update={"composition": settings.composition.model_copy(update={"logs": logs})}
    )
    body = await _section(hurried, tmp_path, FakeSpain())
    assert {"no_borehole_logs", "logs_incomplete"} <= set(body["gaps"])


async def test_a_well_without_its_id_is_never_asked_for(settings: Settings, tmp_path: Path) -> None:
    dataset = settings.national.datasets.water_points
    fields = settings.section.boreholes
    features = [
        {
            "geometry": {"type": "Point", "coordinates": [0, 0]},
            "properties": {
                dataset.kind_field: "Sondeo",
                fields.depth_field: 80,
                "HOJA": sheet,
                "Octante": 1,
                "PUNTO": "0001",
            },
        }
        for sheet in (None, "../x", "1005")
    ]
    points = borehole_points(features, settings)
    assert [p.id for p in points] == [None, None, "1005-1-0001"]
    spain = FakeSpain()
    async with CatalogueClient(settings.sources, "test", spain.transport()) as client:
        reader = LogReader(client, settings, FileCache(tmp_path), utc_now)
        logs = await reader.near(points, (0, 0, 1, 1))
    assert (logs.asked, logs.complete) == (1, True)
    assert [r.url.path.rsplit("/", 1)[-1] for r in spain.requests] == ["1005-1-0001"]


# ── The check command ──────────────────────────────────────────────────────────────────


async def test_the_sample_reads_a_cluster_per_square(settings: Settings, tmp_path: Path) -> None:
    spain = FakeSpain()
    said: list[str] = []
    async with CatalogueClient(settings.sources, "test", spain.transport()) as client:
        service = CompositionCheckService(client, settings, FileCache(tmp_path))
        sample = await service.sample(1, said.append)
    # The synthetic inventory puts its one borehole with a log in every square asked.
    assert sample.failed == 0
    assert sample.asked == len(sample.wells) > 0
    assert said
    assert service.measure(sample).wells == len(sample.wells)
    limestone = _index(settings.composition, "carbonate")
    assert {w.surface for w in sample.wells} != {()}
    assert all((w.well.rows[:4, limestone] == 0).all() for w in sample.wells)


async def test_the_sample_takes_in_every_old_borehole_of_the_square(
    settings: Settings, tmp_path: Path
) -> None:
    async with CatalogueClient(
        settings.sources, "test", FakeSpain(iryda=True).transport()
    ) as client:
        service = CompositionCheckService(client, _coarse(settings), FileCache(tmp_path))
        sample = await service.sample(1000, lambda _: None)
    # One with layers in each square; the one whose sheet has none is left out.
    old = [w for w in sample.wells if w.iryda]
    assert len(old) == len(sample.wells) - len(old) > 0
    assert sample.failed == 0
    coarse = _index(settings.composition, "coarse")
    assert all(w.well.rows[0, coarse] == 1 and w.surface for w in old)


@pytest.mark.parametrize(
    ("spain", "failed"),
    [
        (lambda: FakeSpain(logs=False), False),
        (lambda: FakeSpain(fail={"info.igme.es": 500}), True),
        (lambda: FakeSpain(fail={"mapas.igme.es": 500}), True),
    ],
)
async def test_a_sample_leaves_out_what_does_not_answer(
    settings: Settings, tmp_path: Path, spain: Any, failed: bool
) -> None:
    async with CatalogueClient(settings.sources, "test", spain().transport()) as client:
        service = CompositionCheckService(client, _coarse(settings), FileCache(tmp_path))
        sample = await service.sample(1000, lambda _: None)
    assert sample.wells == []
    assert (sample.failed > 0) is failed


def _coarse(settings: Settings) -> Settings:
    """Spain in a handful of squares, for a test that goes over them all."""
    calibration = settings.composition.calibration.model_copy(update={"block_m": 700_000.0})
    composition = settings.composition.model_copy(update={"calibration": calibration})
    return settings.model_copy(update={"composition": composition})


@pytest.mark.parametrize(("logs", "code"), [(True, 0), (False, 1)])
def test_the_command_prints_the_figures_to_paste(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    logs: bool,
    code: int,
) -> None:
    settings = _coarse(load_settings())
    store = settings.store.model_copy(update={"cache_dir": tmp_path})
    settings = settings.model_copy(update={"store": store})
    monkeypatch.setattr("subphora.__main__.load_settings", lambda *_a, **_k: settings)
    real = CatalogueClient
    monkeypatch.setattr(
        "subphora.__main__.CatalogueClient",
        lambda sources, version: real(sources, version, FakeSpain(logs=logs).transport()),
    )
    assert main(["composition", "check", "--wells", "1"]) == code
    printed = capsys.readouterr().out
    if logs:
        assert "the most probable material was there" in printed
        figures = printed.split("composition.yaml:\n", 1)[1]
        assert set(yaml.safe_load(figures)) == {
            "table",
            "regions",
            "reliability",
            "map_reliability",
            "check",
        }
    else:
        assert "FAILED" in printed
