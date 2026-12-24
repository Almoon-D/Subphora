# Copyright (c) 2026 Almoon-D. All rights reserved.
"""AEMET's recent rainfall (decision 0045) from recorded answers: the parsers, a station's
year against its normal, the two-step build with its cache, limit and expired links, the
file on disk, the API and the command. No key and no network."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from subphora import __version__
from subphora.__main__ import main
from subphora.api import create_app
from subphora.config import Settings
from subphora.domain.provenance import Provenance
from subphora.domain.rainfall import MonthTotal, RainfallLayer, RainfallState, StationRainfall
from subphora.services.fetching import UpstreamFailure
from subphora.services.rainfall import (
    RainfallBuilder,
    rainfall_map,
    rainfall_path,
    read_rainfall,
    station_rainfall,
    write_rainfall,
    year_months,
)
from subphora.sources import CatalogueClient
from subphora.sources.aemet import (
    AemetAnswerError,
    AemetNoData,
    Station,
    data_refusal,
    data_url,
    degrees,
    parse_inventory,
    parse_monthly,
    parse_normal,
)
from subphora.store import FileCache
from tests.aemet_support import FIXTURES, FakeAemet
from tests.support import fast_settings, signed_in

KEY = "a.b.c"
TODAY = datetime(2026, 11, 28, 22, 0, tzinfo=UTC)
YEAR = year_months(date(2025, 10, 1))


def _read(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


@pytest.fixture
def settings() -> Settings:
    settings = fast_settings()
    rainfall = settings.national.context.rainfall.model_copy(
        update={"rate_limit_wait_s": 0, "server_error_wait_s": 0}
    )
    context = settings.national.context.model_copy(update={"rainfall": rainfall})
    national = settings.national.model_copy(update={"context": context})
    return settings.model_copy(update={"national": national})


# ── Parsers ───────────────────────────────────────────────────────────────────────────


def test_positions_read_degrees_minutes_seconds_and_hemisphere() -> None:
    assert degrees("402441N") == pytest.approx(40 + 24 / 60 + 41 / 3600)
    assert degrees("034040W") == pytest.approx(-(3 + 40 / 60 + 40 / 3600))
    assert degrees("152728W") == pytest.approx(-(15 + 27 / 60 + 28 / 3600))
    with pytest.raises(AemetAnswerError):
        degrees("40.41")


def test_the_inventory_keeps_every_station_with_a_position() -> None:
    stations = {s.id: s for s in parse_inventory(_read("inventory.json"))}
    assert sorted(stations) == ["3195", "6325O", "B013X", "C648N"]
    retiro = stations["3195"]
    assert (retiro.name, retiro.province, retiro.altitude_m) == ("MADRID, RETIRO", "MADRID", 667)
    assert stations["6325O"].name == "ALMERÍA AEROPUERTO"  # ISO-8859-15 read as such
    assert stations["C648N"].latitude == pytest.approx(27.9875, abs=1e-3)
    bad = '[{"indicativo": "X", "nombre": "N", "latitud": "40", "longitud": "034040W"}, 3]'
    assert parse_inventory(bad.encode()) == []


def test_monthly_totals_leave_the_year_rows_and_missing_months_out() -> None:
    totals = parse_monthly(_read("monthly_3195.json"))
    assert totals[2025, 10] == 32.9
    assert totals[2026, 9] == 3.4
    assert (2026, 11) not in totals  # published without p_mes: missing
    assert all(1 <= month <= 12 for _, month in totals)
    rows = '[{"fecha": "2026-1", "p_mes": "Ip"}, {"fecha": "2026-2", "p_mes": "n/d"}]'
    assert parse_monthly(rows.encode()) == {(2026, 1): 0.0}


def test_the_normal_is_the_annual_row_with_its_years() -> None:
    normal = parse_normal(_read("normals_3195.json"))
    assert normal is not None
    assert (normal.annual_mm, normal.years) == (416.8, 30)
    assert parse_normal(b'[{"mes": "13", "p_mes_md": "", "p_mes_n": "0"}]') is None
    assert parse_normal(b'[{"mes": "01", "p_mes_md": "30", "p_mes_n": "30"}]') is None


def test_the_first_step_names_the_data_or_says_there_are_none() -> None:
    assert data_url(_read("step_one.json")).startswith("https://opendata.aemet.es/opendata/sh/")
    with pytest.raises(AemetNoData):
        data_url(_read("no_data.json"))
    with pytest.raises(AemetAnswerError, match="401"):
        data_url(_read("bad_key.json"))
    with pytest.raises(AemetAnswerError, match="not JSON"):
        data_url(b"<html>")
    with pytest.raises(AemetAnswerError):
        data_url(b"[]")


def test_an_expired_data_link_is_told_from_data() -> None:
    assert data_refusal(_read("expired.json")) == "estado 404: datos expirados"
    assert data_refusal(_read("monthly_3195.json")) is None
    assert data_refusal(b"not json") is None
    with pytest.raises(AemetAnswerError, match="list"):
        parse_monthly(_read("expired.json"))


# ── A station's year ──────────────────────────────────────────────────────────────────


def _station() -> Station:
    return Station("3195", "MADRID, RETIRO", "MADRID", -3.678, 40.412, 667.0)


def test_a_complete_year_is_compared_with_the_normal() -> None:
    totals = parse_monthly(_read("monthly_3195.json"))
    normal = parse_normal(_read("normals_3195.json"))
    station = station_rainfall(_station(), YEAR, totals, normal, 20)
    assert station.state is RainfallState.COMPARED
    assert station.total_mm == 460.3
    assert station.percent_of_normal == pytest.approx(100 * 460.3 / 416.8)
    assert [m.month for m in station.months] == YEAR


def test_a_missing_month_leaves_the_year_uncomputed_never_filled_in() -> None:
    totals = parse_monthly(_read("monthly_3195.json"))
    del totals[2026, 3]
    station = station_rainfall(
        _station(), YEAR, totals, parse_normal(_read("normals_3195.json")), 20
    )
    assert station.state is RainfallState.INCOMPLETE_YEAR
    assert station.total_mm is None
    assert station.percent_of_normal is None
    assert [m.total_mm for m in station.months].count(None) == 1


def test_a_normal_with_too_few_years_is_not_used() -> None:
    totals = parse_monthly(_read("monthly_3195.json"))
    normal = parse_normal(_read("normals_3195.json"))
    station = station_rainfall(_station(), YEAR, totals, normal, 31)
    assert station.state is RainfallState.NO_NORMAL
    assert station.normal_mm is None
    assert station.total_mm == 460.3


def test_the_station_model_refuses_inconsistent_values() -> None:
    months = tuple(MonthTotal(month=m, total_mm=10.0) for m in YEAR)
    base = {
        "station": "X",
        "name": "N",
        "province": "P",
        "longitude": 0.0,
        "latitude": 40.0,
        "months": months,
        "total_mm": 120.0,
        "normal_mm": 240.0,
        "normal_years": 30,
        "percent_of_normal": 50.0,
        "state": RainfallState.COMPARED,
    }
    StationRainfall.model_validate(base)
    for change, message in (
        ({"total_mm": None}, "every month"),
        ({"total_mm": 100.0}, "sum of its months"),
        ({"normal_years": None}, "years behind it"),
        ({"percent_of_normal": None}, "needs the year's total"),
        ({"percent_of_normal": 60.0}, "over the normal"),
        ({"state": RainfallState.NO_NORMAL}, "is compared"),
    ):
        with pytest.raises(ValueError, match=message):
            StationRainfall.model_validate(base | change)


def test_the_hydrological_year_is_the_last_one_ended(settings: Settings) -> None:
    rainfall = settings.national.context.rainfall
    assert rainfall.hydrological_year(date(2026, 11, 28)) == (date(2025, 10, 1), date(2026, 9, 30))
    assert rainfall.hydrological_year(date(2026, 10, 1)) == (date(2025, 10, 1), date(2026, 9, 30))
    assert rainfall.hydrological_year(date(2026, 9, 30)) == (date(2024, 10, 1), date(2025, 9, 30))
    assert year_months(date(2025, 10, 1))[-1] == date(2026, 9, 1)


def test_the_layer_refuses_a_year_that_is_not_twelve_months() -> None:
    source = Provenance(
        service_id="aemet-opendata", publisher="AEMET", attribution="© AEMET", retrieved_at=TODAY
    )
    with pytest.raises(ValueError, match="twelve months"):
        RainfallLayer(
            first_month=date(2025, 10, 1),
            last_month=date(2026, 10, 1),
            built_at=TODAY,
            source=source,
            stations=(),
        )


# ── The build ─────────────────────────────────────────────────────────────────────────


def _build(
    settings: Settings, root: Path, aemet: FakeAemet, box: tuple[float, ...] | None = None
) -> RainfallLayer:
    async def run() -> RainfallLayer:
        async with CatalogueClient(settings.sources, __version__, aemet.transport()) as client:
            builder = RainfallBuilder(
                client, settings, FileCache(root / "cache", lambda: TODAY), KEY, clock=lambda: TODAY
            )
            return await builder.build(box)  # type: ignore[arg-type]

    return asyncio.run(run())


def test_the_build_reads_each_station_in_two_steps_with_the_key_in_a_header(
    settings: Settings, tmp_path: Path
) -> None:
    aemet = FakeAemet()
    layer = _build(settings, tmp_path, aemet)
    states = {s.station: s.state for s in layer.stations}
    assert states == {
        "3195": RainfallState.COMPARED,
        "6325O": RainfallState.COMPARED,
        "B013X": RainfallState.INCOMPLETE_YEAR,  # AEMET holds nothing recorded for it
        "C648N": RainfallState.INCOMPLETE_YEAR,
    }
    assert (layer.first_month, layer.last_month) == (date(2025, 10, 1), date(2026, 9, 1))
    assert layer.source.attribution == "© AEMET"
    assert set(aemet.keys_seen) == {KEY}
    # No URL carried the key.
    assert not any(KEY in path for path in aemet.calls)


def test_a_second_build_reads_the_cache(settings: Settings, tmp_path: Path) -> None:
    _build(settings, tmp_path, FakeAemet())
    again = FakeAemet()
    layer = _build(settings, tmp_path, again)
    assert len(layer.stations) == 4
    assert sum(again.calls.values()) == 0
    # The key is never part of a cache entry's name or body.
    for file in (tmp_path / "cache").rglob("*"):
        if file.is_file():
            assert KEY.encode() not in file.read_bytes()


def test_a_box_keeps_only_its_stations(settings: Settings, tmp_path: Path) -> None:
    layer = _build(settings, tmp_path, FakeAemet(), (-4.0, 40.0, -3.0, 41.0))
    assert [s.station for s in layer.stations] == ["3195"]


def test_the_limit_waits_and_asks_again(settings: Settings, tmp_path: Path) -> None:
    layer = _build(settings, tmp_path, FakeAemet(limited=2, expired=1))
    assert len(layer.stations) == 4


def test_a_limit_that_lasts_fails_the_build(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(UpstreamFailure, match="limit was still reached"):
        _build(settings, tmp_path, FakeAemet(limited=100))


def test_a_server_error_waits_and_asks_again(settings: Settings, tmp_path: Path) -> None:
    layer = _build(settings, tmp_path, FakeAemet(broken=3, limited=1))
    assert len(layer.stations) == 4


def test_server_errors_that_last_fail_the_build(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(UpstreamFailure, match=r"HTTP 500 after 6 attempts"):
        _build(settings, tmp_path, FakeAemet(broken=100))


def test_links_that_keep_expiring_fail_the_build(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(UpstreamFailure, match="datos expirados"):
        _build(settings, tmp_path, FakeAemet(expired=100))


def test_a_refused_key_fails_the_build(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(UpstreamFailure, match="key was refused"):
        _build(settings, tmp_path, FakeAemet(key="another.key.here"))


# ── On disk, through the API and the command ──────────────────────────────────────────


def _api(settings: Settings, root: Path) -> Any:
    async def run() -> Any:
        with ThreadPoolExecutor(max_workers=1) as executor:
            app = create_app(settings, root=root, executor=executor)
            async with app.router.lifespan_context(app), signed_in(app, settings, root) as api:
                answer = await api.get("/api/national/rainfall")
                assert answer.status_code == 200
                return answer.json()

    return asyncio.run(run())


def test_the_layer_is_written_read_and_served(settings: Settings, tmp_path: Path) -> None:
    path = rainfall_path(settings, tmp_path)
    assert read_rainfall(path) is None
    layer = _build(settings, tmp_path, FakeAemet())
    write_rainfall(path, layer)
    assert read_rainfall(path) == layer
    shown = rainfall_map(settings.national.context.rainfall, layer)
    assert shown.built
    assert shown.classes[0].min is None
    assert shown.classes[-1].max is None
    assert len(shown.classes) == len(settings.national.context.rainfall.breaks) + 1
    answer = _api(settings, tmp_path)
    assert answer["built"] is True
    assert len(answer["layer"]["stations"]) == 4
    path.write_text("{}")
    assert _api(settings, tmp_path)["built"] is False
    with pytest.raises(ValueError, match="national rainfall"):
        read_rainfall(path)


def test_before_a_build_the_api_says_not_built(settings: Settings, tmp_path: Path) -> None:
    answer = _api(settings, tmp_path)
    assert answer == {
        **answer,
        "built": False,
        "layer": None,
        "visible": settings.national.context.rainfall.visible,
    }


def test_the_command_needs_the_key_and_a_good_box(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("AEMET_API_KEY", raising=False)
    assert main(["national", "rainfall"]) == 1
    assert "AEMET_API_KEY is not set" in capsys.readouterr().out
    monkeypatch.setenv("AEMET_API_KEY", KEY)
    assert main(["national", "rainfall", "--box", "1,2,3"]) == 2
    assert main(["national", "rainfall", "--box", "3,40,1,41"]) == 2


def test_the_e2e_fixture_is_an_answer_of_this_version() -> None:
    body = json.loads(
        (Path(__file__).parents[2] / "web" / "e2e" / "fixtures" / "rainfall.json").read_text()
    )
    assert body["built"] is True
    assert {s["station"] for s in body["layer"]["stations"]} >= {"3195"}
