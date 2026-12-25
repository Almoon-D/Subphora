# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Regenerate the API answers in web/e2e/fixtures/ that come from the synthetic Spain of
tests/national_support.py (no network): ``uv run python scripts/e2e_fixtures.py``.

- A national build of two synthetic boxes, in Madrid and around Daimiel, with productive
  boreholes along their valley floors: ``national.json`` and ``explain-madrid.json``.
- Synthetic piezometric levels near Daimiel (made-up values, public place): the first
  piezometer's made-up 15-year series falls 0.4 m a year (its trend), the second's two
  years are not enough for one.
- The detailed maps of the Daimiel point and the Campos enclosure on that synthetic Spain:
  ``parcel-queued.json``, ``parcel-daimiel.json``, ``explain-parcel-daimiel.json``,
  ``soil-daimiel.json``, ``past-water-daimiel.json``, ``block-daimiel.json`` and
  ``parcel-campos.json``. Campos
  lies outside both boxes and far from every piezometer.
  Before the tap, one synthetic productive well is logged 40 m east of the first
  candidate, with one made-up reading at rest, so the tap's answer carries its value
  updated with the owner's wells and its depth with the well's private level.
- The legal panel at the Daimiel point's centre: ``legal-daimiel.json``.
- The cross-section under a 1.2 km line running east through the Daimiel point, across the
  synthetic fault: ``section-daimiel.json``.
- The recent-rainfall layer read from the recorded AEMET answers of tests/fixtures/aemet/
  (Madrid Retiro and Almería airport, the year to September 2026): ``rainfall.json``.

The fixtures recorded from real services (areas, search, map) are not touched.
"""

import asyncio
import json
import math
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from pyproj import Transformer  # noqa: E402

from subphora import __version__  # noqa: E402
from subphora.api import create_app  # noqa: E402
from subphora.config.depth import TrendSettings  # noqa: E402
from subphora.domain.depth import LevelsSource  # noqa: E402
from subphora.domain.drought import DroughtRecord, RainMemory  # noqa: E402
from subphora.domain.piezometry import Piezometer, PiezometryDataset  # noqa: E402
from subphora.model.trend import level_trend  # noqa: E402
from subphora.services.national import NationalBuilder, resolve_region  # noqa: E402
from subphora.services.rainfall import RainfallBuilder, rainfall_path, write_rainfall  # noqa: E402
from subphora.sources import CatalogueClient  # noqa: E402
from subphora.store import FileCache  # noqa: E402
from subphora.store.piezometry import write_piezometry  # noqa: E402
from tests.aemet_support import FakeAemet  # noqa: E402
from tests.national_support import FakeSpain, small_settings, terrain_elevation  # noqa: E402
from tests.support import signed_in  # noqa: E402

FIXTURES = ROOT / "web" / "e2e" / "fixtures"
BOXES = ("-3.80,40.30,-3.55,40.55", "-3.75,38.85,-3.50,39.30")
# The water table under the synthetic terrain (tests/national_support.py's valley).
DEPTH_BELOW_GROUND_M = 45.0
WELL_SPACING_M = 700.0
# The synthetic well logged before the tap: a made-up id and name, 40 m east of the spot.
SYNTHETIC_WELL_ID = "5d3c2b1a-0f9e-4d8c-8b7a-6f5e4d3c2b1a"
WELL_OFFSET_DEG = 40 / 86_000
# The synthetic well's made-up reading: 30 m below a casing top 0.5 m above the ground,
# with the pump stopped overnight.
SYNTHETIC_READING = {
    "id": "019acb2e-3c00-7000-8000-000000000017",
    "well_id": SYNTHETIC_WELL_ID,
    "measured_at": "2026-11-20T08:00:00Z",
    "depth_to_water_m": 30.0,
    "reference": "casing_top",
    "reference_height_m": 0.5,
    "measured_by": "owner",
    "pump": "stopped",
    "pump_minutes": 600,
}
# The day the rainfall layer is read: its year is October 2025 to September 2026.
RAINFALL_DAY = datetime(2026, 11, 28, 22, 0, tzinfo=UTC)
# The recorded stations kept: the two with a full year.
RAINFALL_BOX = (-4.0, 36.0, -2.0, 41.0)
# A 1.2 km line running east through the Daimiel point (area-point-daimiel.json).
SECTION_LINE = {"start": [-3.6184, 39.0675], "end": [-3.6046, 39.0675]}


def _levels(root: Path, path: Path, trend: TrendSettings) -> None:
    to_valley = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
    today = date(2026, 11, 26)

    def series(level: float, years: int, slope: float) -> list[tuple[date, float]]:
        # One made-up reading a month to December 2024, ending at ``level``, with a
        # 1 m seasonal cycle and a small alternating wobble.
        months = years * 12
        return [
            (
                date(2024 - (months - 1 - i) // 12, 12 - (months - 1 - i) % 12, 15),
                level
                - slope * (months - 1 - i) / 12
                + math.cos(2 * math.pi * (i % 12) / 12)
                + 0.2 * (-1) ** i,
            )
            for i in range(months)
        ]

    def piezometer(key: int, lon: float, lat: float, years: int) -> Piezometer:
        x, y = to_valley.transform(lon, lat)
        level = terrain_elevation(x, y) - DEPTH_BELOW_GROUND_M
        levels = series(level, years, -0.4)
        return Piezometer(
            id=str(key),
            code=f"SYN.{key}",
            name="Synthetic piezometer",
            body="ES030MSBT000",
            body_label="Synthetic body",
            longitude=lon,
            latitude=lat,
            ground_m=None,
            level_m=level,
            level_low_m=level - 1.5,
            level_high_m=level + 1.5,
            measurements=24,
            first=date(2023, 1, 15),
            last=date(2024, 12, 15),
            sources=("miteco-piezometry-db",),
            trend=level_trend(str(key), levels, trend, today),
            # The same made-up drought at both, of a water that remembers years of rain.
            drought=DroughtRecord(
                drop_m=5,
                lowest=date(2012, 9, 1),
                yearly_m=2,
                first=date(2005, 1, 1),
                last=date(2024, 12, 1),
            ),
            rain=RainMemory.YEARS,
        )

    write_piezometry(
        root / path,
        PiezometryDataset(
            sources=(
                LevelsSource(
                    service_id="miteco-piezometry-db",
                    publisher=(
                        "Ministerio para la Transición Ecológica y el Reto Demográfico (MITECO)"
                    ),
                    attribution="© MITECO, Red de seguimiento del estado cuantitativo",
                    file_name="basedatospiezometria.zip",
                    imported_at=datetime(2026, 11, 26, tzinfo=UTC),
                    levels_from=date(2023, 1, 15),
                    levels_to=date(2024, 12, 15),
                    sha256="0" * 64,
                ),
            ),
            piezometers_read=2,
            levels_read=48,
            left_out=0,
            piezometers=(
                piezometer(1, -3.625, 39.06, 15),
                piezometer(2, -3.60, 39.075, 2),
            ),
        ),
    )


def _write(name: str, body: Any) -> None:
    (FIXTURES / name).write_text(
        json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


async def _settle(client: httpx.AsyncClient, area_id: str) -> dict[str, Any]:
    while True:
        body: dict[str, Any] = (await client.get(f"/api/parcel/{area_id}")).json()
        if body["job"]["state"] in {"done", "failed"}:
            return body
        await asyncio.sleep(0.05)


async def section(api: httpx.AsyncClient) -> None:
    answer = await api.post("/api/section", json=SECTION_LINE)
    answer.raise_for_status()
    _write("section-daimiel.json", answer.json())


async def rainfall(settings: Any, root: Path) -> None:
    aemet = FakeAemet()
    async with CatalogueClient(settings.sources, __version__, aemet.transport()) as client:
        builder = RainfallBuilder(
            client, settings, FileCache(root / "cache"), aemet.key, clock=lambda: RAINFALL_DAY
        )
        layer = await builder.build(RAINFALL_BOX)
    write_rainfall(rainfall_path(settings, root), layer)


async def main(root: Path) -> None:
    settings = small_settings()
    spain = FakeSpain(wells=WELL_SPACING_M)
    regions = [r for spec in BOXES for r in resolve_region(settings, spec)]
    async with CatalogueClient(settings.sources, __version__, spain.transport()) as client:
        builder = NationalBuilder(
            client, settings, FileCache(root / "cache"), root, band_reader=spain.read_band
        )
        with ThreadPoolExecutor(max_workers=2) as executor:
            report = await builder.build(regions, executor, 2)
    if report.failed:
        raise SystemExit(f"the build failed: {report.failed}")
    _levels(root, settings.piezometry.output, settings.piezometry.trend)
    await rainfall(settings, root)
    point = json.loads((FIXTURES / "area-point-daimiel.json").read_text(encoding="utf-8"))
    campos = json.loads((FIXTURES / "area-sigpac-campos.json").read_text(encoding="utf-8"))
    transport = FakeSpain(whole_body=True, iryda=True, registers=True).transport()
    with ThreadPoolExecutor(max_workers=1) as executor:
        app = create_app(
            settings,
            root=root,
            transport=transport,
            executor=executor,
            band_reader=FakeSpain().read_band,
        )
        async with app.router.lifespan_context(app), signed_in(app, settings, root) as api:
            _write("national.json", (await api.get("/api/national")).json())
            _write("rainfall.json", (await api.get("/api/national/rainfall")).json())
            explained = await api.get("/api/national/explain", params={"lon": -3.70, "lat": 40.42})
            _write("explain-madrid.json", explained.json())
            lon, lat = point["centre"]
            params = {"lon": lon, "lat": lat, "region": point["region_code"]}
            _write("legal-daimiel.json", (await api.get("/api/legal", params=params)).json())
            queued = (await api.post("/api/parcel", json=point)).json()
            _write("parcel-queued.json", queued)
            daimiel = await _settle(api, queued["job"]["id"])
            _write("parcel-daimiel.json", daimiel)
            first = daimiel["job"]["analysis"]["candidates"][0]
            well = {
                "id": SYNTHETIC_WELL_ID,
                "name": "Synthetic well",
                "longitude": round(first["longitude"] + WELL_OFFSET_DEG, 7),
                "latitude": round(first["latitude"], 7),
                "outcome": "productive",
            }
            logged = await api.put(f"/api/wells/{SYNTHETIC_WELL_ID}", json=well)
            logged.raise_for_status()
            read = await api.post("/api/wells/readings", json={"readings": [SYNTHETIC_READING]})
            read.raise_for_status()
            tapped = await api.get(
                f"/api/parcel/{queued['job']['id']}/explain",
                params={"lon": first["longitude"], "lat": first["latitude"]},
            )
            _write("explain-parcel-daimiel.json", tapped.json())
            soil = await api.get(
                f"/api/parcel/{queued['job']['id']}/soil", params={"lon": lon, "lat": lat}
            )
            _write("soil-daimiel.json", soil.json())
            past_water = await api.get(f"/api/parcel/{queued['job']['id']}/past-water")
            past_water.raise_for_status()
            _write("past-water-daimiel.json", past_water.json())
            block = await api.get(f"/api/parcel/{queued['job']['id']}/block")
            block.raise_for_status()
            _write("block-daimiel.json", block.json())
            started = (await api.post("/api/parcel", json=campos)).json()
            _write("parcel-campos.json", await _settle(api, started["job"]["id"]))
            await section(api)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(main(Path(folder)))
