# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The old boreholes of the land-reform institute (IRYDA, decision 0068): the parser of their
sheets, their logs beside the inventory's in the composition, the facts the detailed map
lists, and the test of the order of the grounds with their pumping tests (decision 0069), on
the synthetic Spain; and every way the archive fails, none of which fails a page."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from subphora.__main__ import main
from subphora.config import Settings, load_settings
from subphora.config.comparison import GroundTested
from subphora.config.views import MeasuredShare
from subphora.domain.old_boreholes import OldBorehole, OldBoreholes, Outcome
from subphora.domain.views import ChanceKind
from subphora.geo.raster import Geometry
from subphora.model.ground_check import (
    ComparedBorehole,
    DrilledBorehole,
    found_shares,
    ground_pairs,
)
from subphora.model.section import BoreholePoint
from subphora.model.views import chance_kind
from subphora.services.composition import Logs
from subphora.services.iryda import IrydaRead, IrydaReader, joined, land_gap, old_boreholes, outcome
from subphora.sources import CatalogueClient
from subphora.sources.borehole_logs import LogRecord
from subphora.sources.boundaries import BoundaryParseError
from subphora.sources.iryda import PumpingTest, Sheet, parse_sheet
from subphora.sources.national import Page
from subphora.store import FileCache
from subphora.store.file_cache import utc_now
from tests.national_support import IRYDA_SHEET, FakeSpain
from tests.parcel_support import parcel_settings, point_area, serve
from tests.unit.test_parcel_jobs import analyse

CRS = "EPSG:25830"
BOX = (440_000.0, 4_474_000.0, 440_100.0, 4_474_100.0)
LINE = {"start": [-3.7118, 40.42], "end": [-3.6882, 40.42]}


def _square(west: float, south: float, side: float) -> Geometry:
    east, north = west + side, south + side
    ring = [(west, south), (east, south), (east, north), (west, north), (west, south)]
    return {"type": "Polygon", "coordinates": [ring]}


LAND = [_square(BOX[0], BOX[1], 100)]


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


# ── The sheet ──────────────────────────────────────────────────────────────────────────


def test_a_sheet_gives_its_layers_its_remark_and_its_pumping_test() -> None:
    sheet = parse_sheet(IRYDA_SHEET.read_bytes())
    assert sheet.layers == (
        LogRecord(0, 10.5, "ARENAS Y GRAVAS", None),
        LogRecord(10.5, 25, "MARGAS", None),
    )
    [test] = sheet.tests
    assert (test.flow_l_s, test.year) == (15.5, 1966)
    assert test.drawdown_m == pytest.approx(4.8)
    # A word the old sheet broke at the end of a line is whole again.
    assert sheet.remark is not None
    assert "CORRESPONDEN A TUBERIA" in sheet.remark


def _page(layers: str = "", tests: str = "") -> bytes:
    return (
        f"<h4>Datos técnicos del sondeo</h4><h4>Litologías</h4><table>{layers}</table>"
        f"<h4>Ensayos de bombeo</h4>{tests}"
    ).encode()


def _row(*cells: str) -> str:
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


def test_layers_without_depths_and_tests_that_say_nothing_are_left_out() -> None:
    layers = _row("0", "", "ARCILLA") + _row("5", "5", "ARENA") + _row("0", "3", "GRAVI- LLAS")
    pairs = "<dt>Nivel estático:</dt><dd>10</dd><dt>Fecha ensayo:</dt><dd>01/01/0001</dd>"
    steps = (
        _row("1", "60", "20", "14", "", "")
        + _row("2", "60", "0", "14", "", "")  # no flow
        + _row("3", "60", "20", "10", "", "")  # the water did not fall
        + _row("4", "60", "20", "", "", "")
    )
    unlevelled = "<dt>Nivel estático:</dt><dd></dd>" + _row("1", "60", "9", "14", "", "")
    sheet = parse_sheet(_page(layers, pairs + steps + unlevelled))
    assert [r.text for r in sheet.layers] == ["GRAVILLAS"]
    # The archive's blank date is the year 1.
    assert sheet.tests == (PumpingTest(20, 4, None),)
    assert sheet.remark is None


def test_an_error_page_is_not_a_sheet() -> None:
    with pytest.raises(BoundaryParseError, match="not a borehole's sheet"):
        parse_sheet(b"<html><h1>Error</h1></html>")


# ── The reader ─────────────────────────────────────────────────────────────────────────


async def _near(settings: Settings, root: Path, spain: FakeSpain, count: int = 5) -> IrydaRead:
    async with CatalogueClient(settings.sources, "test", spain.transport()) as client:
        reader = IrydaReader(client, settings, FileCache(root), utc_now)
        return await reader.near(BOX, CRS, count)


async def test_the_nearest_boreholes_are_read_with_what_the_index_says(
    settings: Settings, tmp_path: Path
) -> None:
    read = await _near(settings, tmp_path, FakeSpain(iryda=True))
    assert read.complete
    first, second = read.boreholes  # the third is too shallow
    assert (first.point.id, first.place, first.year) == ("iryda-1202", "LA VEGA", 1966)
    assert (first.point.depth_m, first.point.ground_m) == (25, None)  # 0 is a blank
    assert (second.point.id, second.place, second.year) == ("iryda-7", None, None)
    assert set(read.sheets) == {"iryda-1202", "iryda-7"}
    only = await _near(settings, tmp_path, FakeSpain(iryda=True), count=1)
    assert set(only.sheets) == {"iryda-1202"}


async def test_boreholes_at_a_stand_in_for_a_lost_position_are_not_read(
    settings: Settings, tmp_path: Path
) -> None:
    # Five share a point nearer than any other: none is read. Were six needed, all would be.
    read = await _near(settings, tmp_path, FakeSpain(iryda=True), count=9)
    assert set(read.sheets) == {"iryda-1202", "iryda-7"}
    iryda = settings.composition.iryda.model_copy(update={"placeholder_from": 6})
    composition = settings.composition.model_copy(update={"iryda": iryda})
    lax = settings.model_copy(update={"composition": composition})
    assert len((await _near(lax, tmp_path, FakeSpain(iryda=True), count=9)).boreholes) == 7


@pytest.mark.parametrize(
    "spain",
    [
        lambda: FakeSpain(iryda=True, fail={"mapas.igme.es": 500}),
        lambda: FakeSpain(iryda=True, fail={"info.igme.es": 500}),
        lambda: FakeSpain(iryda=True, fail={"info.igme.es": 200}),  # not a sheet
        lambda: FakeSpain(iryda=True, timeout=frozenset({"info.igme.es"})),
    ],
    ids=["no index", "no sheet", "not a sheet", "timeout"],
)
async def test_an_archive_that_fails_is_said_and_never_raised(
    settings: Settings, tmp_path: Path, spain: Any
) -> None:
    read = await _near(settings, tmp_path, spain())
    assert not read.complete
    assert read.sheets == {}
    facts = old_boreholes(read, LAND, settings)
    assert (facts.complete, facts.provenance, facts.boreholes) == (False, None, ())


async def test_an_index_cut_short_is_not_taken_as_whole(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The layer cannot page: an answer that says there are more is a failure, not a list.
    monkeypatch.setattr("subphora.services.inputs.parse_arcgis_page", lambda _: Page([], True))
    assert not (await _near(settings, tmp_path, FakeSpain(iryda=True))).complete


async def test_the_time_budget_stops_the_reading(settings: Settings, tmp_path: Path) -> None:
    logs = settings.composition.logs.model_copy(update={"budget_s": 1e-9})
    composition = settings.composition.model_copy(update={"logs": logs})
    hurried = settings.model_copy(update={"composition": composition})
    assert not (await _near(hurried, tmp_path, FakeSpain(iryda=True))).complete


# ── Beside the inventory's logs ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("dx", "depth", "logged", "kept"),
    [
        (300, 25.5, True, False),  # as deep and near: the same borehole
        (300, 25.5, False, True),  # the inventory has no log for it: this one is the only
        (300, 40, True, True),
        (600, 25.5, True, True),
    ],
)
async def test_a_borehole_of_both_archives_counts_once(
    settings: Settings, tmp_path: Path, dx: float, depth: float, logged: bool, kept: bool
) -> None:
    read = await _near(settings, tmp_path, FakeSpain(iryda=True))
    at = read.boreholes[0].point
    own = BoreholePoint(at.x + dx, at.y, "Sondeo", depth, None, id="1-1-1")
    layers = (LogRecord(0, 25, "Gravas", None),) if logged else ()
    logs, points = joined(Logs(1, {"1-1-1": layers}), [own], read, settings)
    assert ("iryda-1202" in logs.layers) is kept
    assert ("iryda-1202" in {p.id for p in points}) is kept
    assert logs.asked == len(points) == (3 if kept else 2)
    assert logs.complete


async def test_a_section_draws_on_the_old_boreholes_too(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path, FakeSpain(iryda=True)) as client:
        body = (await client.post("/api/section", json=LINE)).json()
    composition = body["composition"]
    assert (composition["logs_used"], composition["logs_asked"]) == (2, 3)
    assert body["sources"]["iryda"]["service_id"] == "igme-iryda"
    assert ["ARENAS Y GRAVAS", "MARGAS"] in [
        [s["text"] for s in b["log"]] for b in body["boreholes"]
    ]
    assert "logs_incomplete" not in body["gaps"]


# ── The facts of the detailed map ──────────────────────────────────────────────────────


async def test_the_detailed_map_lists_the_old_boreholes_near(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path, FakeSpain(iryda=True)) as client:
        _, body = await analyse(client, point_area())
    found = body["job"]["analysis"]["old_boreholes"]
    assert found["complete"]
    assert found["provenance"]["service_id"] == "igme-iryda"
    first, second = found["boreholes"]
    assert first["place"] == "LA VEGA"
    assert first["test"]["flow_l_s"] == 15.5
    assert second["test"] is None
    assert first["distance_m"] < second["distance_m"]


async def test_the_detailed_map_stands_without_the_archive(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path, FakeSpain(timeout=frozenset({"info.igme.es"}))) as client:
        _, body = await analyse(client, point_area())
    assert body["job"]["state"] == "done"
    # The index answered that there is none: nothing is missing.
    assert body["job"]["analysis"]["old_boreholes"]["complete"]


async def test_a_level_below_the_borehole_is_not_a_test(settings: Settings, tmp_path: Path) -> None:
    read = await _near(settings, tmp_path, FakeSpain(iryda=True))
    sheet = read.sheets["iryda-1202"]
    absurd = PumpingTest(90, 813, 1960)
    read.sheets["iryda-1202"] = Sheet(sheet.layers, sheet.remark, (absurd, *sheet.tests))
    first = old_boreholes(read, LAND, settings).boreholes[0]
    assert first.test is not None
    assert first.test.flow_l_s == 15.5


async def test_a_borehole_that_says_something_is_listed_before_a_nearer_one(
    settings: Settings, tmp_path: Path
) -> None:
    read = await _near(settings, tmp_path, FakeSpain(iryda=True))
    first, second = read.boreholes
    read.sheets["iryda-1202"], read.sheets["iryda-7"] = (
        read.sheets["iryda-7"],
        read.sheets["iryda-1202"],
    )
    iryda = settings.composition.iryda.model_copy(update={"listed": 1})
    composition = settings.composition.model_copy(update={"iryda": iryda})
    short = settings.model_copy(update={"composition": composition})
    assert [b.id for b in old_boreholes(read, LAND, short).boreholes] == [second.point.id]
    both = old_boreholes(read, LAND, settings).boreholes
    assert [b.id for b in both] == [first.point.id, second.point.id]


def test_the_distance_is_to_the_land_and_not_to_the_box_around_it() -> None:
    apart = [_square(0, 0, 100), _square(1000, 1000, 100)]
    assert land_gap(50, 50, apart) == 0
    assert land_gap(1000, 100, apart) == pytest.approx(900)  # inside the box of both
    assert land_gap(130, 140, apart) == pytest.approx(50)  # from a corner
    hole = [_square(0, 0, 100)]
    hole[0]["coordinates"].append(_square(40, 40, 20)["coordinates"][0])
    assert land_gap(50, 50, hole) == pytest.approx(10)


async def test_one_near_the_box_but_far_from_the_land_is_left_out(
    settings: Settings, tmp_path: Path
) -> None:
    read = await _near(settings, tmp_path, FakeSpain(iryda=True))
    far = [_square(BOX[0] + 50_000, BOX[1], 100)]
    facts = old_boreholes(read, far, settings)
    assert facts.complete
    assert facts.boreholes == ()


def test_the_facts_are_consistent() -> None:
    far = {"id": "a", "place": None, "distance_m": 9.0, "depth_m": 20, "year": None}
    borehole = OldBorehole.model_validate({**far, "remark": None, "test": None})
    for wrong in (
        {"searched_m": 10, "provenance": None},  # facts without their source
        {"searched_m": 5, "provenance": _PROVENANCE},  # beyond the search
    ):
        with pytest.raises(ValidationError):
            OldBoreholes.model_validate({**wrong, "complete": True, "boreholes": (borehole,)})


_PROVENANCE = {
    "service_id": "igme-iryda",
    "publisher": "IGME",
    "attribution": "IGME",
    "retrieved_at": "2026-12-25T00:00:00Z",
}


# ── The order of the grounds against the pumping tests ─────────────────────────────────


def _pairs(boreholes: list[ComparedBorehole], gap: float = 0.25) -> Any:
    return ground_pairs(boreholes, (50, 2000), gap, 50_000, 0.95, 200, 1)


def test_only_near_boreholes_on_different_grounds_are_compared() -> None:
    clay, gravel = 0.1, 0.9
    boreholes = [
        ComparedBorehole(0, 0, clay, 1.0),
        ComparedBorehole(1000, 0, gravel, 5.0),  # with the clay: right
        ComparedBorehole(1010, 0, clay, 9.0),  # 10 m from the gravel: the same place
        ComparedBorehole(500, 0, 0.2, 7.0),  # against the gravel: wrong
        ComparedBorehole(9000, 0, gravel, 0.1),  # too far from all
    ]
    found = _pairs(boreholes)
    assert (found.boreholes, found.pairs, found.right) == (5, 2, 0.5)
    assert _pairs(boreholes, gap=0.95) is None
    assert _pairs([]) is None


def test_the_interval_draws_whole_squares_again() -> None:
    def valley(k: int, right: bool) -> list[ComparedBorehole]:
        x = k * 50_000.0 + 100
        better, worse = (5.0, 1.0) if right else (1.0, 5.0)
        return [ComparedBorehole(x, 0, 0.9, better), ComparedBorehole(x + 500, 0, 0.1, worse)]

    mixed = _pairs([b for k in range(10) for b in valley(k, k < 6)])
    assert mixed.right == pytest.approx(0.6)
    assert mixed.low < 0.5 < mixed.high
    sure = _pairs([b for k in range(10) for b in valley(k, True)])
    assert (sure.low, sure.right, sure.high) == (1, 1, 1)


def test_the_tested_figures_are_in_order(settings: Settings) -> None:
    tested = settings.comparison.ground.tested
    with pytest.raises(ValidationError, match="low, right, high"):
        GroundTested.model_validate({**tested.model_dump(), "low": tested.right + 0.1})


def test_the_share_that_found_water_is_counted_on_each_kind_of_ground() -> None:
    def bore(k: int, water: float | None, found: bool) -> DrilledBorehole:
        return DrilledBorehole(k * 50_000.0, 0, True, water, found)

    boreholes = [
        *(bore(k, 0.9, k < 3) for k in range(4)),
        *(bore(k, 0.2, k < 1) for k in range(2)),
        # Over a body on ground the map does not name: not counted.
        bore(0, None, False),
    ]
    shares = found_shares(
        boreholes, lambda b: chance_kind(b.on_body, b.water_class, 0.7), 50_000, 0.95, 200, 1
    )
    assert set(shares) == {ChanceKind.EASY, ChanceKind.OTHER}
    easy = shares[ChanceKind.EASY]
    assert (easy.boreholes, easy.share) == (4, 0.75)
    assert easy.low < easy.share < easy.high
    assert shares[ChanceKind.OTHER].share == 0.5


# ── Whether a borehole found water ─────────────────────────────────────────────────────


def _sheet(remark: str | None = None, **told: Any) -> Sheet:
    return Sheet(**{"layers": (), "tests": (), "remark": remark, **told})


@pytest.mark.parametrize(
    ("sheet", "found"),
    [
        (_sheet("Sondeo NULO"), Outcome.NOT_FOUND),
        (_sheet("AGUA SALADA", cased=True, level_m=4.0), Outcome.NOT_FOUND),
        # The failure is told before any test; its denial is not one.
        (_sheet("SECO", tests=(PumpingTest(20, 5, 1966),)), Outcome.NOT_FOUND),
        (_sheet("NO ESTA SECO", cased=True, level_m=4.0), Outcome.FOUND),
        (_sheet(tests=(PumpingTest(20, 5, 1966),)), Outcome.FOUND),
        (_sheet(tests=(PumpingTest(0.4, 5, 1966),)), Outcome.NOT_FOUND),
        (_sheet("Q = 0,5 l/s", cased=True), Outcome.NOT_FOUND),
        (_sheet("Q = 12,5 l/s"), Outcome.FOUND),
        (_sheet("SURGENTE"), Outcome.FOUND),
        (_sheet(cased=True, level_m=12.0), Outcome.FOUND),
        # Lined without a level, or pumped without a figure: the sheet does not tell.
        (_sheet(cased=True), Outcome.UNCLEAR),
        (_sheet(pumped=True), Outcome.UNCLEAR),
        # Left bare and never pumped: nobody wanted its water.
        (_sheet(), Outcome.NOT_FOUND),
    ],
)
def test_a_sheet_tells_whether_water_was_found(
    settings: Settings, sheet: Sheet, found: Outcome
) -> None:
    assert outcome(sheet, 60, settings.composition.iryda.outcome) is found


@pytest.mark.parametrize(
    ("spain", "said"),
    [
        (lambda: FakeSpain(iryda=True), "no two boreholes"),
        (lambda: FakeSpain(iryda=True, fail={"info.igme.es": 500}), "got no answer"),
        (lambda: FakeSpain(fail={"mapas.igme.es": 500}), "got no answer"),
    ],
)
def test_the_command_says_when_there_is_nothing_to_compare(
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    spain: Any,
    said: str,
) -> None:
    _command(tmp_path, monkeypatch, spain(), block_m=700_000.0)
    assert main(["comparison", "check"]) == 1
    printed = capsys.readouterr().out
    assert said in printed
    assert "FAILED" in printed


def test_the_command_prints_the_figures_to_paste(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _command(tmp_path, monkeypatch, FakeSpain(iryda=True), block_m=700_000.0)
    near = [ComparedBorehole(0, 0, 0.1, 1), ComparedBorehole(900, 0, 0.9, 2)]
    monkeypatch.setattr(
        "subphora.services.ground_check.ground_pairs",
        lambda _found, *rest: ground_pairs(near, *rest),
    )
    assert main(["comparison", "check"]) == 0
    printed = capsys.readouterr().out
    assert "the better ground gave more water 100% of the time" in printed
    assert "the better ground was the one with water 100% of the time" in printed
    tested, rest = printed.split("ground.tested:\n", 1)[1].split("1 pairs up to", 1)
    found, shares = rest.split("ground.found:\n", 1)[1].split("# for config", 1)
    expected = {"boreholes": 2, "pairs": 1, "right": 1, "low": 1, "high": 1}
    assert [yaml.safe_load(figures) for figures in (tested, found)] == [expected, expected]
    # The lines the chance view keeps, as its configuration reads them.
    kinds = yaml.safe_load(shares.split("\n", 1)[1])
    assert kinds
    for kind, share in kinds.items():
        assert ChanceKind(kind)
        MeasuredShare.model_validate(share)


def _command(root: Path, monkeypatch: pytest.MonkeyPatch, spain: FakeSpain, block_m: float) -> None:
    settings = load_settings()
    calibration = settings.composition.calibration.model_copy(update={"block_m": block_m})
    settings = settings.model_copy(
        update={
            "composition": settings.composition.model_copy(update={"calibration": calibration}),
            "store": settings.store.model_copy(update={"cache_dir": root}),
        }
    )
    monkeypatch.setattr("subphora.__main__.load_settings", lambda *_a, **_k: settings)
    real = CatalogueClient
    monkeypatch.setattr(
        "subphora.__main__.CatalogueClient",
        lambda sources, version: real(sources, version, spain.transport()),
    )
