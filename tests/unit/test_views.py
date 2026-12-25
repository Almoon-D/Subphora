# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The views of an area on one scale for every area (decision 0070): the scales, the chance of
water and the depth range an area holds, the places where water is known, and all of it in a
finished map and at a tap."""

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from subphora.config import Settings, load_settings
from subphora.config.views import DepthView, MeasuredShare, ScaleLayer, ViewsSettings
from subphora.domain.registered_wells import RegisteredWell
from subphora.domain.views import (
    AreaChance,
    Chance,
    ChanceKind,
    DepthRange,
    KnownKind,
    KnownPlace,
    KnownWater,
)
from subphora.geo.grid import transform_xy
from subphora.geo.raster import Geometry
from subphora.model.depth import DepthGrid, PiezometerPoint
from subphora.model.section import BoreholePoint
from subphora.model.views import area_chance, chance_kind, depth_range
from subphora.services.iryda import IrydaBorehole, IrydaRead
from subphora.services.known_water import known_water
from subphora.sources.iryda import PumpingTest, Sheet
from tests.national_support import FakeSpain
from tests.parcel_support import parcel_settings, point_area, serve
from tests.unit.test_parcel_jobs import analyse

CRS = "EPSG:25830"
X, Y = 440_000.0, 4_474_000.0
LAND: list[Geometry] = [
    {
        "type": "Polygon",
        "coordinates": [[(X, Y), (X + 100, Y), (X + 100, Y + 100), (X, Y + 100), (X, Y)]],
    }
]


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


# ── The scales ─────────────────────────────────────────────────────────────────────────


def test_a_scale_steps_evenly_between_its_stops() -> None:
    layer = ScaleLayer.model_validate(
        {
            "id": "water-depth",
            "variable": "water_depth_m",
            "visible": True,
            "opacity": 1,
            "unit": "depth",
            "steps": 2,
            "stops": [
                {"at": 0, "colour": "#000000"},
                {"at": 10, "colour": "#808080"},
                {"at": 100, "colour": "#ffffff"},
            ],
        }
    )
    assert layer.breaks == [5, 10, 55, 100]
    assert len(layer.colours) == len(layer.breaks) + 1
    # The stop's own colour from its value on, and the last one beyond the last value.
    assert layer.colours[2] == "#808080"
    assert layer.colours[-1] == "#ffffff"


def _views(change: Any) -> dict[str, Any]:
    data = load_settings().views.model_dump()
    change(data)
    return data


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda v: v["depth"]["layer"]["stops"].reverse(), "must rise"),
        (lambda v: v["depth"]["layer"].update(steps=60), "do not fit a palette image"),
        (lambda v: v["depth"].update(percentiles=(98, 2)), "low, high"),
        (lambda v: v["chance"]["shares"]["easy"].update(low=0.95), "low, share, high"),
        (lambda v: v["chance"]["layer"].update(unit="depth"), "draws water_chance in chance"),
        (lambda v: v["chance"]["layer"].update(id="water-depth"), "two layers have one id"),
    ],
)
def test_the_views_settings_refuse_what_would_not_draw(change: Any, said: str) -> None:
    with pytest.raises(ValidationError, match=said):
        ViewsSettings.model_validate(_views(change))


def test_a_view_does_not_take_the_id_of_another_layer(settings: Settings) -> None:
    values = settings.model_dump()
    values["views"]["chance"]["layer"]["id"] = "potential-index"
    with pytest.raises(ValidationError, match="potential-index is already taken"):
        Settings.model_validate(values)


# ── What an area holds ─────────────────────────────────────────────────────────────────


def test_each_cell_takes_the_share_of_its_kind_of_ground(settings: Settings) -> None:
    view = settings.views.chance
    assert chance_kind(True, view.easy_class, view.easy_class) is ChanceKind.EASY
    assert chance_kind(True, None, view.easy_class) is None
    assert chance_kind(False, None, view.easy_class) is ChanceKind.OUTSIDE
    nan = np.nan
    # Gravel, clay and unnamed ground over a body; gravel outside; no answer; outside the area.
    bodies = np.array([[0, 0, 0, -1, nan, 0]], dtype=np.float32)
    units = np.array([[0, 1, 2, 0, 0, 0]], dtype=np.float32)
    inside = np.array([[True, True, True, True, True, False]])
    shares, told = area_chance(bodies, units, [0.9, 0.1, None], inside, 100.0, view)
    expected = [view.shares.easy.share, view.shares.other.share, nan, view.shares.outside.share]
    assert shares[0, :4] == pytest.approx(expected, nan_ok=True)
    assert np.isnan(shares[0, 4:]).all()
    assert told is not None
    assert [part.chance.kind for part in told.parts] == ["easy", "other", "outside"]
    assert [part.area_m2 for part in told.parts] == [100, 100, 100]
    assert told.unknown_m2 == 200


def test_without_any_ground_told_there_is_no_chance(settings: Settings) -> None:
    one = np.zeros((1, 1), dtype=np.float32)
    _, told = area_chance(one, one, [None], np.array([[True]]), 100.0, settings.views.chance)
    assert told is None


def test_the_depth_range_leaves_out_odd_cells_and_says_what_is_unknown() -> None:
    settings = load_settings().views.depth
    depth = np.linspace(10, 30, 101, dtype=np.float32).reshape(1, -1)
    depth[0, 0], depth[0, -1] = np.nan, 900
    grid = DepthGrid(depth=depth, low=depth - 4, high=depth + 6)
    inside = np.ones(depth.shape, dtype=bool)
    found = depth_range(grid, inside, settings)
    assert found is not None
    assert 10 < found.low_m < found.high_m < 30
    assert found.margin_m == pytest.approx(5, abs=0.01)
    assert found.known_share == pytest.approx(100 / 101)
    nothing = np.full(depth.shape, np.nan, dtype=np.float32)
    assert depth_range(DepthGrid(nothing, nothing, nothing), inside, settings) is None


def test_the_figures_of_a_view_are_in_order() -> None:
    share = {"kind": "easy", "share": 0.8, "low": 0.7, "high": 0.9, "boreholes": 5}
    with pytest.raises(ValidationError, match="within its interval"):
        Chance.model_validate({**share, "low": 0.85})
    part = {"chance": share, "area_m2": 1}
    with pytest.raises(ValidationError, match="told once"):
        AreaChance.model_validate({"parts": [part, part], "unknown_m2": 0})
    with pytest.raises(ValidationError, match="two ordered ends"):
        DepthRange(low_m=5, high_m=4, margin_m=1, known_share=1)
    with pytest.raises(ValidationError):
        MeasuredShare(share=0.5, low=0.6, high=0.7, boreholes=1)
    with pytest.raises(ValidationError):
        DepthView.model_validate({"layer": None, "percentiles": (2, 98)})


# ── The places where water is known ────────────────────────────────────────────────────


def _bore(number: str, x: float, sheet: Sheet | None) -> tuple[IrydaBorehole, Sheet | None]:
    point = BoreholePoint(x=x, y=Y, kind="Sondeo", depth_m=80, ground_m=None, id=number)
    return IrydaBorehole(point=point, place=None, year=1962), sheet


def _read(*boreholes: tuple[IrydaBorehole, Sheet | None]) -> IrydaRead:
    return IrydaRead(
        boreholes=[b for b, _ in boreholes],
        sheets={b.point.id or "": sheet for b, sheet in boreholes if sheet is not None},
        complete=True,
    )


def _sheet(**told: Any) -> Sheet:
    blank = {"layers": (), "tests": (), "remark": None, "cased": False, "pumped": False}
    return Sheet(**{**blank, "level_m": None, **told})


def test_the_places_are_told_nearest_first_wet_or_dry(settings: Settings) -> None:
    piezometer = PiezometerPoint(
        x=X + 50, y=Y + 50, level_m=590, low_m=588, high_m=592, body="B", ground_m=600
    )
    far = PiezometerPoint(
        x=X + 9000, y=Y, level_m=590, low_m=588, high_m=592, body="B", ground_m=None
    )
    read = _read(
        _bore("iryda-1", X - 400, _sheet(remark="SECO")),
        _bore("iryda-2", X - 200, _sheet(tests=(PumpingTest(12, 4, 1962),), level_m=7.0)),
        # Neither a sheet that does not tell nor one that was not read is a place.
        _bore("iryda-3", X - 100, _sheet(cased=True)),
        _bore("iryda-4", X - 100, None),
    )
    found = known_water([piezometer, far], None, read, [], LAND, CRS, settings)
    assert [(p.kind, p.water, round(p.distance_m)) for p in found.places] == [
        (KnownKind.PIEZOMETER, True, 0),
        (KnownKind.BOREHOLE, True, 200),
        (KnownKind.BOREHOLE, False, 400),
    ]
    inside, wet, dry = found.places
    assert (inside.level_m, inside.year) == (10, None)
    assert (wet.flow_l_s, wet.level_m, wet.depth_m, wet.year) == (12, 7, 80, 1962)
    assert dry.flow_l_s is None
    assert known_water([], None, IrydaRead(), [], LAND, CRS, settings).places == ()


def test_places_out_of_order_or_beyond_the_search_are_refused(settings: Settings) -> None:
    read = _read(
        _bore("iryda-1", X - 400, _sheet()),
        _bore("iryda-2", X - 200, _sheet()),
    )
    found = known_water([], None, read, [], LAND, CRS, settings)
    with pytest.raises(ValidationError, match="from the nearest"):
        KnownWater(within_m=found.within_m, places=found.places[::-1])
    with pytest.raises(ValidationError, match="within the search"):
        KnownWater(within_m=300, places=found.places)


def test_a_well_known_by_its_right_says_nothing_of_its_water(settings: Settings) -> None:
    lon, lat = transform_xy(X - 300, Y + 50, CRS, "EPSG:4326")
    right = RegisteredWell(longitude=lon, latitude=lat, distance_m=300, depth_m=80, volume_m3=9000)
    [place] = known_water([], None, IrydaRead(), [right], LAND, CRS, settings).places
    assert (place.kind, place.water, place.depth_m) == (KnownKind.REGISTERED, None, 80)
    assert round(place.distance_m) == 300
    for change in ({"water": True}, {"kind": KnownKind.BOREHOLE}):
        with pytest.raises(ValidationError, match="only a well known by its right"):
            KnownPlace.model_validate(place.model_dump() | change)


# ── In a finished map ──────────────────────────────────────────────────────────────────


async def test_a_map_and_a_tap_carry_the_chance_of_water(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path, FakeSpain(iryda=True)) as client:
        _, body = await analyse(client, point_area())
        area_id = body["job"]["id"]
        image = await client.get(f"/api/parcel/{area_id}/layers/water-chance")
        spot = body["job"]["analysis"]["candidates"][0]
        where = {"lon": spot["longitude"], "lat": spot["latitude"]}
        tap = await client.get(f"/api/parcel/{area_id}/explain", params=where)
    analysis = body["job"]["analysis"]
    parts = analysis["chance"]["parts"]
    assert parts
    assert tap.json()["chance"] in [part["chance"] for part in parts]
    assert image.content.startswith(b"\x89PNG")
    # No level was imported here: no depth view, and none claimed.
    assert analysis["depth_range"] is None
    assert "water-depth" not in [layer["id"] for layer in body["layers"]]
    [chance] = [layer for layer in body["layers"] if layer["id"] == "water-chance"]
    # The whole scale is told, not the part this area holds.
    assert [stop["at"] for stop in chance["stops"]] == [0, 0.25, 0.5, 0.75, 1]
    [compared] = [layer for layer in body["layers"] if layer["id"] == "farm-comparison"]
    assert compared["stops"] == []
    assert {p["kind"] for p in analysis["known_water"]["places"]} == {"borehole"}
