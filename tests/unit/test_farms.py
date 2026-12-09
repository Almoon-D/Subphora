# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The owner's farms (decision 0050): the gap between outlines, the groups by adjacency,
the private store, and the API over a fake Catastro."""

import contextlib
import sqlite3
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from subphora.api import create_app
from subphora.config import Settings
from subphora.domain.aoi import AoiOrigin, AreaOfInterest
from subphora.domain.farms import Farm, FarmsError, FarmsFailure, Grouping
from subphora.domain.parcels import Polygon
from subphora.geo.adjacency import groups_within, outline_gap_m
from subphora.store.farms import FarmsStore
from tests.support import Catastro, fast_settings, fixture_bytes, parcel_fixture, signed_in

UTM30 = "EPSG:25830"
SANTIAGO = "7279701NH3477G"
TINAJO_A = "35029A03200314"
TINAJO_B = "35029A03200313"
MISSING = "29015A16799999"
# One degree of latitude is about 111 km: 1e-4° is about 11 m.
STEP = 1e-4


def square(west: float, south: float, side: float = 0.001) -> tuple[Polygon, ...]:
    """An outline of one square, in degrees near Madrid (UTM 30)."""
    lon, lat = -3.7 + west, 40.4 + south
    ring = (
        (lon, lat),
        (lon + side, lat),
        (lon + side, lat + side),
        (lon, lat + side),
        (lon, lat),
    )
    return ((ring,),)


# ── Geometry ───────────────────────────────────────────────────────────────────────────


def test_touching_outlines_have_no_gap() -> None:
    assert outline_gap_m(square(0, 0), square(0.001, 0), UTM30) == pytest.approx(0, abs=1e-6)


def test_an_outline_inside_another_has_no_gap() -> None:
    inner = square(0.0004, 0.0004, side=0.0002)
    assert outline_gap_m(square(0, 0), inner, UTM30) == 0


def test_the_gap_is_measured_in_metres() -> None:
    gap = outline_gap_m(square(0, 0), square(0, 0.001 + STEP), UTM30)
    assert gap == pytest.approx(11.1, abs=0.2)


def test_outlines_group_by_chains_within_the_gap() -> None:
    outlines = [
        square(0, 0),
        square(0.05, 0),  # far away: a farm of its own
        square(0.001 + STEP / 2, 0),  # 5 m east of the first
        square(0.002 + STEP, 0),  # 5 m east of the third: joins by the chain
        square(0.05, 0.001),  # touches the second
    ]
    assert groups_within(outlines, 6.0, UTM30) == [[0, 2, 3], [1, 4]]
    assert groups_within(outlines, 1.0, UTM30) == [[0], [1, 4], [2], [3]]


def test_no_outlines_make_no_groups() -> None:
    assert groups_within([], 10.0, UTM30) == []


# ── The farm itself ────────────────────────────────────────────────────────────────────


def farm(name: str = "Cortijo de prueba", *references: str) -> Farm:
    return Farm(id=str(uuid.uuid4()), name=name, references=references or (TINAJO_A,))


@pytest.mark.parametrize(
    "body",
    [
        {"name": "x", "references": []},
        {"name": " x", "references": [TINAJO_A]},
        {"name": "", "references": [TINAJO_A]},
        {"name": "x", "references": [TINAJO_A, TINAJO_A]},
        {"name": "x", "references": ["35029a03200314"]},
        {"name": "x", "references": ["35029A0320031"]},
        {"name": "x", "references": [TINAJO_A], "id": "not-a-uuid"},
    ],
)
def test_a_farm_refuses_a_bad_body(body: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Farm.model_validate({"id": str(uuid.uuid4()), **body})


def test_only_a_farm_lists_parcels_in_an_area() -> None:
    base = {
        "label": "x",
        "geometry": {"type": "MultiPolygon", "coordinates": square(0, 0)},
        "bbox": (0, 0, 1, 1),
        "centre": (0, 0),
        "centre_local": {"crs": UTM30, "x": 0, "y": 0},
        "area_m2": 1,
        "municipality": None,
        "province": "MADRID",
        "province_code": "ES-M",
        "region_code": "ES-MD",
        "land_checked": False,
        "sources": (),
    }
    with pytest.raises(ValidationError, match="only a farm"):
        AreaOfInterest.model_validate({**base, "origin": AoiOrigin.FARM})
    with pytest.raises(ValidationError, match="only a farm"):
        AreaOfInterest.model_validate(
            {**base, "origin": AoiOrigin.DRAWN_POLYGON, "references": (TINAJO_A,)}
        )


def test_a_grouping_lists_each_reference_once() -> None:
    group = {"references": [TINAJO_A], "area_m2": 1, "municipalities": ["TINAJO"]}
    lost = {"reference": TINAJO_A, "failure": "parcel_not_found", "detail": "x"}
    with pytest.raises(ValidationError, match="once"):
        Grouping.model_validate({"groups": [group], "unresolved": [lost], "gap_m": 1})


# ── The store ──────────────────────────────────────────────────────────────────────────


async def test_the_store_keeps_replaces_and_removes_farms(tmp_path: Path) -> None:
    store = FarmsStore(tmp_path / "farms" / "farms.sqlite", 1.0)
    first = farm("b-cortijo")
    assert await store.put(first) is True
    renamed = first.model_copy(update={"name": "A cortijo"})
    assert await store.put(renamed) is False
    other = farm("Z")
    await store.put(other)
    assert [f.name for f in await store.farms()] == ["A cortijo", "Z"]
    assert await store.farm(first.id) == renamed
    assert await store.delete(first.id) is True
    assert await store.delete(first.id) is False
    assert await store.farm(first.id) is None


async def test_a_store_that_cannot_open_says_so(tmp_path: Path) -> None:
    (tmp_path / "farms.sqlite").mkdir()
    store = FarmsStore(tmp_path / "farms.sqlite", 0.1)
    with pytest.raises(FarmsError) as caught:
        await store.farms()
    assert caught.value.failure is FarmsFailure.STORE_UNAVAILABLE


async def test_a_broken_database_says_so(tmp_path: Path) -> None:
    path = tmp_path / "farms.sqlite"
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE farms (id INTEGER)")
    with pytest.raises(FarmsError) as caught:
        await FarmsStore(path, 0.1).put(farm())
    assert caught.value.failure is FarmsFailure.STORE_UNAVAILABLE


# ── The API over a fake Catastro ───────────────────────────────────────────────────────

_WFS = {
    SANTIAGO: parcel_fixture("wfs_santiago_4326.xml"),
    TINAJO_A: parcel_fixture("wfs_tinajo_4326.xml"),
    TINAJO_B: parcel_fixture("wfs_tinajo_313_4326.xml"),
}
_DNPRC = {
    SANTIAGO: parcel_fixture("dnprc_santiago.json"),
    TINAJO_A: parcel_fixture("dnprc_tinajo.json"),
    TINAJO_B: parcel_fixture("dnprc_tinajo_313.json"),
}


def answer(request: httpx.Request) -> httpx.Response:
    params = {k.lower(): v for k, v in request.url.params.items()}
    if request.url.path.endswith("wfsCP.aspx"):
        body = _WFS.get(params["refcat"], fixture_bytes("catastro_wfs_not_found.xml"))
    else:
        body = _DNPRC.get(params["refcat"], parcel_fixture("dnprc_not_found.json"))
    return httpx.Response(200, content=body)


@pytest.fixture
def settings() -> Settings:
    return fast_settings()


@asynccontextmanager
async def serve(
    settings: Settings, root: Path, catastro: Catastro | None = None
) -> AsyncIterator[httpx.AsyncClient]:
    catastro = catastro or Catastro(wfs=answer, dnprc=answer)
    app = create_app(settings, root=root, transport=catastro.transport())
    async with app.router.lifespan_context(app), signed_in(app, settings, root) as client:
        yield client


def body(name: str, *references: str, farm_id: str | None = None) -> dict[str, object]:
    return {"id": farm_id or str(uuid.uuid4()), "name": name, "references": list(references)}


async def test_neighbouring_parcels_are_proposed_as_one_farm(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        response = await client.post(
            "/api/farms/group",
            json={"references": [TINAJO_A, SANTIAGO, f" {TINAJO_B.lower()} ", TINAJO_A]},
        )
    assert response.status_code == 200
    grouping = response.json()
    assert [g["references"] for g in grouping["groups"]] == [[TINAJO_A, TINAJO_B], [SANTIAGO]]
    assert grouping["groups"][0]["area_m2"] == 23614448 + 25735
    assert grouping["groups"][0]["municipalities"] == ["TINAJO"]
    assert (grouping["basis"], grouping["owner"]) == ("adjacency", "not_evaluated")
    assert grouping["gap_m"] == settings.farms.adjacency_gap_m
    assert grouping["unresolved"] == []


async def test_references_that_cannot_be_placed_are_listed_apart(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        grouping = (
            await client.post(
                "/api/farms/group", json={"references": [TINAJO_A, MISSING, "12345", "12345"]}
            )
        ).json()
    assert [g["references"] for g in grouping["groups"]] == [[TINAJO_A]]
    assert [(u["reference"], u["failure"]) for u in grouping["unresolved"]] == [
        ("12345", "malformed_reference"),
        (MISSING, "parcel_not_found"),
    ]


async def test_a_list_too_long_is_refused_before_calling_out(
    settings: Settings, tmp_path: Path
) -> None:
    catastro = Catastro(wfs=answer, dnprc=answer)
    limited = settings.model_copy(
        update={"farms": settings.farms.model_copy(update={"max_references": 1})}
    )
    async with serve(limited, tmp_path, catastro) as client:
        response = await client.post("/api/farms/group", json={"references": [TINAJO_A, SANTIAGO]})
        long_farm = body("x", TINAJO_A, SANTIAGO)
        saved = await client.put(f"/api/farms/{long_farm['id']}", json=long_farm)
    assert (response.status_code, response.json()["code"]) == (413, "too_many_parcels")
    assert saved.status_code == 413
    assert catastro.requests == []


async def test_a_farm_is_saved_listed_opened_and_removed(
    settings: Settings, tmp_path: Path
) -> None:
    cortijo = body("Cortijo del Volcán", TINAJO_A, TINAJO_B)
    async with serve(settings, tmp_path) as client:
        url = f"/api/farms/{cortijo['id']}"
        created = await client.put(url, json=cortijo)
        again = await client.put(url, json=cortijo)
        listed = await client.get("/api/farms")
        area = await client.get(f"{url}/area")
        removed = await client.delete(url)
        gone = await client.get(f"{url}/area")
        removed_again = await client.delete(url)
    assert (created.status_code, created.json()["created"]) == (201, True)
    assert (again.status_code, again.json()["created"]) == (200, False)
    assert listed.json()["farms"] == [cortijo]
    assert listed.headers["Cache-Control"] == "no-store"
    assert area.status_code == 200
    aoi = area.json()
    assert (aoi["origin"], aoi["label"]) == ("farm", "Cortijo del Volcán")
    assert aoi["references"] == [TINAJO_A, TINAJO_B]
    assert aoi["area_m2"] == 23614448 + 25735
    assert aoi["municipality"] == "TINAJO"
    assert aoi["centre_local"]["crs"] == "EPSG:4083"  # the largest parcel places it
    assert len(aoi["geometry"]["coordinates"]) == 2
    assert aoi["parcel"] is None
    assert [s["service_id"] for s in aoi["sources"]] == ["catastro-wfs-parcels", "catastro-ovc"]
    west, south, east, north = aoi["bbox"]
    lon, lat = aoi["centre"]
    assert west < lon < east
    assert south < lat < north
    assert removed.status_code == 204
    assert (gone.status_code, gone.json()["code"]) == (404, "unknown_farm")
    assert removed_again.status_code == 404
    assert (tmp_path / "data" / "farms" / "farms.sqlite").exists()


async def test_a_farm_across_municipalities_names_none(settings: Settings, tmp_path: Path) -> None:
    cortijo = body("Dos sitios", TINAJO_B, SANTIAGO)
    async with serve(settings, tmp_path) as client:
        await client.put(f"/api/farms/{cortijo['id']}", json=cortijo)
        aoi = (await client.get(f"/api/farms/{cortijo['id']}/area")).json()
    assert aoi["municipality"] is None
    assert aoi["province"] == "LAS PALMAS"  # the largest parcel's


async def test_a_farm_whose_parcel_is_gone_names_it(settings: Settings, tmp_path: Path) -> None:
    cortijo = body("Perdido", TINAJO_A, MISSING)
    async with serve(settings, tmp_path) as client:
        await client.put(f"/api/farms/{cortijo['id']}", json=cortijo)
        response = await client.get(f"/api/farms/{cortijo['id']}/area")
    assert response.status_code == 404
    assert response.json() == {
        "code": "parcel_failed",
        "detail": response.json()["detail"],
        "reference": MISSING,
        "lookup": "parcel_not_found",
    }


async def test_a_farm_whose_catastro_fails_says_so(settings: Settings, tmp_path: Path) -> None:
    cortijo = body("Caído", TINAJO_A)

    def broken(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    async with serve(settings, tmp_path, Catastro(wfs=broken, dnprc=broken)) as client:
        await client.put(f"/api/farms/{cortijo['id']}", json=cortijo)
        response = await client.get(f"/api/farms/{cortijo['id']}/area")
    assert (response.status_code, response.json()["lookup"]) == (502, "upstream_error")


@pytest.mark.parametrize(
    ("farm_body", "code"),
    [
        (body("x" * 81, TINAJO_A), "invalid_farm"),
        (body("x", "99029A03200314"), "invalid_farm"),  # no province 99
        ({"id": str(uuid.uuid4()), "name": "x"}, "invalid_farm"),
    ],
)
async def test_a_bad_farm_is_refused(
    settings: Settings, tmp_path: Path, farm_body: dict[str, object], code: str
) -> None:
    async with serve(settings, tmp_path) as client:
        response = await client.put(f"/api/farms/{farm_body['id']}", json=farm_body)
        listed = (await client.get("/api/farms")).json()
    assert (response.status_code, response.json()["code"]) == (400, code)
    assert listed == {"farms": []}


async def test_a_farm_under_another_id_is_refused(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        response = await client.put(f"/api/farms/{uuid.uuid4()}", json=body("x", TINAJO_A))
    assert response.status_code == 400


async def test_a_bad_grouping_body_is_refused(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        response = await client.post("/api/farms/group", json={"references": []})
    assert (response.status_code, response.json()["code"]) == (400, "invalid_farm")


async def test_farms_need_a_session(settings: Settings, tmp_path: Path) -> None:
    app = create_app(settings, root=tmp_path, transport=Catastro().transport())
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as c,
    ):
        response = await c.get("/api/farms")
    assert response.status_code == 401


async def test_a_failing_store_answers_503(settings: Settings, tmp_path: Path) -> None:
    (tmp_path / "data" / "farms" / "farms.sqlite").mkdir(parents=True)
    async with serve(settings, tmp_path) as client:
        response = await client.get("/api/farms")
    assert (response.status_code, response.json()["code"]) == (503, "store_unavailable")


async def test_a_list_of_nothing_placeable_has_no_groups(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        grouping = (await client.post("/api/farms/group", json={"references": ["x"]})).json()
    assert grouping["groups"] == []
    assert [u["failure"] for u in grouping["unresolved"]] == ["malformed_reference"]
