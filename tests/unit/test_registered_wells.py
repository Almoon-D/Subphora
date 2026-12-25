# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The wells with a water right of the basin authorities' public registers (decision 0073):
which count, how deep those around go, the facts the detailed map lists, and every way a
register fails, none of which fails a page."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from subphora.config import Settings
from subphora.domain.registered_wells import DepthAround, RegisteredWell, RegisteredWells
from subphora.geo.grid import transform_bounds
from subphora.geo.raster import Geometry
from subphora.services.inputs import InputFetcher
from subphora.services.registered_wells import RegisteredWellReader, depth_around
from subphora.sources import CatalogueClient
from subphora.store import FileCache
from tests.national_support import FakeSpain
from tests.parcel_support import parcel_settings, point_area, serve
from tests.unit.test_parcel_jobs import analyse

CRS = "EPSG:25830"
DAIMIEL = (440_000.0, 4_325_000.0)
MEDINA = (340_000.0, 4_575_000.0)
SEVILLE = (235_000.0, 4_140_000.0)
REGISTERS = {"geoguadiana.chguadiana.es", "mirame.chduero.es"}


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


async def _near(
    settings: Settings, root: Path, spain: FakeSpain, corner: tuple[float, float] = DAIMIEL
) -> RegisteredWells:
    west, south = corner
    east, north = west + 100, south + 100
    ring = [(west, south), (east, south), (east, north), (west, north), (west, south)]
    land: list[Geometry] = [{"type": "Polygon", "coordinates": [ring]}]
    async with CatalogueClient(settings.sources, "test", spain.transport()) as client:
        reader = RegisteredWellReader(InputFetcher(client, settings, FileCache(root)), settings)
        read = await reader.near(land, (west, south, east, north), CRS)
    assert len(read.wells) == min(read.facts.count, settings.registers.drawn)
    return read.facts


def _asked(spain: FakeSpain) -> list[Any]:
    return [r for r in spain.requests if r.url.host in REGISTERS]


@pytest.mark.parametrize(
    ("corner", "service"), [(DAIMIEL, "chguadiana-wfs"), (MEDINA, "chduero-wfs")]
)
async def test_the_wells_in_force_near_the_land_are_counted_once(
    settings: Settings, tmp_path: Path, corner: tuple[float, float], service: str
) -> None:
    spain = FakeSpain(registers=True)
    found = await _near(settings, tmp_path, spain, corner)
    assert (found.published, found.complete, found.count) == (True, True, 8)
    assert [p.service_id for p in found.provenance] == [service]
    assert len(found.wells) == settings.registers.listed
    # From the land's edge, 50 m from its centre.
    assert [round(w.distance_m) for w in found.wells] == [50, 100, 150, 250, 350]
    # A depth nobody can believe is a blank; the well still counts.
    assert [w.depth_m for w in found.wells] == [40, None, 50, 60, 70]
    assert found.wells[0].volume_m3 == 9000
    assert found.depth is not None
    assert (found.depth.wells, found.depth.central_m) == (6, 65)
    assert found.depth.holds == settings.registers.depth.holds


async def test_only_the_fields_needed_are_asked_for(settings: Settings, tmp_path: Path) -> None:
    spain = FakeSpain(registers=True)
    await _near(settings, tmp_path, spain)
    [request] = _asked(spain)
    register = settings.registers.registers[0]
    assert request.url.params["propertyName"].split(",") == register.fields
    assert set(register.fields) == {
        "geom",
        "profundidad_m",
        "volumen_uso-captacion_m3",
        "situacion",
        "origen agua",
        "estado",
    }


async def test_where_no_register_is_public_none_is_asked(
    settings: Settings, tmp_path: Path
) -> None:
    spain = FakeSpain(registers=True)
    found = await _near(settings, tmp_path, spain, SEVILLE)
    assert (found.published, found.complete, found.count) == (False, True, 0)
    assert found.depth is None
    assert _asked(spain) == []


async def test_a_register_with_none_near_says_so(settings: Settings, tmp_path: Path) -> None:
    found = await _near(settings, tmp_path, FakeSpain())
    assert (found.published, found.complete, found.count, found.depth) == (True, True, 0, None)
    assert found.provenance


@pytest.mark.parametrize(
    "spain",
    [
        lambda: FakeSpain(registers=True, fail={"geoguadiana.chguadiana.es": 500}),
        lambda: FakeSpain(registers=True, fail={"geoguadiana.chguadiana.es": 200}),  # not JSON
        lambda: FakeSpain(registers=True, timeout=frozenset({"geoguadiana.chguadiana.es"})),
    ],
)
async def test_a_register_that_does_not_answer_is_said_to_be_missing(
    settings: Settings, tmp_path: Path, spain: Callable[[], FakeSpain]
) -> None:
    found = await _near(settings, tmp_path, spain())
    assert (found.published, found.complete, found.count) == (True, False, 0)
    assert found.provenance == ()


async def test_an_error_of_ours_is_not_taken_for_a_silent_register(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*_: Any) -> None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(InputFetcher, "wfs", broken)
    with pytest.raises(RuntimeError, match="a bug"):
        await _near(settings, tmp_path, FakeSpain(registers=True))


# ── How deep the wells around go ───────────────────────────────────────────────────────


def _well(distance_m: float, depth_m: float | None) -> RegisteredWell:
    return RegisteredWell(
        longitude=-3.6, latitude=39, distance_m=distance_m, depth_m=depth_m, volume_m3=None
    )


def test_the_depth_is_of_the_nearest_wells_that_give_one(settings: Settings) -> None:
    depth = settings.registers.depth
    near = [_well(i, 100) for i in range(depth.nearest)]
    around = depth_around([_well(0, None), *near, _well(2000, 900)], depth)
    assert around is not None
    assert (around.wells, around.low_m, around.high_m) == (depth.nearest, 100, 100)


def test_too_few_wells_give_no_depth(settings: Settings) -> None:
    depth = settings.registers.depth
    wells = [_well(i, 100) for i in range(depth.min_wells - 1)]
    assert depth_around([*wells, _well(50, None)], depth) is None


# ── The facts of the detailed map ──────────────────────────────────────────────────────


async def test_the_detailed_map_lists_the_wells_with_a_right(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path, FakeSpain(registers=True)) as client:
        _, body = await analyse(client, point_area())
    found = body["job"]["analysis"]["registered_wells"]
    assert found["published"]
    assert found["count"] > 0
    assert found["depth"]["holds"] == settings.registers.depth.holds
    drawn = [
        p
        for p in body["job"]["analysis"]["known_water"]["places"]
        if p["kind"] == "registered" and p["water"] is None
    ]
    assert len(drawn) == found["count"]


async def test_the_detailed_map_stands_without_the_register(
    settings: Settings, tmp_path: Path
) -> None:
    spain = FakeSpain(timeout=frozenset(REGISTERS))
    async with serve(settings, tmp_path, spain) as client:
        _, body = await analyse(client, point_area())
    assert body["job"]["state"] == "done"
    assert not body["job"]["analysis"]["registered_wells"]["complete"]


# ── What cannot be built ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"count": 1, "wells": (_well(10, 5),)}, "provenance"),
        ({"published": False, "complete": False}, "published"),
        ({"wells": (_well(10, 5),)}, "among those counted"),
    ],
)
def test_incoherent_findings_are_refused(change: dict[str, Any], message: str) -> None:
    empty: dict[str, Any] = {
        "searched_m": 3000,
        "published": True,
        "complete": True,
        "count": 0,
        "depth": None,
        "wells": (),
        "provenance": (),
    }
    RegisteredWells(**empty)
    with pytest.raises(ValidationError, match=message):
        RegisteredWells(**empty | change)


async def test_wells_out_of_order_or_too_far_are_refused(
    settings: Settings, tmp_path: Path
) -> None:
    found = await _near(settings, tmp_path, FakeSpain(registers=True))
    for wells in ((_well(20, 5), _well(10, 5)), (_well(9000, 5),)):
        with pytest.raises(ValidationError, match="from the nearest"):
            RegisteredWells.model_validate(found.model_dump() | {"wells": wells})
    with pytest.raises(ValidationError, match="low_m"):
        DepthAround(wells=5, low_m=30, central_m=20, high_m=40, holds=0.8)


# ── The configuration ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("depth", "low"), 0.99, "low < high"),
        (("depth", "min_wells"), 21, "at most nearest"),
        (("registers", 0, "extent"), (1, 38, -2, 40), "west, south, east, north"),
        (("registers", 0, "id"), "duero", "unique"),
        (("registers", 0, "service"), "igme-iryda", "registers.guadiana"),
        (("registers", 0, "crs"), "EPSG:23030", "does not list EPSG:23030"),
    ],
)
def test_a_wrong_configuration_is_refused(
    settings: Settings, path: tuple[Any, ...], value: Any, message: str
) -> None:
    raw = settings.model_dump()
    node = raw["registers"]
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    with pytest.raises(ValidationError, match=message):
        Settings.model_validate(raw)


def test_each_register_covers_the_places_it_is_tested_with(settings: Settings) -> None:
    for register, (x, y) in zip(settings.registers.registers, (DAIMIEL, MEDINA), strict=True):
        west, south, east, north = transform_bounds((x, y, x + 1, y + 1), CRS, "EPSG:4326")
        assert register.extent[0] < west < east < register.extent[2]
        assert register.extent[1] < south < north < register.extent[3]
