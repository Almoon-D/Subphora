# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The depth to water from the inventory's old wells (decision 0063): IGME's readings, the
estimate at a spot and over a grid, piezometers coming first, and the service on the synthetic
Spain: the detailed map, a tap, a section, a block and the report resting on old wells, the
answers that fail or come late, and the check on real piezometers."""

import json
import math
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from pydantic import ValidationError

from subphora.__main__ import main
from subphora.config import Settings, load_settings
from subphora.config.depth import OldWellsSettings
from subphora.domain.depth import DepthEstimate, DepthUnknown, LevelsSource, OldWellsUsed
from subphora.domain.old_wells import OldWell, OldWellLevels
from subphora.domain.piezometry import PiezometryDataset
from subphora.domain.provenance import Provenance
from subphora.model import PiezometerPoint, depth_at
from subphora.model.depth import depth_grid
from subphora.model.old_wells import old_well_depths
from subphora.services.old_wells import OldWellReader, OldWellsCheckService
from subphora.sources import CatalogueClient
from subphora.sources.borehole_logs import parse_levels
from subphora.sources.boundaries import BoundaryParseError
from subphora.store import FileCache
from subphora.store.parcels import old_wells_path, read_old_wells, write_old_wells
from subphora.store.piezometry import read_piezometry, write_piezometry
from tests.national_support import FakeSpain
from tests.parcel_support import parcel_settings, point_area, serve, write_levels
from tests.unit.test_parcel_jobs import analyse
from tests.unit.test_report import pdf_text

LON, LAT = -3.70, 40.42
BODY = ("ES030MSBT000", "Synthetic body")
IGME = Provenance(
    service_id="igme-boreholes",
    publisher="IGME",
    attribution="IGME-CSIC",
    retrieved_at=datetime(2026, 12, 25, tzinfo=UTC),
)


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


# ── The readings ───────────────────────────────────────────────────────────────────────


def _answer(*rows: dict[str, Any]) -> bytes:
    return json.dumps({"result": list(rows)}).encode()


def test_readings_come_oldest_first_and_only_those_at_rest_with_a_date_and_a_depth() -> None:
    readings = parse_levels(
        _answer(
            {"fechaPz": "1978-06-02T00:00:00", "nivelpzM": 12.5, "durbombeo": None},
            {"fechaPz": "1971-01-20T00:00:00", "nivelpzM": 10},
            {"fechaPz": "1979-01-01T00:00:00", "nivelpzM": 80, "durbombeo": 24},  # pumping
            {"fechaPz": None, "nivelpzM": 11},
            {"fechaPz": "no date", "nivelpzM": 11},
            {"fechaPz": "1980-01-01T00:00:00", "nivelpzM": None},
            {"fechaPz": "1980-01-01T00:00:00", "nivelpzM": -3},  # above the ground
        )
    )
    assert readings == ((date(1971, 1, 20), 10.0), (date(1978, 6, 2), 12.5))
    assert parse_levels(b"") == ()


@pytest.mark.parametrize("content", [b"<html>", b"[]", b'{"result": 3}', b'{"result": [1]}'])
def test_an_answer_that_is_not_the_readings_is_an_error(content: bytes) -> None:
    with pytest.raises(BoundaryParseError):
        parse_levels(content)


# ── The estimate ───────────────────────────────────────────────────────────────────────


def _well(
    x: float, depth_m: float, ground_m: float | None = 700, year: int = 1977, key: str = ""
) -> OldWell:
    return OldWell(id=key or f"1-1-{x:g}", x=x, y=0, ground_m=ground_m, depth_m=depth_m, year=year)


def _at(settings: OldWellsSettings, wells: list[OldWell], ground: float = 700) -> Any:
    return old_well_depths(np.array([0.0]), np.array([0.0]), np.array([ground]), wells, settings)


def test_the_estimate_is_the_weighted_median_and_one_odd_well_does_not_move_it(
    settings: Settings,
) -> None:
    old = settings.piezometry.old_wells
    wells = [_well(1000, 20), _well(-1010, 21), _well(1020, 21), _well(900, 300)]
    found = _at(old, wells)
    assert found.depth[0] == 21
    assert found.nearest_m[0] == 900
    assert [i for i in found.used[0] if i >= 0] == [3, 0, 1, 2]
    allowed = old.range
    same = _at(old, [_well(1000, 20), _well(-1000, 20), _well(2000, 20)])
    assert same.depth[0] == 20
    # Wells that agree leave the base, the share of the depth and the distance.
    assert same.half[0] == pytest.approx(
        allowed.base_m + allowed.depth_share * 20 + allowed.growth_m_per_km
    )
    # Wells that do not agree widen it.
    assert _at(old, [_well(1000, 5), _well(-1000, 20), _well(2000, 60)]).half[0] > same.half[0]


def test_the_water_follows_the_land_in_part(settings: Settings) -> None:
    old = settings.piezometry.old_wells
    wells = [_well(1000, 20), _well(-1000, 20), _well(2000, 20)]
    # 50 m above the wells the water is deeper by what the land rises less what it follows.
    assert _at(old, wells, 750).depth[0] == pytest.approx(20 + (1 - old.relief) * 50)
    # Far below them it would be above the ground: at the surface, never negative.
    assert _at(old, wells, 600).depth[0] == 0
    # A well with no height keeps its depth.
    unknown = [_well(1000, 20, None), _well(-1000, 20, None), _well(2000, 20, None)]
    assert _at(old, unknown, 750).depth[0] == 20


def test_too_few_wells_or_too_far_or_no_ground_say_nothing(settings: Settings) -> None:
    old = settings.piezometry.old_wells
    few = [_well(100.0 * i, 20) for i in range(old.min_wells - 1)]
    enough = [*few, _well(500, 20)]
    beyond = [*few, _well(old.max_distance_m + 1, 20)]
    assert not math.isnan(_at(old, enough).depth[0])
    for wells, ground in ((few, 700), (beyond, 700), ([], 700), (enough, math.nan)):
        found = _at(old, wells, ground)
        assert math.isnan(found.depth[0])
        assert math.isnan(found.half[0])


# ── The depth at a spot ────────────────────────────────────────────────────────────────

SOURCE = LevelsSource(
    service_id="miteco-piezometry-db",
    publisher="MITECO",
    attribution="MITECO",
    file_name="basedatospiezometria.zip",
    sha256="0" * 64,
    imported_at=datetime(2026, 11, 26, tzinfo=UTC),
    levels_from=date(2020, 1, 1),
    levels_to=date(2024, 12, 31),
)


def _levels() -> OldWellLevels:
    return OldWellLevels(
        crs="EPSG:25830",
        provenance=IGME,
        wells=(_well(400, 20, year=1972), _well(-600, 22, year=1984), _well(900, 21)),
    )


def _piezometer(x: float) -> PiezometerPoint:
    return PiezometerPoint(
        x=x,
        y=0,
        body=BODY[0],
        level_m=650,
        low_m=649,
        high_m=651,
        ground_m=None,
        relief=0,
        sources=(SOURCE.service_id,),
    )


def _depth(
    settings: Settings,
    piezometers: list[PiezometerPoint],
    body: tuple[str, str] | None = BODY,
    imported: bool = True,
    ground: float = 700.0,
    old: OldWellLevels | None = None,
) -> DepthEstimate:
    return depth_at(
        0.0,
        0.0,
        ground,
        body,
        piezometers,
        settings.piezometry.water_table,
        False,
        {SOURCE.service_id: SOURCE} if imported else None,
        old=old or _levels(),
        old_settings=settings.piezometry.old_wells,
    )


@pytest.mark.parametrize("imported", [True, False])
def test_old_wells_stand_in_only_where_no_piezometer_is_near(
    settings: Settings, imported: bool
) -> None:
    result = _depth(settings, [], imported=imported)
    assert (result.state, result.sources, result.own_levels) == ("estimated", (), ())
    # Wells of 20, 22 and 21 m, 400, 600 and 900 m away: half the weight is reached at 21.
    assert result.depth_m == 21
    assert result.water_table is not None
    assert result.water_table.piezometers == 0
    assert result.water_table.elevation_m == 700 - result.depth_m
    assert result.old_wells == OldWellsUsed(
        wells=3, nearest_m=400, first_year=1972, last_year=1984, provenance=IGME
    )


def test_a_piezometer_near_enough_comes_first(settings: Settings) -> None:
    near = _depth(settings, [_piezometer(1000)])
    assert near.old_wells is None
    assert near.depth_m == 50
    far = _depth(settings, [_piezometer(settings.piezometry.water_table.max_distance_m + 1)])
    assert far.old_wells is not None


def test_old_wells_do_not_answer_where_the_place_itself_is_unknown(settings: Settings) -> None:
    assert _depth(settings, [], body=None).reason is DepthUnknown.OUTSIDE_BODIES
    assert _depth(settings, [], ground=math.nan).reason is DepthUnknown.NO_GROUND_ELEVATION
    assert _depth(settings, [], body=None, imported=False).reason is DepthUnknown.NOT_IMPORTED
    alone = OldWellLevels(crs="EPSG:25830", provenance=IGME, wells=(_well(400, 20),))
    assert _depth(settings, [], old=alone).reason is DepthUnknown.NO_PIEZOMETER_NEARBY
    assert _depth(settings, [], old=alone, imported=False).reason is DepthUnknown.NOT_IMPORTED


def test_the_grid_says_the_same_as_each_spot(settings: Settings) -> None:
    piezometry = settings.piezometry
    # The piezometer reaches the west cells, the old wells the rest; the last column lies
    # outside every body and one cell has no ground.
    reach = piezometry.water_table.max_distance_m
    piezometers = [_piezometer(-reach)]
    xs, ys = np.meshgrid(np.array([-900.0, -300.0, 300.0, 900.0]), np.array([0.0, 500.0]))
    ground = np.array([[700, 710, 690, 700], [705, 715, np.nan, 700]], dtype=np.float32)
    codes = np.array([[0, 0, 0, -1], [0, 0, 0, -1]], dtype=np.float32)
    grid = depth_grid(
        xs,
        ys,
        ground,
        codes,
        [BODY[0]],
        piezometers,
        piezometry.water_table,
        _levels(),
        piezometry.old_wells,
    )
    seen = set()
    for at in np.ndindex(ground.shape):
        spot = depth_at(
            float(xs[at]),
            float(ys[at]),
            float(ground[at]),
            BODY if codes[at] >= 0 else None,
            piezometers,
            piezometry.water_table,
            False,
            {SOURCE.service_id: SOURCE},
            old=_levels(),
            old_settings=piezometry.old_wells,
        )
        seen.add((spot.state, spot.old_wells is not None))
        for values, figure in ((grid.depth, spot.depth_m), (grid.low, spot.low_m)):
            expected = math.nan if figure is None else figure
            assert float(values[at]) == pytest.approx(expected, abs=1e-3, nan_ok=True)
        expected = math.nan if spot.high_m is None else spot.high_m
        assert float(grid.high[at]) == pytest.approx(expected, abs=1e-3, nan_ok=True)
    assert seen == {("estimated", False), ("estimated", True), ("unknown", False)}


def test_a_depth_names_piezometers_or_old_wells_never_both(settings: Settings) -> None:
    body = _depth(settings, []).model_dump()
    with pytest.raises(ValidationError, match="not both"):
        DepthEstimate.model_validate({**body, "sources": [SOURCE.model_dump()]})
    with pytest.raises(ValidationError, match="every figure"):
        DepthEstimate.model_validate({**body, "old_wells": None})
    with pytest.raises(ValidationError, match="says why"):
        DepthEstimate.model_validate(
            {"state": "unknown", "reason": "not_imported", "old_wells": body["old_wells"]}
        )
    with pytest.raises(ValidationError, match="in order"):
        OldWellsUsed.model_validate({**body["old_wells"], "last_year": 1900})


def test_the_wells_wanted_used_and_asked_are_ordered(settings: Settings) -> None:
    old = settings.piezometry.old_wells
    with pytest.raises(ValidationError, match="min_wells"):
        OldWellsSettings.model_validate(old.model_dump() | {"ask": old.max_wells - 1})
    data = settings.model_dump()
    for wrong, message in (
        ({"service": "nowhere"}, "nowhere"),
        ({"max_distance_m": settings.parcel.water_points_radius_m + 1}, "water_points_radius_m"),
    ):
        changed = {**data["piezometry"], "old_wells": data["piezometry"]["old_wells"] | wrong}
        with pytest.raises(ValidationError, match=message):
            Settings.model_validate(data | {"piezometry": changed})


# ── In the app ─────────────────────────────────────────────────────────────────────────


async def _explain(client: httpx.AsyncClient, area_id: str) -> dict[str, Any]:
    answer = await client.get(f"/api/parcel/{area_id}/explain", params={"lon": LON, "lat": LAT})
    assert answer.status_code == 200
    depth: dict[str, Any] = answer.json()["depth"]["public"]
    return depth


async def test_the_map_the_tap_the_block_and_the_report_rest_on_the_same_old_wells(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path, FakeSpain(whole_body=True, old_levels=True)) as client:
        _, done = await analyse(client, point_area())
        area_id = done["job"]["id"]
        tap = await _explain(client, area_id)
        block = (await client.get(f"/api/parcel/{area_id}/block")).json()
        report = await client.get(f"/api/parcel/{area_id}/report.pdf")
    stored = read_old_wells(settings.parcel.jobs.output_path(tmp_path), area_id)
    assert stored is not None
    # The last years' readings at rest: not the ones of 1960, nor those taken pumping.
    assert [(w.depth_m, w.year) for w in stored.wells] == [(20, 1970), (22, 1971), (24, 1972)]
    analysis = done["job"]["analysis"]
    assert analysis["candidates"]
    for candidate in analysis["candidates"]:
        assert candidate["depth"]["state"] == "estimated"
        assert candidate["depth"]["old_wells"]["wells"] == 3
        assert candidate["depth"]["sources"] == []
    assert tap["old_wells"]["first_year"] == 1970
    assert tap["old_wells"]["provenance"]["service_id"] == "igme-boreholes"
    assert tap["water_table"]["piezometers"] == 0
    assert tap["low_m"] <= tap["depth_m"] <= tap["high_m"]
    waters = [c["water"] for c in block["columns"] if c["inside"]]
    assert {w["state"] for w in waters} == {"estimated"}
    assert {w["trend_reason"] for w in waters} != {None}
    assert "old_wells" in block["sources"]
    assert report.status_code == 200
    text = pdf_text(report.content)
    assert "3 pozos antiguos del inventario del IGME" in text
    assert "entre 1970 y 1972" in text


async def test_a_piezometer_nearby_leaves_the_old_wells_out_of_the_map(
    settings: Settings, tmp_path: Path
) -> None:
    write_levels(settings, tmp_path)
    async with serve(settings, tmp_path, FakeSpain(whole_body=True, old_levels=True)) as client:
        _, done = await analyse(client, point_area())
        tap = await _explain(client, done["job"]["id"])
    assert tap["old_wells"] is None
    assert tap["water_table"]["piezometers"] == 2
    for candidate in done["job"]["analysis"]["candidates"]:
        assert candidate["depth"]["old_wells"] is None


async def test_a_section_draws_the_water_from_old_wells(settings: Settings, tmp_path: Path) -> None:
    line = {"start": [-3.71, LAT], "end": [-3.69, LAT]}
    async with serve(settings, tmp_path, FakeSpain(whole_body=True, old_levels=True)) as client:
        body = (await client.post("/api/section", json=line)).json()
    assert {p["state"] for p in body["water_table"]} == {"estimated"}
    assert {p["water_table"]["piezometers"] for p in body["water_table"]} == {0}
    assert "old_wells" in body["sources"]
    assert "no_water_table" not in body["gaps"]
    assert body["levels"] == []


async def test_old_wells_that_do_not_answer_leave_the_depth_unknown_not_the_map(
    settings: Settings, tmp_path: Path
) -> None:
    for i, spain in enumerate(
        (
            FakeSpain(whole_body=True, old_levels=True, fail={"info.igme.es": 500}),
            FakeSpain(whole_body=True, old_levels=True, timeout=frozenset({"info.igme.es"})),
        )
    ):
        root = tmp_path / str(i)
        async with serve(settings, root, spain) as client:
            _, done = await analyse(client, point_area())
            tap = await _explain(client, done["job"]["id"])
        assert done["job"]["state"] == "done"
        assert (tap["state"], tap["reason"]) == ("unknown", "not_imported")


async def test_a_file_of_old_wells_that_cannot_be_read_is_reported(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path, FakeSpain(whole_body=True, old_levels=True)) as client:
        _, done = await analyse(client, point_area())
        area_id = done["job"]["id"]
        path = old_wells_path(settings.parcel.jobs.output_path(tmp_path), area_id)
        path.write_text("{}", encoding="utf-8")
        with pytest.raises(ValueError, match=path.name):
            read_old_wells(settings.parcel.jobs.output_path(tmp_path), area_id)
        answer = await client.get(f"/api/parcel/{area_id}/explain", params={"lon": LON, "lat": LAT})
    assert answer.status_code >= 400
    assert "code" in answer.json()


def test_an_earlier_try_s_wells_do_not_outlive_it(tmp_path: Path) -> None:
    write_old_wells(tmp_path, "area", _levels())
    assert read_old_wells(tmp_path, "area") == _levels()
    for _ in range(2):
        write_old_wells(tmp_path, "area", None)
        assert read_old_wells(tmp_path, "area") is None


def _features(*points: dict[str, Any]) -> list[dict[str, Any]]:
    blank = {"HOJA": "2021", "Octante": "7", "PUNTO": "0100", "COTA_msnm": 650}
    return [
        {"properties": {**blank, **p}, "geometry": {"type": "Point", "coordinates": [0, 0]}}
        for p in points
    ]


@pytest.mark.parametrize(
    ("point", "wells"),
    [
        ({"NATURALEZA": "Pozo"}, 1),
        ({"NATURALEZA": "Manantial"}, 0),  # a spring's level is not a well's
        ({"NATURALEZA": None}, 0),
        ({"NATURALEZA": "Pozo", "PUNTO": None}, 0),
        ({"NATURALEZA": "Pozo", "PUNTO": "0999"}, 0),  # no readings
    ],
)
async def test_only_wells_with_an_id_and_readings_are_used(
    settings: Settings, tmp_path: Path, point: dict[str, Any], wells: int
) -> None:
    kind = settings.national.datasets.water_points.kind_field
    point = {kind if k == "NATURALEZA" else k: v for k, v in point.items()}
    spain = FakeSpain(old_levels=True)
    async with CatalogueClient(settings.sources, "test", spain.transport()) as client:
        reader = OldWellReader(client, settings, FileCache(tmp_path))
        levels, read = await reader.near(_features(point), (0, 0, 0, 0), "EPSG:25830")
    assert (0 if levels is None else len(levels.wells)) == wells == len(read)


# ── The check on piezometers ───────────────────────────────────────────────────────────


def _with_ground(settings: Settings, root: Path) -> PiezometryDataset:
    """The synthetic levels, two of the three with their ground 20 and 600 m above them."""
    write_levels(settings, root)
    path = settings.piezometry.output_path(root)
    dataset = read_piezometry(path)
    assert dataset is not None
    first, second, third = dataset.piezometers
    changed = dataset.model_copy(
        update={
            "piezometers": (
                first.model_copy(update={"ground_m": first.level_m + 20}),
                second.model_copy(update={"ground_m": second.level_m + 600}),
                third,
            )
        }
    )
    write_piezometry(path, changed)
    return changed


async def test_the_check_says_how_many_piezometers_had_no_answer(
    settings: Settings, tmp_path: Path
) -> None:
    dataset = _with_ground(settings, tmp_path)
    spain = FakeSpain(old_levels=True, fail={"mapas.igme.es": 500})
    async with CatalogueClient(settings.sources, "test", spain.transport()) as client:
        service = OldWellsCheckService(client, settings, FileCache(tmp_path / "cache"))
        result = await service.check(dataset, 10, lambda _: None)
    assert (result.picked, result.failed, result.checks) == (2, 2, [])


def test_the_command_says_how_near_old_wells_come(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = load_settings()
    store = settings.store.model_copy(update={"cache_dir": tmp_path / "cache"})
    settings = settings.model_copy(update={"store": store})
    monkeypatch.setattr("subphora.__main__.load_settings", lambda *_a, **_k: settings)
    monkeypatch.setattr("subphora.config.REPO_ROOT", tmp_path)
    spain = FakeSpain(old_levels=True)
    real = CatalogueClient
    monkeypatch.setattr(
        "subphora.__main__.CatalogueClient",
        lambda sources, version: real(sources, version, spain.transport()),
    )
    command = ["piezometry", "check-old-wells", "--piezometers", "5"]
    assert main(command) == 1
    assert "run `subphora piezometry import`" in capsys.readouterr().out
    _with_ground(settings, tmp_path)
    assert main(command) == 0
    printed = capsys.readouterr().out
    assert "2 of 2 piezometers estimated from old wells alone" in printed
    # Wells 20 to 24 m deep hold a piezometer 20 m deep, not one 600 m deep.
    assert "all: 2 checked, the range held the level 50% of the time" in printed
    spain.old_levels = False
    store = settings.store.model_copy(update={"cache_dir": tmp_path / "other"})
    settings = settings.model_copy(update={"store": store})
    monkeypatch.setattr("subphora.__main__.load_settings", lambda *_a, **_k: settings)
    assert main(command) == 1
    assert "enough old wells" in capsys.readouterr().out
    settings.piezometry.output_path(tmp_path).write_text("{}")
    assert main(command) == 1
    assert "FAILED" in capsys.readouterr().out
