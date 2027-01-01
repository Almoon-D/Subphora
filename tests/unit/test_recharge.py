# Copyright (c) 2026 Almoon-D. All rights reserved.
"""How much rain soaks down under a land (decision 0076): the figures of the years, the sum
over a land, where it is unknown, and the files written and read again. Made-up grids."""

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from affine import Affine
from numpy.typing import NDArray
from pydantic import ValidationError

from subphora.__main__ import main
from subphora.config import CONFIG_DIR, Settings, load_settings
from subphora.domain.recharge import NOT_COMPUTED, AreaRecharge, RechargeUnknown
from subphora.geo.grid import GridWindow
from subphora.geo.raster import RasterReadError, read_bands, write_counts
from subphora.model.recharge import area_recharge, yearly_figures
from subphora.services.recharge import build, recharge_of, recharge_source

SETTINGS = load_settings()
RECHARGE = SETTINGS.recharge
SOURCE = recharge_source(SETTINGS)
NAN = float("nan")


def _area(mean: list[float], dry: list[float], good: list[float]) -> AreaRecharge:
    return area_recharge(np.array(mean), np.array(dry), np.array(good), 10_000, RECHARGE, SOURCE)


def test_few_years_reach_the_mean_where_a_few_wet_ones_bring_the_water() -> None:
    years = np.array([[0.0, 10.0, NAN]] * 8 + [[100.0, 10.0, 5.0]] * 2)
    mean, dry, good = yearly_figures(years, 0.2)
    assert mean[:2].tolist() == [20, 10]
    assert dry[:2].tolist() == [0, 10]
    assert good[:2].tolist() == [2, 10]
    # A year missing leaves the cell without figures.
    assert np.isnan([mean[2], good[2]]).all()


def test_a_land_adds_its_cells_in_cubic_metres() -> None:
    # Half at 40 mm and half at 60 mm over one hectare: 50 litres per square metre.
    found = _area([40, 60], [4, 6], [9, 12])
    assert found.state == "estimated"
    assert (found.mean_mm, found.mean_m3, found.dry_m3) == (50, 500, pytest.approx(50))
    assert found.good_share == pytest.approx(10.5 / RECHARGE.years)
    assert (found.counted_share, found.dry_share) == (1, RECHARGE.dry_share)
    assert (found.from_year, found.to_year) == (1994, 2024)
    assert found.margin is not None
    assert (found.margin.factor, found.margin.holds) == (2, RECHARGE.margin.holds)
    assert found.source is not None
    assert found.source.retrieved_at == datetime(2027, 1, 1, tzinfo=UTC)
    assert found.source.resolution_m == 500


def test_only_the_part_over_an_aquifer_counts() -> None:
    found = _area([0, 40, NAN, 40], [0, 4, NAN, 4], [30, 9, NAN, 9])
    assert found.counted_share == 0.5
    assert (found.mean_mm, found.mean_m3) == (40, 200)
    assert found.good_share == pytest.approx(9 / RECHARGE.years)


def test_where_the_model_counts_none_it_is_unknown_not_zero() -> None:
    outside = _area([0, 0], [0, 0], [30, 30])
    assert (outside.reason, outside.mean_m3) == (RechargeUnknown.OUTSIDE_AQUIFERS, None)
    assert _area([NAN], [NAN], [NAN]).reason is RechargeUnknown.NO_DATA
    assert _area([], [], []).reason is RechargeUnknown.NO_DATA


def test_a_figure_never_comes_without_its_margin_and_source() -> None:
    data = _area([40], [4], [9]).model_dump()
    for wrong, match in (
        ({"margin": None}, "its margin and its source"),
        ({"source": None}, "its margin and its source"),
        ({"dry_m3": 1e9}, "below the mean"),
        ({"state": "unknown"}, "says why"),
        ({"reason": "no_data"}, "every figure"),
    ):
        with pytest.raises(ValidationError, match=match):
            AreaRecharge.model_validate(data | wrong)
    assert NOT_COMPUTED.reason is RechargeUnknown.NOT_COMPUTED


# ── The files ─────────────────────────────────────────────────────────────────


def _months(folder: Path, skip: tuple[int, int] | None = None) -> None:
    """Two-by-two monthly grids of 500 m cells: 1 mm a month in the north-west (12 in every
    fifth year), 0.02 in the north-east, none in the south-west and no value in the
    south-east."""
    head = (
        "ncols 2\nnrows 2\nxllcorner 400000\nyllcorner 4400000\ncellsize 500\nNODATA_value -9999\n"
    )
    for year in range(RECHARGE.first_year, RECHARGE.last_year + 1):
        for month in range(1, 13):
            if (year, month) == skip:
                continue
            hydrological = year if month >= 10 else year - 1
            wet = 12 if (hydrological - RECHARGE.first_year) % 5 == 0 else 1
            (folder / f"infil{year}_{month}.asc").write_text(f"{head}{wet} 0.02\n0 -9999\n")


def test_a_file_is_built_from_the_months_and_read_back_over_a_land(tmp_path: Path) -> None:
    (tmp_path / "asc").mkdir()
    _months(tmp_path / "asc")
    said: list[str] = []
    path = build(tmp_path / "asc", "mainland", SETTINGS, tmp_path, said.append)
    assert path == RECHARGE.path(tmp_path, "mainland")
    assert (said[0], said[-1]) == ("1994-1995", "2023-2024")
    mean, dry, good = (band.data.tolist() for band in read_bands(path))
    none = 65535
    # (24 x 12 + 6 x 144) / 30 = 38.4; a little is never none.
    assert mean == [[38, 1], [0, none]]
    assert dry == [[12, 0], [0, none]]
    assert good[0][0] == 6

    window = GridWindow("EPSG:25830", 100.0, 400_000.0, 4_401_000.0, 10, 10)

    def over(rows: slice, columns: slice) -> AreaRecharge:
        inside: NDArray[np.bool_] = np.zeros(window.shape, dtype=bool)
        inside[rows, columns] = True
        only = RECHARGE.model_copy(update={"files": {"mainland": RECHARGE.files["mainland"]}})
        return recharge_of(window, inside, 250_000, only, SOURCE, tmp_path)

    north_west = over(slice(0, 5), slice(0, 5))
    assert north_west.mean_m3 == pytest.approx(38 * 250)
    assert north_west.good_share == pytest.approx(0.2)
    assert over(slice(5, 10), slice(0, 5)).reason is RechargeUnknown.OUTSIDE_AQUIFERS
    assert over(slice(5, 10), slice(5, 10)).reason is RechargeUnknown.NO_DATA
    assert over(slice(0, 10), slice(0, 5)).counted_share == pytest.approx(0.5)


def test_months_missing_or_an_unknown_grid_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("subphora.config.CONFIG_DIR", tmp_path)
    assert main(["recharge", "build", "moon", str(tmp_path)]) == 2
    assert "mainland, canaries" in capsys.readouterr().out
    assert main(["recharge", "build", "mainland", str(tmp_path)]) == 1
    assert "no monthly grid" in capsys.readouterr().out
    _months(tmp_path, skip=(RECHARGE.last_year, 9))
    with pytest.raises(ValueError, match="are missing"):
        build(tmp_path, "mainland", SETTINGS, tmp_path, lambda _: None)
    for month in range(9, 13):
        (tmp_path / f"infil{RECHARGE.last_year}_{month}.asc").unlink(missing_ok=True)
    with pytest.raises(ValueError, match="2024-9 is not in"):
        build(tmp_path, "mainland", SETTINGS, tmp_path, lambda _: None)
    assert not (tmp_path / "defaults").exists()


def test_the_command_writes_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("subphora.config.CONFIG_DIR", tmp_path)
    _months(tmp_path)
    assert main(["recharge", "build", "canaries", str(tmp_path)]) == 0
    assert "canaries.tif written" in capsys.readouterr().out


def test_a_raster_that_cannot_be_read_says_so(tmp_path: Path) -> None:
    path = tmp_path / "a.tif"
    path.write_bytes(b"not a raster")
    with pytest.raises(RasterReadError, match="not a readable raster"):
        read_bands(path)
    (tmp_path / "b.asc").write_text(
        "ncols 1\nnrows 1\nxllcorner 0\nyllcorner 0\ncellsize 1\nNODATA_value -9999\n3\n"
    )
    with pytest.raises(RasterReadError, match="has no CRS"):
        read_bands(tmp_path / "b.asc")
    path.write_bytes(
        write_counts([np.array([[NAN, 2.0]])], Affine(1, 0, 0, 0, -1, 1), "EPSG:25830")
    )
    (band,) = read_bands(path)
    assert (band.data.tolist(), band.nodata, band.crs) == ([[65535, 2]], 65535, "EPSG:25830")


def _at(x: float, y: float, crs: str) -> AreaRecharge:
    window = GridWindow(crs, 5.0, x, y, 20, 20)
    inside = np.ones(window.shape, dtype=bool)
    return recharge_of(window, inside, 10_000, RECHARGE, SOURCE, CONFIG_DIR)


def test_the_kept_files_cover_the_mainland_and_both_archipelagos() -> None:
    # Public places: the plain of Daimiel, Palma's, the middle of Gran Canaria; and the sea.
    for x, y, crs in (
        (445_000, 4_326_000, "EPSG:25830"),
        (475_000, 4_385_000, "EPSG:25831"),
        (442_000, 3_092_000, "EPSG:4083"),
    ):
        found = _at(x, y, crs)
        assert found.state == "estimated", crs
        assert 1 <= (found.mean_mm or 0) < 1000
        assert found.source is not None
        assert "SIMPA" in found.source.attribution
    assert _at(-300_000, 3_800_000, "EPSG:25830").reason is RechargeUnknown.NO_DATA


def test_the_settings_refuse_what_makes_no_sense() -> None:
    data = SETTINGS.model_dump()
    data["recharge"]["service"] = "nobody"
    with pytest.raises(ValidationError, match="nobody"):
        Settings.model_validate(data)
    for wrong in ({"dry_share": 0.6}, {"years": 3}, {"files": {}}):
        with pytest.raises(ValidationError):
            type(RECHARGE).model_validate(RECHARGE.model_dump() | wrong)
