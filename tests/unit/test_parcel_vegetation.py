# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The late-summer vegetation anomaly on the detailed map (decision 0045): computed at the
bands' resolution on synthetic composites, read over the area only and only where the
national validation admitted it in a domain of the area, and listed among its inputs."""

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from rasterio.transform import from_origin

from subphora.config import Settings
from subphora.domain.validation import CriterionTrial, DomainValidation, TrialOutcome
from subphora.geo.grid import GridWindow
from subphora.geo.raster import write_geotiff
from subphora.services import parcel as parcel_service
from subphora.services.parcel_compute import vegetation_grid
from tests.national_support import FakeSpain
from tests.parcel_support import parcel_settings, point_area, serve
from tests.unit.test_parcel_jobs import analyse
from tests.unit.test_validation import _validated

# The synthetic groundwater body under Madrid (tests/national_support.py).
BODY = "ES030MSBT000"


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


def test_the_detailed_anomaly_keeps_each_10_m_pixel_and_masks_irrigated_land(
    settings: Settings,
) -> None:
    dataset = settings.national.datasets.vegetation
    # A 10 m composite, 6 km wide: NDVI 0.5 on a 100 m strip in the middle, 0.2 elsewhere.
    west, north, size = 437_000.0, 4_478_000.0, 600
    xs = west + (np.arange(size) + 0.5) * 10
    values = np.broadcast_to(np.where(np.abs(xs - 440_000) <= 50, 0.5, 0.2), (size, size))
    composite = write_geotiff(
        values.astype(np.float32), from_origin(west, north, 10, 10), "EPSG:25830"
    )
    window = GridWindow(
        crs="EPSG:25830", cell_m=5.0, west=west, north=north, width=1200, height=1200
    )
    irrigated = np.zeros(window.shape, dtype=np.float32)
    irrigated[:, :100] = 1.0  # the window's first 500 m are irrigated
    grid = vegetation_grid(window, [composite], irrigated, dataset)
    middle = grid[600]
    columns = west + (np.arange(1200) + 0.5) * 5
    strip = np.abs(columns - 440_000) <= 50
    # The strip stays 0.3 greener than the dry land, less its own share of the mean.
    assert np.nanmin(middle[strip]) > 0.25
    # The dry land is no greener than its neighbourhood (a little browner near the strip).
    assert np.nanmax(middle[~strip]) < 1e-6
    assert np.nanmin(middle[~strip]) < 0
    # Each 5 m cell takes its 10 m pixel: two neighbours share a value, never smoothed.
    assert set(np.round(middle[strip], 4)) == {np.round(middle[strip][0], 4)}
    assert np.isnan(grid[:, :100]).all()


def _admitting(domain: str) -> DomainValidation:
    body = _validated().model_dump()
    auc = body["auc"]
    trial = CriterionTrial(
        criterion="vegetation",
        outcome=TrialOutcome.IMPROVES,
        auc_without=auc,
        auc_with=auc,
        gain=0.05,
        gain_low=0.01,
        gain_high=0.09,
    )
    return DomainValidation.model_validate(
        {**body, "domain": domain, "label": domain, "trials": [trial.model_dump()]}
    )


def _validations(monkeypatch: pytest.MonkeyPatch, found: dict[str, DomainValidation]) -> None:
    def validations(_self: Any, _bounds: Any, _crs: str) -> dict[str, DomainValidation]:
        return found

    monkeypatch.setattr(parcel_service.ParcelMapService, "_validations", validations)


async def test_an_admitting_domain_reads_the_area_at_10_m_and_lists_the_vegetation(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _validations(monkeypatch, {BODY: _admitting(BODY)})
    spain = FakeSpain()
    async with serve(settings, tmp_path, spain) as client:
        _, body = await analyse(client, point_area())
    analysis = body["job"]["analysis"]
    summary = analysis["summary"]
    contributions = {c["criterion"]: c for c in summary["contributions"]}
    assert "vegetation" in contributions
    source = contributions["vegetation"]["source"]
    assert source["service_id"] == "sentinel-cogs"
    assert source["detail"]["cell_m"] == 10
    assert source["detail"]["edition"] is not None
    assert "vegetation" not in {m["criterion"] for m in summary["missing"]}
    # The domain's admission came from the national validation, carried over.
    (validation,) = [v for v in summary["validation"] if v["domain"] == BODY]
    assert [t["outcome"] for t in validation["trials"]] == ["improves"]
    assert "vegetation_anomaly" in analysis["layers"]
    assert "vegetation-anomaly" in [layer["id"] for layer in body["layers"]]
    assert analysis["sources"]["vegetation"]["service_id"] == "sentinel-cogs"
    # Every band was read over the area's window only, at the bands' full resolution.
    assert spain.bands_read
    assert all(box is not None for box in spain.boxes_read)
    west, south, east, north = spain.boxes_read[0] or (0, 0, 0, 0)
    assert east - west < 0.1
    assert north - south < 0.1


async def test_without_an_admitting_domain_nothing_is_read_and_it_says_not_admitted(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    measured = _admitting(BODY).model_dump()
    measured["trials"][0].update(outcome="no_gain", gain=0.0, gain_low=-0.02, gain_high=0.02)
    _validations(monkeypatch, {BODY: DomainValidation.model_validate(measured)})
    spain = FakeSpain()
    async with serve(settings, tmp_path, spain) as client:
        _, body = await analyse(client, point_area())
    summary = body["job"]["analysis"]["summary"]
    missing = {m["criterion"]: m["reason"] for m in summary["missing"]}
    assert missing["vegetation"] == "not_admitted"
    assert "vegetation_anomaly" not in body["job"]["analysis"]["layers"]
    assert "vegetation-anomaly" not in [layer["id"] for layer in body["layers"]]
    assert "vegetation" not in body["job"]["analysis"]["sources"]
    assert [href for href in spain.bands_read if "sentinel" in href] == []
