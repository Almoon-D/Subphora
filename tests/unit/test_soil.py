# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The soil profile and its available water (decision 0047): Saxton & Rawls (2006)
reproduced against the paper's Table 3, the range over SoilGrids' quantiles, the live
Antequera cell, the stack on SoilGrids' own grid, the tap endpoint, the surface-water
context, the 3D view's elevation tiles, and the settings that tie them to the catalogue."""

import io
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from affine import Affine
from PIL import Image
from pyproj import Transformer

from subphora.config import Settings, load_settings
from subphora.domain.potential import InputSource, LayerDetail
from subphora.domain.soil import ProfileState
from subphora.geo.raster import RasterReadError, write_geotiff
from subphora.geo.render import elevation_tile
from subphora.geo.soil import cell_of, mosaic, read_stack, window_boxes, write_stack
from subphora.model.soil_profile import profile_at_cell, water_grid
from subphora.model.soil_water import LayerInputs, available_mm, layer_water, water_content
from subphora.sources.sentinel import Band, BandRead, BandReadError
from tests.national_support import FakeSpain
from tests.parcel_support import parcel_settings, point_area, serve
from tests.unit.test_national_settings import edit, refused
from tests.unit.test_parcel_jobs import analyse

SETTINGS = load_settings()
WATER = SETTINGS.soil.water
PROFILE = SETTINGS.soil.profile
FIXTURES = Path(__file__).parents[1] / "fixtures" / "soil"
SOURCE = InputSource(
    service_id="soilgrids-clay-wcs",
    publisher="ISRIC",
    attribution="SoilGrids 2.0, ISRIC, CC BY 4.0",
    retrieved_at=datetime(2026, 12, 8, tzinfo=UTC),
    detail=LayerDetail(cell_m=250),
    resolution_m=250,
)
IGH = PROFILE.crs

# Saxton & Rawls (2006), Table 3: texture classes at 2.5 % organic matter and normal
# density: sand %, clay %, then wilting point, field capacity and saturation in vol %,
# printed rounded to whole percent.
TABLE_3 = [
    (88, 5, 5, 10, 46),
    (80, 5, 5, 12, 46),
    (65, 10, 8, 18, 45),
    (40, 20, 14, 28, 46),
    (20, 15, 11, 31, 48),
    (10, 5, 6, 30, 48),
    (60, 25, 17, 27, 43),
    (30, 35, 22, 36, 48),
    (10, 35, 22, 38, 51),
    (10, 45, 27, 41, 52),
    (50, 40, 25, 36, 44),
    (25, 50, 30, 42, 50),
]


def one(value: float) -> np.ndarray[Any, np.dtype[np.float64]]:
    return np.array([value], dtype=np.float64)


# ── Saxton & Rawls ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("sand", "clay", "wilting", "field", "saturation"), TABLE_3)
def test_the_equations_reproduce_the_papers_table(
    sand: int, clay: int, wilting: int, field: int, saturation: int
) -> None:
    content = water_content(WATER, one(sand / 100), one(clay / 100), one(2.5))
    # The paper prints whole percent: each value is within rounding of it.
    assert content.wilting_point[0] * 100 == pytest.approx(wilting, abs=0.6)
    assert content.field_capacity[0] * 100 == pytest.approx(field, abs=0.6)
    assert content.saturation[0] * 100 == pytest.approx(saturation, abs=0.6)
    assert not content.outside_range[0]


def test_a_denser_soil_holds_less_water_and_an_extreme_one_is_flagged() -> None:
    loose = water_content(WATER, one(0.4), one(0.2), one(2.5), one(1.2))
    dense = water_content(WATER, one(0.4), one(0.2), one(2.5), one(1.6))
    assert dense.field_capacity[0] < loose.field_capacity[0]
    assert dense.wilting_point[0] == loose.wilting_point[0]
    assert not dense.density_limited[0]
    extreme = water_content(WATER, one(0.4), one(0.2), one(2.5), one(2.4))
    assert extreme.density_limited[0]


def test_stones_take_their_share_of_the_water() -> None:
    clean, _ = available_mm(WATER, one(40), one(20), one(15), one(1.4), one(0), 100.0)
    stony, _ = available_mm(WATER, one(40), one(20), one(15), one(1.4), one(25), 100.0)
    assert stony[0] == pytest.approx(clean[0] * 0.75)


def test_clay_beyond_the_fitted_soils_is_flagged() -> None:
    content = water_content(WATER, one(0.1), one(0.7), one(2.5))
    assert content.outside_range[0]


def test_the_range_holds_the_central_value() -> None:
    water = layer_water(
        WATER,
        LayerInputs(
            sand=(20, 40, 60),
            clay=(10, 20, 45),
            carbon=(5, 10, 20),
            bulk_density=(1.2, 1.4, 1.6),
            stones=(5, 10, 20),
        ),
        300.0,
    )
    assert water.low_mm < water.mm < water.high_mm


# ── The live Antequera cell ────────────────────────────────────────────────────────────


def antequera() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / "antequera_cell.json").read_text("utf-8"))
    return data


def test_the_antequera_cell_gives_six_layers_and_its_water() -> None:
    data = antequera()
    point = (data["point"][0], data["point"][1])
    profile = profile_at_cell(PROFILE, WATER, data["values"], point, point, SOURCE)
    assert profile.state is ProfileState.COMPLETE
    assert [(layer.top_cm, layer.bottom_cm) for layer in profile.layers] == [
        (0, 5),
        (5, 15),
        (15, 30),
        (30, 60),
        (60, 100),
        (100, 200),
    ]
    first = profile.layers[0].values
    assert first is not None
    assert first.clay.central == pytest.approx(27.8)
    assert first.clay.low < first.clay.central < first.clay.high
    assert profile.water is not None
    assert profile.water.bottom_cm == 200
    assert profile.water.mm == pytest.approx(255, abs=5)
    assert profile.water.low_mm < profile.water.mm < profile.water.high_mm


def test_a_layer_without_soil_leaves_the_profile_partial() -> None:
    data = antequera()
    values = dict(data["values"])
    for name in list(values):
        if "_100-200cm_" in name:
            values[name] = 0
    profile = profile_at_cell(PROFILE, WATER, values, (0, 0), (0, 0), SOURCE)
    assert profile.state is ProfileState.PARTIAL
    assert profile.water is None
    assert profile.layers[-1].values is None
    assert profile.layers[0].water is not None


def test_a_cell_with_no_soil_says_so() -> None:
    values = dict.fromkeys(antequera()["values"], 0)
    profile = profile_at_cell(PROFILE, WATER, values, (0, 0), (0, 0), SOURCE)
    assert profile.state is ProfileState.NO_SOIL
    assert profile.water is None
    assert all(layer.water is None for layer in profile.layers)


# ── The stack on SoilGrids' grid ───────────────────────────────────────────────────────


def window(west: float, north: float, value: float, cells: int = 4) -> bytes:
    data = np.full((cells, cells), value, dtype=np.float32)
    return write_geotiff(data, Affine(250, 0, west, 0, -250, north), IGH)


def test_windows_are_pasted_on_the_grid_and_round_trip(tmp_path: Path) -> None:
    stack = mosaic({"a": [window(0, 1000, 1), window(1000, 1000, 2)]}, 250)
    assert stack.shape == (4, 8)
    assert stack.bands["a"][0, 0] == 1
    assert stack.bands["a"][0, 7] == 2
    path = tmp_path / "soil.tif"
    write_stack(path, stack)
    back = read_stack(path)
    assert back is not None
    assert np.array_equal(back.bands["a"], stack.bands["a"])
    assert back.transform == stack.transform
    assert read_stack(tmp_path / "missing.tif") is None


def test_a_window_off_the_grid_is_refused() -> None:
    with pytest.raises(RasterReadError, match="off the grid"):
        mosaic({"a": [window(0, 1000, 1), window(1100, 1000, 2)]}, 250)
    with pytest.raises(RasterReadError, match="100 m cells"):
        mosaic({"a": [window(0, 1000, 1)]}, 100)


def test_a_point_finds_its_cell_and_none_outside() -> None:
    to_igh = Transformer.from_crs("EPSG:4326", IGH, always_xy=True)
    x, y = to_igh.transform(-4.65, 37.045)
    west, north = (x // 250) * 250 - 500, (y // 250) * 250 + 750
    stack = mosaic({"a": [window(west, north, 1)]}, 250)
    assert cell_of(stack, -4.65, 37.045) == (2, 2)
    assert cell_of(stack, -3.0, 37.045) is None


def test_the_windows_cover_the_box_on_a_fixed_grid() -> None:
    boxes = window_boxes((-4.66, 37.04, -4.64, 37.05), "EPSG:4326", IGH, 10_000)
    assert boxes
    for west, south, east, north in boxes:
        assert west % 10_000 == 0
        assert south % 10_000 == 0
        assert east - west == 10_000
        assert north - south == 10_000


def test_the_water_grid_is_empty_where_a_layer_has_no_soil() -> None:
    names = [
        PROFILE.coverage(p, d, q)
        for p in PROFILE.properties
        for d in PROFILE.depths
        for q in ("low", "central", "high")
    ]
    values = antequera()["values"]
    windows = {name: [window(0, 500, values[name], 2)] for name in names}
    # The first layer has no soil mapped at the north-west cell only.
    for prop in PROFILE.properties:
        name = PROFILE.coverage(prop, PROFILE.depths[0], "central")
        corner = np.full((2, 2), values[name], dtype=np.float32)
        corner[0, 0] = 0
        windows[name] = [write_geotiff(corner, Affine(250, 0, 0, 0, -250, 500), IGH)]
    grid = water_grid(PROFILE, WATER, mosaic(windows, 250))
    assert np.isnan(grid[0, 0])
    assert grid[1, 1] == pytest.approx(255, abs=5)


# ── The detailed map: tap, context, failures and relief ────────────────────────────────


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


class NoSurfaceWater(FakeSpain):
    def read_band(self, client: Any, band: Band, *args: Any, **kwargs: Any) -> BandRead:
        if "GSWE" in band.href:
            raise BandReadError("synthetic failure")
        return super().read_band(client, band, *args, **kwargs)


class NoSoilGrids(FakeSpain):
    """SoilGrids refuses its native-grid reads; the model's own clay read still answers."""

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            subsets = request.url.params.get_list("SUBSET")
            if request.url.host == "maps.isric.org" and any(s.startswith("X(") for s in subsets):
                return httpx.Response(503, content=b"<error/>")
            return self._handle(request)

        return httpx.MockTransport(handle)


def context(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["layer_id"]: c for c in body["job"]["analysis"]["context"]}


def indices(body: dict[str, Any]) -> list[float]:
    return [c["estimate"]["score"] for c in body["job"]["analysis"]["candidates"]]


async def test_a_tap_gives_the_profile_its_water_and_the_unit_below(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
        area_id = body["job"]["id"]
        assert context(body)["soil-water"]["state"] == "drawn"
        assert "soil-water" in [layer["id"] for layer in body["layers"]]
        assert body["job"]["analysis"]["soil"]["state"] == "complete"
        answer = await client.get(
            f"/api/parcel/{area_id}/soil", params={"lon": -3.70, "lat": 40.42}
        )
        assert answer.status_code == 200
        profile = answer.json()
        assert len(profile["layers"]) == 6
        assert profile["water"]["low_mm"] < profile["water"]["mm"] < profile["water"]["high_mm"]
        assert profile["below"]["state"] == "mapped"
        assert profile["below"]["label"]
        far = await client.get(f"/api/parcel/{area_id}/soil", params={"lon": 2.0, "lat": 41.0})
        assert far.status_code == 404
        missing = await client.get(
            "/api/parcel/0123456789abcdef/soil", params={"lon": -3.7, "lat": 40.42}
        )
        assert missing.status_code == 404


async def test_the_geological_map_failing_says_why_below(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
        area_id = body["job"]["id"]
    async with serve(settings, tmp_path, FakeSpain(fail={"mapas.igme.es": 503})) as client:
        answer = await client.get(
            f"/api/parcel/{area_id}/soil", params={"lon": -3.70, "lat": 40.42}
        )
        assert answer.status_code == 200
        assert answer.json()["below"]["state"] == "unavailable"


async def test_surface_water_is_drawn_where_water_was_seen(
    settings: Settings, tmp_path: Path
) -> None:
    lon, lat = Transformer.from_crs("EPSG:25830", "EPSG:4326", always_xy=True).transform(
        440_000.0, 4_474_500.0
    )
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area(lon=lon, lat=lat))
        assert context(body)["surface-water"]["state"] == "drawn"
        assert "surface-water" in [layer["id"] for layer in body["layers"]]


async def test_surface_water_failing_leaves_the_map_and_its_index(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path / "a") as client:
        _, normal = await analyse(client, point_area())
    async with serve(settings, tmp_path / "b", NoSurfaceWater()) as client:
        _, failed = await analyse(client, point_area())
    assert failed["job"]["state"] == "done"
    gap = context(failed)["surface-water"]
    assert gap["state"] == "unavailable"
    assert "synthetic failure" in gap["detail"]
    assert indices(failed) == indices(normal)


async def test_soilgrids_failing_leaves_the_map_and_refuses_the_tap(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path, NoSoilGrids()) as client:
        _, body = await analyse(client, point_area())
        assert body["job"]["state"] == "done"
        assert context(body)["soil-water"]["state"] == "unavailable"
        assert body["job"]["analysis"]["soil"] is None
        answer = await client.get(
            f"/api/parcel/{body['job']['id']}/soil", params={"lon": -3.70, "lat": 40.42}
        )
        assert answer.status_code == 503


async def test_the_relief_tiles_decode_to_the_terrain(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
        relief = body["relief"]
        assert relief["encoding"] == "terrarium"
        assert relief["exaggeration"] == settings.parcel.relief.exaggeration
        url = relief["tiles"].format(z=14, x=8023, y=6142)
        tile = await client.get(url)
        assert tile.status_code == 200
        rgb = np.asarray(Image.open(io.BytesIO(tile.content)).convert("RGB"), dtype=np.float64)
        metres = rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768
        assert metres.shape == (relief["tile_size"], relief["tile_size"])
        assert np.all((metres > -100) & (metres < 4000))
        too_far = await client.get(relief["tiles"].format(z=18, x=0, y=0))
        assert too_far.status_code == 404


def test_an_elevation_tile_encodes_metres_and_fills_outside() -> None:
    to_merc = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    x, y = to_merc.transform(-3.70, 40.42)
    data = np.full((100, 100), 650.0, dtype=np.float32)
    transform = Affine(10, 0, x - 500, 0, -10, y + 500)
    png = elevation_tile(data, transform, "EPSG:3857", 14, 8023, 6142, 64)
    rgb = np.asarray(Image.open(io.BytesIO(png)).convert("RGB"), dtype=np.float64)
    metres = rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768
    assert np.allclose(metres, 650.0, atol=0.01)


# ── The settings ───────────────────────────────────────────────────────────────────────


def test_a_soil_coverage_must_be_catalogued(config_dir: Path) -> None:
    def drop(data: dict[str, Any]) -> None:
        service = next(s for s in data["services"] if s["id"] == "soilgrids-sand-wcs")
        service["layers"].remove("sand_0-5cm_Q0.95")

    edit(config_dir, "sources.yaml", drop)
    refused(config_dir, "does not list layer 'sand_0-5cm_Q0.95'")


def test_surface_water_must_be_a_download(config_dir: Path) -> None:
    edit(config_dir, "soil.yaml", lambda d: d["surface_water"].update(service="soilgrids-wcs"))
    refused(config_dir, "not a download")


def test_a_context_layer_cannot_take_a_national_layers_id(config_dir: Path) -> None:
    edit(config_dir, "soil.yaml", lambda d: d["layer"].update(id="potential-index"))
    refused(config_dir, "already taken")
