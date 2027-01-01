# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The interpretive block under a detailed map (decision 0051): the point-in-outline test,
the model's consistency rules, and the API on the synthetic Spain: a block across the
synthetic fault, its water table and trend from the imported levels, and every way an
area gets no block; and what stands on its ground (decision 0075): the constructions of the
national map's tiles and the wells known there."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from subphora.config import Settings
from subphora.domain.block import (
    BlockBorehole,
    BlockColumn,
    BlockWater,
    ConstructionKind,
    SubsurfaceBlock,
    WellKind,
)
from subphora.domain.section import SectionGap
from subphora.domain.views import KnownWater
from subphora.domain.wells import Well, WellOutcome, WellRecord
from subphora.geo.grid import transform_xy
from subphora.model.section import inside_rings
from subphora.services.ground_cover import block_wells, read_tile
from tests.national_support import BASE_TILE, FakeSpain
from tests.parcel_support import parcel_settings, point_area, polygon_area, serve, write_levels
from tests.unit.test_parcel_jobs import analyse, square_m2


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


# ── The pieces ─────────────────────────────────────────────────────────────────────────

_SQUARE = ((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0))
_HOLE = ((4.0, 4.0), (6.0, 4.0), (6.0, 6.0), (4.0, 6.0), (4.0, 4.0))


def test_a_point_is_inside_a_polygon_but_not_its_hole() -> None:
    assert inside_rings(2, 2, [(_SQUARE,)])
    assert not inside_rings(12, 2, [(_SQUARE,)])
    assert not inside_rings(5, 5, [(_SQUARE, _HOLE)])
    assert inside_rings(5, 5, [(_SQUARE,)])
    assert not inside_rings(5, 5, [])


def _water(**figures: Any) -> dict[str, Any]:
    return {"state": "estimated", "elevation_m": 600.0, "low_m": 598.0, "high_m": 602.0} | figures


def _fall(low: float, middle: float, high: float) -> dict[str, float]:
    return {"drought_drop_low_m": low, "drought_drop_m": middle, "drought_drop_high_m": high}


def test_a_water_table_has_its_figures_and_a_trend_or_its_reason() -> None:
    BlockWater.model_validate(_water(trend_reason="not_enough_years"))
    BlockWater.model_validate(_water(slope_m_per_year=-0.5, slope_low=-0.7, slope_high=-0.3))
    BlockWater.model_validate({"state": "unknown", "reason": "not_imported"})
    BlockWater.model_validate(_water(trend_reason="not_enough_years", **_fall(1, 3, 9)))
    for wrong in (
        _water(),  # neither a trend nor why not
        _water(slope_m_per_year=-0.5, trend_reason="not_enough_years"),
        _water(slope_m_per_year=-0.5, slope_low=-0.7, slope_high=None),
        {"state": "estimated", "trend_reason": "not_enough_years"},
        {"state": "unknown"},
        {"state": "unknown", "reason": "not_imported", "slope_m_per_year": 1.0},
        # A drought's fall comes whole, in order, and only under a known level.
        _water(trend_reason="not_enough_years", drought_drop_m=3),
        _water(trend_reason="not_enough_years", **_fall(3, 1, 9)),
        {"state": "unknown", "reason": "not_imported"} | _fall(1, 3, 9),
    ):
        with pytest.raises(ValidationError):
            BlockWater.model_validate(wrong)


def _column(**figures: Any) -> dict[str, Any]:
    return {
        "row": 0,
        "column": 0,
        "x": 0.0,
        "y": 0.0,
        "inside": True,
        "ground_m": 600.0,
        "evidence": None,
        "evidence_m": None,
        "reach_m": 30.0,
        "units": [0, None],
        "confidence": [0.3, None],
        "water": {"state": "unknown", "reason": "not_imported"},
    } | figures


def test_a_column_pairs_each_unit_with_its_confidence() -> None:
    BlockColumn.model_validate(_column())
    for wrong in (
        _column(confidence=[0.3]),
        _column(confidence=[None, None]),
        _column(confidence=[1.5, None]),
        _column(ground_m=None),
        _column(evidence="bedding"),
    ):
        with pytest.raises(ValidationError):
            BlockColumn.model_validate(wrong)


def _estimated() -> dict[str, Any]:
    return {
        "first": [0, 0],
        "first_share": [0.6, 0.6],
        "second": [1, 1],
        "second_share": [0.3, 0.3],
        "logs": [0, 0],
        "right": [0.4, 0.4],
        "nearest_log_m": None,
    }


def _composition(**figures: Any) -> dict[str, Any]:
    return {
        "groups": [
            {"index": 0, "id": "coarse", "water": "usual"},
            {"index": 1, "id": "fine", "water": "rare"},
        ],
        "min_right": 0.5,
        "sure_right": 0.75,
        "logs_used": 0,
        "logs_asked": 0,
        "check": {
            "wells": 10,
            "rows": 100,
            "right": 0.7,
            "map_right": 0.5,
            "surface_right": 0.4,
            "commonest_right": 0.3,
        },
        "columns": [_estimated(), _estimated()],
    } | figures


def _block(**figures: Any) -> dict[str, Any]:
    return {
        "area_id": "0123456789abcdef",
        "crs": "EPSG:25830",
        "built_at": datetime(2026, 12, 9, tzinfo=UTC),
        "bounds": (0.0, 0.0, 50.0, 25.0),
        "spacing_m": 25.0,
        "row_m": 10.0,
        "depth_m": 20.0,
        "columns_x": 2,
        "rows_y": 1,
        "units": [{"index": 0, "label": "Calizas"}],
        "columns": [_column(), _column(column=1, x=25.0)],
        "boreholes": [],
        "outline": [],
        "thresholds": (0.4, 0.7),
        "horizons_years": (10, 20),
        "window_years": 10.0,
        "min_years": 8.0,
        "trend_interval": 0.3,
        "soil": None,
        "sources": {},
        "levels": [],
        "gaps": ["no_borehole_logs"],
        "composition": _composition(),
    } | figures


def test_a_block_is_whole_ordered_and_says_what_it_lacks() -> None:
    SubsurfaceBlock.model_validate(_block())
    for wrong in (
        _block(columns_x=3),
        _block(columns=[_column(column=1, x=25.0), _column()]),
        _block(depth_m=30.0),
        _block(units=[]),
        _block(units=[{"index": 1, "label": None}]),
        _block(gaps=[]),
        _block(composition=_composition(columns=[_estimated()])),
        _block(composition=_composition(columns=[_estimated(), None])),
        _block(thresholds=(0.8, 0.7)),
    ):
        with pytest.raises(ValidationError):
            SubsurfaceBlock.model_validate(wrong)


def test_the_block_cannot_be_wider_than_a_section(settings: Settings) -> None:
    section = settings.section
    for block in ({"min_side_m": 50}, {"max_side_m": section.max_length_m + 1}):
        with pytest.raises(ValidationError):
            section.model_validate(
                section.model_dump() | {"block": section.block.model_dump() | block}
            )


# ── The API ────────────────────────────────────────────────────────────────────────────


async def _block_of(client: httpx.AsyncClient, area: Any) -> httpx.Response:
    _, body = await analyse(client, area)
    return await client.get(f"/api/parcel/{body['job']['id']}/block")


async def test_a_point_gets_its_block_across_the_fault(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        answer = await _block_of(client, point_area())
    assert answer.status_code == 200
    body = answer.json()
    block = SubsurfaceBlock.model_validate(body)
    assert block.label == "interpretation"
    # A 100 m disc widened to the least side: 200 m, in 25 m columns.
    west, south, east, north = block.bounds
    assert east - west == pytest.approx(200)
    assert north - south == pytest.approx(200)
    assert (block.columns_x, block.rows_y) == (8, 8)
    assert block.spacing_m == pytest.approx(25)
    assert len(block.columns[0].units) == round(block.depth_m / block.row_m)
    # The disc's outline: the corners lie outside it, the centre inside.
    assert block.outline
    inside = {(c.row, c.column): c.inside for c in block.columns}
    assert not inside[(0, 0)]
    assert inside[(4, 4)]
    labels = {u.label for u in block.units}
    assert labels >= {"Margas", "Areniscas"}  # the fault runs through the centre
    rows = [u for c in block.columns for u in c.units]
    assert None in rows  # below the evidence: unknown, drawn as such
    assert {u for u in rows if u is not None} >= {0, 1}
    assert {c.water.reason for c in block.columns} == {"not_imported"}
    assert SectionGap.NO_WATER_TABLE in block.gaps
    # The borehole's log goes into the most probable composition of every column.
    assert block.composition.logs_used == 1
    assert len(block.composition.columns) == len(block.columns)
    assert all(c and c.logs[0] == 1 for c in block.composition.columns)
    assert SectionGap.NO_BOREHOLE_LOGS not in block.gaps
    assert "borehole_logs" in block.sources
    assert block.soil is not None
    assert block.soil.state == "complete"
    assert set(block.sources) >= {"terrain", "lithology", "bedding", "groundwater_bodies"}


async def test_the_water_table_and_its_trend_come_from_the_imported_levels(
    settings: Settings, tmp_path: Path
) -> None:
    write_levels(settings, tmp_path)
    async with serve(settings, tmp_path) as client:
        body = (await _block_of(client, point_area())).json()
    block = SubsurfaceBlock.model_validate(body)
    waters = [c.water for c in block.columns]
    estimated = [w for w in waters if w.state == "estimated"]
    assert estimated
    # The synthetic piezometer falls 0.5 m a year: the trend is a fall, with its range.
    trended = [w for w in estimated if w.slope_m_per_year is not None]
    assert trended
    assert all(
        w.slope_low is not None and w.slope_high is not None and w.slope_low < 0 for w in trended
    )
    assert trended[0].slope_m_per_year == pytest.approx(-0.5, abs=0.1)
    # And how far it would fall in a drought.
    assert all(w.drought_drop_m is not None and w.drought_drop_m > 0 for w in estimated)
    assert [s.service_id for s in block.levels] == ["miteco-piezometry-db"]
    assert SectionGap.NO_WATER_TABLE not in block.gaps


async def test_a_polygon_block_follows_its_outline(settings: Settings, tmp_path: Path) -> None:
    ring = [(-3.703, 40.418), (-3.697, 40.418), (-3.697, 40.4215), (-3.703, 40.418)]
    async with serve(settings, tmp_path) as client:
        answer = await _block_of(client, polygon_area(ring, square_m2(ring)))
    block = SubsurfaceBlock.model_validate(answer.json())
    west, _south, east, _north = block.bounds
    assert east - west == pytest.approx(509, abs=5)  # 0.006° of longitude at 40.4°
    assert block.columns_x == 20
    # A triangle: its south-east corner is in, its north-west corner out.
    corners = {(c.row, c.column): c.inside for c in block.columns}
    assert corners[(0, block.columns_x - 1)]
    assert not corners[(block.rows_y - 1, 0)]


async def test_a_block_waits_for_its_map(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        answer = await client.get("/api/parcel/0123456789abcdef/block")
    assert answer.status_code == 404
    assert answer.json()["code"] == "unknown_job"


async def test_a_large_area_is_refused(tmp_path: Path) -> None:
    settings = parcel_settings()
    section = settings.section
    small = section.model_copy(
        update={"block": section.block.model_copy(update={"min_side_m": 100, "max_side_m": 150})}
    )
    settings = settings.model_copy(update={"section": small})
    async with serve(settings, tmp_path) as client:
        answer = await _block_of(client, point_area())
    assert answer.status_code == 422
    assert answer.json()["code"] == "too_large"


async def test_a_failed_download_fails_the_block(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
    # The map is kept on disk; the geological services now fail.
    async with serve(settings, tmp_path, FakeSpain(fail={"mapas.igme.es": 500})) as client:
        answer = await client.get(f"/api/parcel/{body['job']['id']}/block")
    assert answer.status_code == 502
    assert answer.json()["code"] == "upstream_error"


async def test_a_slow_service_times_the_block_out(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
    async with serve(settings, tmp_path, FakeSpain(timeout=frozenset({"mapas.igme.es"}))) as client:
        answer = await client.get(f"/api/parcel/{body['job']['id']}/block")
    assert answer.status_code == 504
    assert answer.json()["code"] == "upstream_timeout"


# ── What stands on the ground ──────────────────────────────────────────────────────────


def test_a_tile_gives_its_buildings_and_ponds(settings: Settings) -> None:
    constructions = settings.section.block.constructions
    tile = (15, 16054, 12510)
    found = read_tile(BASE_TILE.read_bytes(), tile, constructions, "EPSG:25830")
    kinds = [kind for kind, _ in found]
    assert kinds.count(ConstructionKind.BUILDING) == 24
    assert kinds.count(ConstructionKind.POND) == 5
    assert all(polygon["type"] == "Polygon" for _, polygon in found)
    assert read_tile(b"", tile, constructions, "EPSG:25830") == []


async def test_a_block_has_the_constructions_inside_it(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        answer = await _block_of(client, point_area())
    assert answer.headers["cache-control"] == "no-store"  # it may hold the owner's wells
    block = SubsurfaceBlock.model_validate(answer.json())
    west, south, east, north = block.bounds
    assert sorted(c.kind for c in block.constructions) == ["building", "building", "pond"]
    for construction in block.constructions:
        xs, ys = zip(*construction.rings[0], strict=True)
        assert west <= (min(xs) + max(xs)) / 2 <= east
        assert south <= (min(ys) + max(ys)) / 2 <= north
    assert block.sources["constructions"].service_id == "ign-base-tiles"
    assert SectionGap.CONSTRUCTIONS_INCOMPLETE not in block.gaps


@pytest.mark.parametrize("status", [403, 500])
async def test_a_block_does_without_the_constructions(
    settings: Settings, tmp_path: Path, status: int
) -> None:
    spain = FakeSpain(fail={"vt-mapabase.idee.es": status})
    async with serve(settings, tmp_path, spain) as client:
        answer = await _block_of(client, point_area())
    assert answer.status_code == 200
    block = SubsurfaceBlock.model_validate(answer.json())
    assert block.constructions == ()
    # 403 is how the service says it has no tile there; anything else is a failure, said so.
    assert (SectionGap.CONSTRUCTIONS_INCOMPLETE in block.gaps) == (status == 500)


async def test_too_many_constructions_leave_the_largest(settings: Settings, tmp_path: Path) -> None:
    section = settings.section
    fewer = section.block.constructions.model_copy(update={"max_count": 1})
    block_settings = section.block.model_copy(update={"constructions": fewer})
    small = section.model_copy(update={"block": block_settings})
    async with serve(settings.model_copy(update={"section": small}), tmp_path) as client:
        answer = await _block_of(client, point_area())
    block = SubsurfaceBlock.model_validate(answer.json())
    assert len(block.constructions) == 1
    assert SectionGap.CONSTRUCTIONS_INCOMPLETE in block.gaps


def test_the_wells_of_a_block_are_the_owners_and_the_known_ones(settings: Settings) -> None:
    crs = "EPSG:25830"
    x, y = transform_xy(-3.70, 40.42, "EPSG:4326", crs)
    box = (x - 100, y - 100, x + 100, y + 100)

    def at(east: float) -> dict[str, float]:
        lon, lat = transform_xy(x + east, y, crs, "EPSG:4326")
        return {"longitude": lon, "latitude": lat}

    def place(kind: str, east: float, water: bool | None, **told: float) -> dict[str, Any]:
        figures = {"distance_m": 0.0, "position_m": 10.0, "water": water}
        return {"kind": kind, **figures, **at(east), **told}

    known = KnownWater.model_validate(
        {
            "within_m": 5000,
            "places": [
                place("piezometer", 10, True, level_m=12.0),
                place("registered", 20, None, depth_m=80.0),
                place("old_well", 30, True, level_m=5.0),
                place("old_well", 40, True, level_m=6.0),
                place("borehole", 50, True, depth_m=90.0),
                place("piezometer", 500, True, level_m=12.0),
            ],
        }
    )
    own = WellRecord(
        well=Well(
            id="5d3c2b1a-0f9e-4d8c-8b7a-6f5e4d3c2b1a",
            name="Pozo de prueba",
            depth_m=0,
            outcome=WellOutcome.UNKNOWN,
            **at(0),
        ),
        readings=(),
    )
    boreholes = [BlockBorehole(x=x + 40, y=y, kind="Sondeo", depth_m=60, ground_m=None)]
    wells = block_wells(known, [own], boreholes, box, crs, settings)
    # Left out: the old well that is the public borehole, the State's borehole (drawn among
    # them) and the piezometer outside the box. A depth of 0 is no depth.
    assert [(w.kind, w.depth_m, w.level_m) for w in wells] == [
        (WellKind.OWN, None, None),
        (WellKind.PIEZOMETER, None, 12.0),
        (WellKind.REGISTERED, 80.0, None),
        (WellKind.OLD_WELL, None, 5.0),
    ]
    assert block_wells(None, [], boreholes, box, crs, settings) == ()
