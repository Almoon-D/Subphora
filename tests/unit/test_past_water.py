# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Evidence of past water (decision 0048): the Nomenclátor's filter and answers, which names
count, how a box is read and checked, the places around a detailed map and its layer, the
distance grid of the national build, and the settings that guard it."""

from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest

from subphora import __version__
from subphora.config import Settings, load_settings
from subphora.services.inputs import InputFailure, InputFetcher
from subphora.services.past_water import (
    degree_tiles,
    read_past_water,
    select_places,
    word_pattern,
)
from subphora.sources import CatalogueClient
from subphora.sources.national import InputParseError
from subphora.sources.ngbe import NamedPlace, name_filter, parse_hits, parse_places, place_params
from subphora.store import FileCache
from tests.national_support import FakeSpain, named_places_gml
from tests.parcel_support import parcel_settings, point_area, serve
from tests.unit.test_national_settings import edit, refused
from tests.unit.test_parcel_jobs import analyse

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ngbe" / "fuente-de-piedra.xml"
DATASET = load_settings().national.datasets.past_water


def place(name: str, inspire_type: str = "hydrography", **extra: Any) -> NamedPlace:
    values: dict[str, Any] = {
        "id": name,
        "names": (name,),
        "name_sources": ("MITMA.IGN.BTN25",),
        "local_type": "Hidrónimo puntual",
        "inspire_type": inspire_type,
        "longitude": -4.7,
        "latitude": 37.1,
        "recorded": "2023-07-13T00:00:00",
    }
    values.update(extra)
    return NamedPlace(**values)


# ── The service's answers ──────────────────────────────────────────────────────────────


def test_the_filter_asks_for_any_word_inside_the_box_latitude_first() -> None:
    xml = name_filter(
        DATASET.name_path,
        DATASET.geometry_path,
        DATASET.namespaces,
        ["fuente", "pozo"],
        (-4.8, 36.9, -4.55, 37.15),
    )
    assert xml.count("<fes:PropertyIsLike") == 2
    assert 'matchCase="false"' in xml
    assert "<fes:Literal>*pozo*</fes:Literal>" in xml
    assert "<fes:Or>" in xml
    assert "<gml:lowerCorner>36.900000 -4.800000</gml:lowerCorner>" in xml
    assert 'xmlns:gn="http://inspire.ec.europa.eu/schemas/gn/4.0"' in xml
    one = name_filter(
        DATASET.name_path, DATASET.geometry_path, DATASET.namespaces, ["a&b"], (0, 0, 1, 1)
    )
    assert "<fes:Or>" not in one
    assert "*a&amp;b*" in one
    counted = place_params("gn:NamedPlace", xml, hits=True, max_rows=10)
    assert counted["resultType"] == "hits"
    assert "count" not in counted
    assert place_params("gn:NamedPlace", xml, hits=False, max_rows=10)["count"] == "10"


def test_a_real_answer_gives_each_place_its_names_kind_and_position() -> None:
    places = parse_places(FIXTURE.read_bytes())
    assert len(places) == 15
    spring = next(p for p in places if p.id == "ES.IGN.NGBE.2415383")
    assert spring.names == ("Fuente del Carrizo",)
    assert spring.name_sources == ("MITMA.IGN.BTN25",)
    assert spring.local_type == "Hidrónimo puntual"
    assert spring.inspire_type == "hydrography"
    assert -4.8 < spring.longitude < -4.55
    assert 36.9 < spring.latitude < 37.15
    centre = next(p for p in places if p.id == "ES.IGN.NGBE.2403896")
    assert len(centre.names) == 3


def test_a_place_answered_twice_is_kept_once() -> None:
    twice = [("1", "Fuente", "Hidrónimo puntual", "hydrography", -4.0, 37.0)] * 2
    request = httpx.Request("GET", "https://www.ign.es/wfs-inspire/ngbe")
    assert len(parse_places(named_places_gml(twice, request))) == 1


@pytest.mark.parametrize(
    ("content", "message", "transient"),
    [
        (b"not xml", "not XML", False),
        (b"<ows:ExceptionReport xmlns:ows='x'><t>busy</t></ows:ExceptionReport>", "refused", True),
        (b"<other/>", "expected a wfs:FeatureCollection", False),
    ],
)
def test_an_answer_that_is_not_places_is_refused(
    content: bytes, message: str, transient: bool
) -> None:
    with pytest.raises(InputParseError, match=message) as caught:
        parse_places(content)
    assert caught.value.transient is transient


def test_a_hits_answer_gives_its_count_or_is_refused() -> None:
    request = httpx.Request("GET", "https://x/?resultType=hits")
    assert parse_hits(named_places_gml([("1", "F", "k", "t", 0.0, 0.0)] * 3, request)) == 3
    with pytest.raises(InputParseError, match="numberMatched"):
        parse_hits(b'<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0"/>')


def test_a_place_without_a_point_is_refused() -> None:
    content = FIXTURE.read_bytes().replace(b"<gml:pos>", b"<gml:pos>1 ", 1)
    with pytest.raises(InputParseError, match="without an id or a point"):
        parse_places(content)


# ── Which names count ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("name", "word"),
    [
        ("Fuente del Carrizo", "fuente"),
        ("Las Fuentes", "fuente"),
        ("Cortijo del Pozo", "pozo"),
        ("Manantiales de la Sierra", "manantial"),
        ("Charcas Altas", "charca"),
        ("Aljibe Viejo", "aljibe"),
        ("NACIMIENTO del río", "nacimiento"),
        ("Pozuelo", None),
        ("Fuentidueña", None),
        ("Cortijo Pozoblanco", None),
        ("Cerro Lagunillo", None),
    ],
)
def test_only_a_whole_word_counts(name: str, word: str | None) -> None:
    match = word_pattern(DATASET).search(name.casefold())
    assert (match.group(1) if match else None) == word


def test_the_real_answer_keeps_the_water_and_leaves_out_roads_and_the_town() -> None:
    points = select_places(parse_places(FIXTURE.read_bytes()), DATASET)
    kept = {p.id: p for p in points}
    assert len(kept) == 10
    # Four roads and the municipality named after the spring are not water.
    assert "ES.IGN.NGBE.2403924" not in kept
    assert "ES.IGN.NGBE.2709340" not in kept
    # A place with several names counts by the first that holds a word.
    centre = kept["ES.IGN.NGBE.2403896"]
    assert centre.name == "Centro de Interpretación de la Laguna"
    assert centre.word == "laguna"
    spring = kept["ES.IGN.NGBE.2415613"]
    assert (spring.word, spring.kind, spring.name_source) == (
        "nacimiento",
        "Hidrónimo puntual",
        "MITMA.IGN.BTN25",
    )
    assert spring.recorded is not None


def test_places_outside_the_box_or_with_a_bad_date_are_handled() -> None:
    inside = place("Fuente A", longitude=-4.0, latitude=37.0, recorded="not a date")
    outside = place("Fuente B", longitude=-3.0, latitude=37.0, recorded=None)
    points = select_places([inside, outside], DATASET, (-4.5, 36.5, -3.5, 37.5))
    assert [p.name for p in points] == ["Fuente A"]
    assert points[0].recorded is None


def test_tiles_are_aligned_so_neighbours_share_them() -> None:
    assert degree_tiles((-4.2, 37.1, -3.9, 37.4), 0.5) == [
        (-4.5, 37.0, -4.0, 37.5),
        (-4.0, 37.0, -3.5, 37.5),
    ]
    assert len(degree_tiles((-4.2, 37.1, -4.1, 37.2), 0.5)) == 1


# ── Reading a box ──────────────────────────────────────────────────────────────────────


class ShortAnswer(FakeSpain):
    """Counts three places but answers one: the row limit cut the answer."""

    def _named_places(self, request: httpx.Request) -> httpx.Response:
        answer = super()._named_places(request)
        if request.url.params.get("resultType") == "hits":
            return answer
        places = [("1", "Fuente", "Hidrónimo puntual", "hydrography", 0.0, 0.0)]
        return httpx.Response(200, content=named_places_gml(places, request))


class NothingThere(FakeSpain):
    def _named_places(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=named_places_gml([], request))


async def test_a_short_answer_is_refused_and_never_kept(tmp_path: Path) -> None:
    settings = parcel_settings()
    spain = ShortAnswer()
    async with CatalogueClient(settings.sources, __version__, spain.transport()) as client:
        inputs = InputFetcher(client, settings, FileCache(tmp_path))
        with pytest.raises(InputFailure, match="1 of 3 places answered"):
            await read_past_water(inputs, DATASET, (-4.2, 37.1, -4.1, 37.2), "EPSG:4326")
    # Asked again on each attempt (never answered from the cache).
    full = [r for r in spain.requests if "resultType" not in r.url.params]
    assert len(full) == settings.sources.client.retries + 1


async def test_a_tile_with_nothing_is_counted_and_not_asked_for(tmp_path: Path) -> None:
    settings = parcel_settings()
    spain = NothingThere()
    async with CatalogueClient(settings.sources, __version__, spain.transport()) as client:
        inputs = InputFetcher(client, settings, FileCache(tmp_path))
        points, fetched = await read_past_water(
            inputs, DATASET, (-4.2, 37.1, -4.1, 37.2), "EPSG:4326"
        )
    assert points == []
    assert len(fetched) == 1
    assert all(r.url.params.get("resultType") == "hits" for r in spain.requests)


# ── The detailed map and the national build ────────────────────────────────────────────


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


class NoNomenclator(FakeSpain):
    def _named_places(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, content=b"down")


async def test_the_detailed_map_lists_its_places_and_scores_them_nowhere(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
        answer = body["past_water"]
        assert answer["state"] == "drawn"
        assert answer["tap_radius_px"] == settings.parcel.past_water.tap_radius_px
        listed = (await client.get(answer["url"])).json()
        names = [p["name"] for p in listed["points"]]
        # The spring near the point is kept; the town and the farm beside it are not.
        assert names == ["Fuente del Berro"]
        assert listed["attribution"] == "NGBE CC-BY 4.0 ign.es"
        summary = body["job"]["analysis"]["summary"]
        missing = {m["criterion"]: m["reason"] for m in summary["missing"]}
        assert missing["past_water"] == "not_admitted"
        assert "past_water" in body["job"]["analysis"]["sources"]


async def test_the_nomenclator_failing_leaves_the_map_and_says_why(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path / "a") as client:
        _, normal = await analyse(client, point_area())
    async with serve(settings, tmp_path / "b", NoNomenclator()) as client:
        _, failed = await analyse(client, point_area())
        assert failed["job"]["state"] == "done"
        assert failed["past_water"]["state"] == "unavailable"
        assert failed["past_water"]["detail"]
        refused_answer = await client.get(failed["past_water"]["url"])
        assert refused_answer.status_code == 503
        assert refused_answer.json()["code"] == "context_unavailable"
    scores = [c["estimate"]["score"] for c in normal["job"]["analysis"]["candidates"]]
    assert scores == [c["estimate"]["score"] for c in failed["job"]["analysis"]["candidates"]]


async def test_an_unknown_area_has_no_places(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        answer = await client.get("/api/parcel/0123456789abcdef/past-water")
        assert answer.status_code == 404


def test_the_national_distance_grid_measures_to_the_nearest_place() -> None:
    from subphora.geo.grid import GridWindow, transform_xy
    from subphora.services.national_compute import past_water_grid

    window = GridWindow(
        crs="EPSG:3035", cell_m=100, west=3_000_000, north=1_800_000, width=50, height=50
    )
    lon, lat = transform_xy(3_002_550, 1_797_450, "EPSG:3035", "EPSG:4326")
    grid = past_water_grid(window, [(lon, lat)], 10_000)
    assert grid[25, 25] == 0
    assert grid[25, 30] == pytest.approx(500, abs=1)
    assert np.all(past_water_grid(window, [], 10_000) == 10_000)


# ── The settings ───────────────────────────────────────────────────────────────────────


def test_the_nomenclator_must_be_a_catalogued_wfs(config_dir: Path) -> None:
    edit(
        config_dir,
        "national.yaml",
        lambda d: d["datasets"]["past_water"].update(service="ign-pnoa-wms"),
    )
    refused(config_dir, "not a wfs")


def test_the_words_must_be_lower_case_words(config_dir: Path) -> None:
    edit(
        config_dir,
        "national.yaml",
        lambda d: d["datasets"]["past_water"].update(words=["Fuente"]),
    )
    refused(config_dir, "lower-case words")


def test_a_path_prefix_needs_its_namespace(config_dir: Path) -> None:
    edit(
        config_dir,
        "national.yaml",
        lambda d: d["datasets"]["past_water"].update(namespaces={"x": "urn:x"}),
    )
    refused(config_dir, "no namespace")


def test_the_places_are_read_beyond_the_criterions_last_break(config_dir: Path) -> None:
    edit(config_dir, "parcel.yaml", lambda d: d["past_water"].update(radius_m=1000))
    refused(config_dir, "below the last break of past_water")
