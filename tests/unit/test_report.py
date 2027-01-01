# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The per-area PDF report and the export pack, on the synthetic Spain: every section and
attribution in the PDF, a missing input written as missing, the pack's GIS files opening
with their CRS declared, field records and their files only when asked, and the refusals."""

import csv
import hashlib
import io
import json
import re
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pyogrio
import pytest
import rasterio
from pypdf import PdfReader

from subphora.config import REPO_ROOT, Settings, load_settings
from subphora.domain.aoi import AreaOfInterest
from subphora.domain.comparison import AreaComparison, GroundState
from subphora.domain.drought import DroughtOutlook, DroughtUnknown, LevelCourse, RainMemory
from subphora.domain.field import ObservationKind
from subphora.domain.legal import LegalState
from subphora.domain.old_boreholes import OldBorehole, OldBoreholes, PumpingTest
from subphora.domain.parcel_map import AreaAnalysis
from subphora.domain.provenance import Provenance
from subphora.domain.recharge import AreaRecharge, RechargeUnknown
from subphora.domain.registered_wells import DepthAround, RegisteredWell, RegisteredWells
from subphora.domain.validation import NO_BODY
from subphora.model.validation import not_validated
from subphora.report.catalogue import Catalogue, CatalogueError
from subphora.report.document import _Writer, fetcher
from subphora.services.export import Missing
from subphora.services.recharge import recharge_source
from tests.national_support import FakeSpain
from tests.parcel_support import (
    local,
    parcel_settings,
    point_area,
    polygon_area,
    serve,
    write_levels,
)
from tests.unit.test_comparison import farm, halves
from tests.unit.test_parcel_jobs import analyse
from tests.unit.test_wells import well

# The datasets a detailed map reads (services/parcel.py), each named in the report.
DATASETS = (
    "permeability",
    "terrain",
    "soil",
    "groundwater_bodies",
    "water_points",
    "faults",
    "bedding",
    "lithology",
)
PHOTO = b"\xff\xd8\xff\xe0 synthetic jpeg bytes"
SECTIONS = (
    "Informe de potencial de agua subterránea",
    "Resumen del área",
    "Mapas",
    "Puntos candidatos",
    "Acierto medido del modelo",
    "Observaciones de campo",
    "Fuentes, fechas y atribuciones",
    "Limitaciones",
    "Aviso legal",
)


@pytest.fixture
def settings() -> Settings:
    return parcel_settings()


def pdf_text(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    text = "\n".join(page.extract_text() for page in reader.pages)
    return re.sub(r"\s+", " ", text)


def observations(area_id: str, lon: float, lat: float) -> list[dict[str, Any]]:
    fix = {"longitude": lon, "latitude": lat, "accuracy_m": 4.0, "fixed_at": "2026-11-26T10:00:00Z"}
    note = {
        "id": str(uuid.uuid7()),
        "kind": "note",
        "recorded_at": "2026-11-26T10:00:05Z",
        "position": fix,
        "target": {"area_id": area_id, "rank": 1, "longitude": lon, "latitude": lat},
        "text": "Afloramiento de calizas",
    }
    photo = {
        "id": str(uuid.uuid7()),
        "kind": "photo",
        "recorded_at": "2026-11-26T10:01:00Z",
        "position": fix,
        "target": None,
        "text": "Brocal",
        "media": {
            "content_type": "image/jpeg",
            "size_bytes": len(PHOTO),
            "sha256": hashlib.sha256(PHOTO).hexdigest(),
        },
    }
    # Far from the area and guided nowhere in it: not the area's.
    elsewhere = {
        **note,
        "id": str(uuid.uuid7()),
        "target": None,
        "position": {**fix, "longitude": -5.0},
    }
    return [note, photo, elsewhere]


async def record_field(client: httpx.AsyncClient, area_id: str, lon: float, lat: float) -> None:
    records = observations(area_id, lon, lat)
    sent = await client.post("/api/field/observations", json={"observations": records})
    assert sent.status_code == 200
    stored = await client.put(
        f"/api/field/observations/{records[1]['id']}/media",
        content=PHOTO,
        headers={"Content-Type": "image/jpeg"},
    )
    assert stored.status_code == 201


def unpack(content: bytes, folder: Path) -> tuple[zipfile.ZipFile, dict[str, Any]]:
    pack = zipfile.ZipFile(io.BytesIO(content))
    pack.extractall(folder)
    return pack, json.loads(pack.read("manifest.json"))


async def test_the_report_and_pack_hold_everything_with_depth_and_field_records(
    settings: Settings, tmp_path: Path
) -> None:
    write_levels(settings, tmp_path)
    async with serve(settings, tmp_path, FakeSpain(whole_body=True)) as client:
        _, body = await analyse(client, point_area())
        analysis = body["job"]["analysis"]
        area_id = analysis["id"]
        first = analysis["candidates"][0]
        await record_field(client, area_id, first["longitude"], first["latitude"])
        pdf = await client.get(f"/api/parcel/{area_id}/report.pdf")
        plain = await client.get(f"/api/parcel/{area_id}/pack.zip")
        with_media = await client.get(f"/api/parcel/{area_id}/pack.zip", params={"media": "true"})
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"] == "application/pdf"
    assert f"subphora-{area_id}.pdf" in pdf.headers["content-disposition"]
    text = pdf_text(pdf.content)
    for heading in SECTIONS:
        assert heading in text
    # Scores with their confidence, called an index; every candidate with its figures.
    assert "Índice 0," in text
    assert "Confianza " in text
    assert "no es una probabilidad" in text
    for candidate in analysis["candidates"]:
        assert f"Candidato {candidate['rank']}" in text
    # Where to look first and why, before the means; each candidate with its zone.
    assert "Empieza por la zona 1" in text
    assert "Su terreno es el que mejor deja pasar el agua: Areniscas" in text
    assert "no está demostrado" in text
    assert "Zona 1 de 2" in text
    assert text.index("Empieza por la zona 1") < text.index("Índice 0,")
    assert "Profundidad del agua: unos" in text
    assert "Coste de perforación: entre" in text
    # Whether the water lasts, with the depth a well needs, how often that held and its basis.
    assert "¿Aguanta la sequía?" in text
    assert re.search(r"con un pozo de más de \d+ m", text)
    assert "Acierta 9 de cada 10 veces" in text
    assert "Es una reserva de años" in text
    assert "No está claro si el nivel lleva años bajando" in text
    assert "lo tuvieron en 2012" in text
    assert "Roca carbonatada (posible karst)" in text
    assert "Organismo competente" in text
    assert "Orientación, no asesoramiento legal" in text
    # Every source with its date and attribution, and its licence from the catalogue.
    for source in analysis["sources"].values():
        assert source["attribution"] in text
    assert re.search(r"Consultado el \d{2}/\d{2}/\d{4}", text)
    assert "Licencia:" in text
    assert "Niveles piezométricos:" in text
    # The field records of the area, not the one made elsewhere.
    assert "Afloramiento de calizas" in text
    assert "2 registros" in text

    assert plain.status_code == with_media.status_code == 200
    assert plain.headers["content-type"] == "application/zip"
    pack, manifest = unpack(plain.content, tmp_path / "plain")
    names = set(pack.namelist())
    assert {
        "report.pdf",
        "layers.gpkg",
        "farm-comparison.tif",
        "potential-index.tif",
        "potential-confidence.tif",
        "depth.tif",
        "candidates.csv",
        "contributions.csv",
        "sources.csv",
        "observations.csv",
        "manifest.json",
        "LEEME.txt",
    } <= names
    assert not any(n.startswith("media/") for n in names)
    assert manifest["crs"] == "EPSG:25830"
    assert manifest["missing"] == ["media_left_out"]
    assert "Fotos y notas de voz: no se han incluido" in pack.read("LEEME.txt").decode()
    gpkg = tmp_path / "plain" / "layers.gpkg"
    layers = {name for name, _ in pyogrio.list_layers(gpkg)}
    assert layers == {"area", "candidates", "observations"}
    for name in layers:
        assert pyogrio.read_info(gpkg, layer=name)["crs"] == "EPSG:25830"
    candidates = pyogrio.read_info(gpkg, layer="candidates")
    assert candidates["features"] == len(analysis["candidates"])
    assert pyogrio.read_info(gpkg, layer="observations")["features"] == 2
    assert pyogrio.read_info(gpkg, layer="area")["geometry_type"] == "Polygon"
    for name in ("potential-index.tif", "potential-confidence.tif", "depth.tif"):
        with rasterio.open(tmp_path / "plain" / name) as cog:
            assert str(cog.crs) == "EPSG:25830"
            assert cog.tags(ns="IMAGE_STRUCTURE")["LAYOUT"] == "COG"
            assert np.isfinite(cog.read(1)).any()
    with rasterio.open(tmp_path / "plain" / "depth.tif") as depth:
        assert depth.descriptions == ("depth_m", "low_m", "high_m")
        x, y = first["local"]["x"], first["local"]["y"]
        value = next(depth.sample([(x, y)]))[0]
    assert value == pytest.approx(first["depth"]["depth_m"], abs=0.01)
    rows = list(csv.DictReader(io.StringIO(pack.read("candidates.csv").decode("utf-8-sig"))))
    assert [int(r["rank"]) for r in rows] == [c["rank"] for c in analysis["candidates"]]
    assert rows[0]["confidence"]
    assert (rows[0]["zone"], rows[0]["zones"], rows[0]["ground"]) == ("1", "2", "Areniscas")
    assert rows[0]["legal_state"] == first["legal"]["state"]

    media_pack, media_manifest = unpack(with_media.content, tmp_path / "media")
    files = [n for n in media_pack.namelist() if n.startswith("media/")]
    assert len(files) == 1
    assert media_pack.read(files[0]) == PHOTO
    assert media_manifest["missing"] == []
    meta, _, _, columns = pyogrio.raw.read(tmp_path / "media" / "layers.gpkg", layer="observations")
    media_files = dict(zip(meta["fields"], columns, strict=True))["media_file"]
    assert files[0] in set(media_files)


async def test_missing_inputs_are_written_as_missing(settings: Settings, tmp_path: Path) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, point_area())
        area_id = body["job"]["id"]
        pdf = await client.get(f"/api/parcel/{area_id}/report.pdf")
        packed = await client.get(f"/api/parcel/{area_id}/pack.zip")
    text = pdf_text(pdf.content)
    # No levels imported: the depth says why, the cost is not estimated, nothing is blank.
    assert "Profundidad del agua: desconocida, no se han importado" in text
    assert "Coste de perforación: sin estimar" in text
    assert "desconocido" in text
    assert "No hay observaciones de campo en esta área" in text
    # The criterion with no input at this scale is listed as missing.
    assert "Profundidad del nivel del agua: aún no hay datos para este mapa" in text
    pack, manifest = unpack(packed.content, tmp_path / "pack")
    assert "depth.tif" not in pack.namelist()
    assert manifest["missing"] == ["depth_not_imported", "no_observations"]
    readme = pack.read("LEEME.txt").decode()
    assert "no se han importado los niveles piezométricos" in readme
    # The empty observations layer is still there, with its CRS.
    gpkg = tmp_path / "pack" / "layers.gpkg"
    info = pyogrio.read_info(gpkg, layer="observations")
    assert info["features"] == 0
    assert info["crs"] == "EPSG:25830"


async def test_a_report_is_refused_until_the_map_is_done(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        unknown = await client.get("/api/parcel/0123456789abcdef/report.pdf")
        pack = await client.get("/api/parcel/0123456789abcdef/pack.zip")
        malformed = await client.get("/api/parcel/not-an-id/report.pdf")
    assert unknown.status_code == pack.status_code == 404
    assert unknown.json()["code"] == pack.json()["code"] == "unknown_job"
    assert malformed.status_code == 422


async def test_a_lost_outline_or_catalogue_is_reported(settings: Settings, tmp_path: Path) -> None:
    broken = settings.model_copy(
        update={
            "report": settings.report.model_copy(update={"catalogue": tmp_path / "missing.json"})
        }
    )
    async with serve(broken, tmp_path) as client:
        _, body = await analyse(client, point_area())
        area_id = body["job"]["id"]
        no_catalogue = await client.get(f"/api/parcel/{area_id}/report.pdf")
        (settings.parcel.jobs.output_path(tmp_path) / "outlines" / f"{area_id}.json").unlink()
        no_outline = await client.get(f"/api/parcel/{area_id}/pack.zip")
    assert no_catalogue.status_code == 500
    assert no_catalogue.json()["code"] == "catalogue_unreadable"
    assert no_outline.status_code == 500
    assert no_outline.json()["code"] == "unreadable"


def test_the_report_loads_nothing_but_embedded_images() -> None:
    for url in ("https://www.ign.es/logo.png", "file:///etc/passwd"):
        with pytest.raises(ValueError, match="disallowed protocol"):
            fetcher().fetch(url)


# The catalogue.


def catalogue() -> Catalogue:
    settings = parcel_settings().report
    return Catalogue.load(settings.catalogue_path(REPO_ROOT), settings.zone("EPSG:25830"))


def test_numbers_and_dates_are_written_the_spanish_way() -> None:
    from datetime import UTC, datetime

    c = catalogue()
    assert c.number(13352) == "13.352"
    assert c.number(1234) == "1234"
    assert c.number(2.5, 2) == "2,50"
    assert c.number(-0.001, 1) == "0,0"
    assert c.quantity(1500, "m") == "1,5 km"
    assert c.quantity(0.456, "index") == "0,46"
    assert c.percent(0.25) == "25\u00a0%"
    # 23:30 UTC is already the next day in Madrid, and not yet in the Canaries.
    late = datetime(2026, 11, 26, 23, 30, tzinfo=UTC)
    assert c.day(late) == "27/11/2026"
    canary = Catalogue({}, parcel_settings().report.zone("EPSG:4083"))
    assert canary.day(late) == "26/11/2026"


def test_a_missing_message_or_parameter_is_an_error() -> None:
    c = catalogue()
    with pytest.raises(CatalogueError, match="no message"):
        c.t("report.nothing")
    with pytest.raises(CatalogueError, match="missing parameter"):
        c.t("report.id")
    assert c.lookup("report.nothing", "fallback") == "fallback"
    with pytest.raises(CatalogueError):
        Catalogue.load(REPO_ROOT / "pyproject.toml", parcel_settings().report.zone("x"))


def test_an_unvalidated_domain_reads_in_spanish_without_the_server_reason() -> None:
    writer = _Writer.__new__(_Writer)
    writer.c = catalogue()
    reason = "No national map holds this domain: run `subphora national build` for it."
    [outside] = writer.validation_text(
        not_validated(NO_BODY, "Outside every groundwater body", reason)
    )
    assert outside.startswith("Fuera de toda masa de agua subterránea: sin validar")
    [body] = writer.validation_text(not_validated("ES040MSBT000030599", "Vegas Bajas", reason))
    assert body.startswith("Vegas Bajas: sin validar")
    assert "national build" not in outside + body


def zones_section(comparison: AreaComparison | None) -> str:
    writer = _Writer.__new__(_Writer)
    writer.c = catalogue()
    writer.analysis = AreaAnalysis.model_construct(comparison=comparison)
    return writer.zones()


def test_the_report_says_plainly_that_no_spot_stands_out_and_what_was_not_tested() -> None:
    assert zones_section(None) == ""
    flat = zones_section(farm(2, ("Margas", "Margas")).answer)
    assert "Aquí ningún sitio destaca sobre otro." in flat
    assert "<table" not in flat
    assert "sondeos eléctricos" in flat
    # By height alone, in one groundwater body: metres of water; in two, a rule of thumb.
    one = zones_section(farm(40, ("MARGAS", "MARGAS")).answer)
    assert "Es la parte más baja" in one
    assert "<td>Margas</td>" in one
    assert "m más honda." in one
    assert "solo orientativa" not in one
    two = zones_section(farm(40, ("Margas", "Margas"), bodies=halves()).answer)
    assert "m más honda." not in two
    assert "solo orientativa" in two
    # Ground the map does not name is said to be left out.
    assert "Sin comparar: 2" in zones_section(farm(40, ("Margas", None)).answer)


def test_the_report_says_what_the_order_of_the_grounds_proved_and_what_not() -> None:
    by_ground = zones_section(farm(2, ("Margas", "Gravas")).answer)
    assert "Su terreno es el que mejor deja pasar el agua: Gravas" in by_ground
    # More water: not proven. Water at all: it was the better ground's.
    assert "no está demostrado: en 329 parejas" in by_ground
    assert "Para encontrar agua sí funciona" in by_ground


def registered_section(found: RegisteredWells | None) -> str:
    writer = _Writer.__new__(_Writer)
    writer.c = catalogue()
    writer.analysis = AreaAnalysis.model_construct(registered_wells=found)
    return writer.registered_wells()


def test_the_report_says_how_deep_the_wells_with_a_right_go_and_what_is_missing() -> None:
    assert registered_section(None) == ""
    source = Provenance(
        service_id="chguadiana-wfs",
        publisher="CHG",
        attribution="CH Guadiana",
        retrieved_at=datetime(2026, 12, 25, tzinfo=UTC),
    )
    well = RegisteredWell(
        longitude=-3.6, latitude=39, distance_m=1200, depth_m=80, volume_m3=12_500
    )
    bare = well.model_copy(update={"distance_m": 1300, "depth_m": None, "volume_m3": None})
    found = RegisteredWells(
        searched_m=3000,
        published=True,
        complete=True,
        count=692,
        depth=DepthAround(wells=20, low_m=50, central_m=78, high_m=101, holds=0.8),
        wells=(well, bare),
        provenance=(source,),
    )
    text = registered_section(found)
    assert "a menos de 3 km: 692" in text
    assert "entre 50 y 101 m; lo normal, 78 m" in text
    assert "8 de cada 10 veces" in text
    assert "12.500 m³" in text
    assert "CH Guadiana. Consultado el 25/12/2026" in text
    assert "no damos una cifra" in registered_section(found.model_copy(update={"depth": None}))
    empty = {"count": 0, "wells": (), "depth": None}
    assert "ninguno a menos de 3 km" in registered_section(found.model_copy(update=empty))
    silent = registered_section(found.model_copy(update=empty | {"complete": False}))
    assert "no ha contestado" in silent
    assert "ninguno a menos" not in silent
    unpublished = registered_section(found.model_copy(update=empty | {"published": False}))
    assert "no hay un registro público" in unpublished


def boreholes_section(found: OldBoreholes | None) -> str:
    writer = _Writer.__new__(_Writer)
    writer.c = catalogue()
    writer.analysis = AreaAnalysis.model_construct(old_boreholes=found)
    return writer.old_boreholes()


def test_the_report_lists_the_old_boreholes_as_facts_and_what_is_missing() -> None:
    assert boreholes_section(None) == ""
    source = Provenance(
        service_id="igme-iryda",
        publisher="IGME",
        attribution="IGME",
        retrieved_at=datetime(2026, 12, 25, tzinfo=UTC),
    )
    tested = OldBorehole(
        id="iryda-1",
        place="LA VEGA",
        distance_m=1200,
        depth_m=60,
        year=1965,
        remark="AGUA <SALADA>",
        test=PumpingTest(flow_l_s=15.5, drawdown_m=4.8, year=1966),
    )
    bare = OldBorehole(
        id="iryda-2", place=None, distance_m=3000, depth_m=90, year=None, remark=None, test=None
    )
    text = boreholes_section(
        OldBoreholes(searched_m=5000, complete=True, provenance=source, boreholes=(tested, bare))
    )
    assert "dio 15,5 litros por segundo y el agua bajó 4,8 m" in text
    assert "AGUA &lt;SALADA&gt;" in text
    assert "Sin prueba de bombeo" in text
    assert "puede ser muy distinto" in text
    assert "puede faltar alguno" not in text
    none = OldBoreholes(searched_m=5000, complete=True, provenance=None, boreholes=())
    assert "No hay ninguno con sitio conocido a menos de 5 km" in boreholes_section(none)
    failed = boreholes_section(none.model_copy(update={"complete": False}))
    assert "No hay ninguno" not in failed
    assert "puede faltar alguno" in failed


def drought_section(outlook: DroughtOutlook) -> str:
    writer = _Writer.__new__(_Writer)
    writer.c = catalogue()
    return writer._drought(outlook)


def test_the_report_says_why_it_cannot_tell_of_a_drought_nor_how_deep_to_drill() -> None:
    for reason in DroughtUnknown:
        text = drought_section(DroughtOutlook(state="unknown", reason=reason))
        assert "No se sabe:" in text
        assert 'data-missing="drought"' in text
    outlook = DroughtOutlook(
        state="estimated",
        drop_m=4,
        drop_low_m=1,
        drop_high_m=13,
        range_holds=0.8,
        yearly_m=2,
        course=LevelCourse.FALLING,
        course_right=0.83,
        from_year=2004,
        piezometers=3,
        nearest_m=2300,
        worst_years=(2012, 2023),
    )
    text = drought_section(outlook)
    assert "No se sabe qué profundidad hace falta" in text
    assert "Probablemente sí" not in text
    assert "El nivel lleva años bajando" in text
    assert "No se sabe si es de la lluvia reciente" in text
    assert "2012, 2023" in text


def recharge_section(recharge: AreaRecharge) -> str:
    writer = _Writer.__new__(_Writer)
    writer.c = catalogue()
    writer.analysis = AreaAnalysis.model_construct(recharge=recharge, area_m2=1_000_000.0)
    return writer.recharge()


def test_the_report_says_how_much_rain_soaks_down_and_that_it_is_no_permit() -> None:
    found = AreaRecharge(
        state="estimated",
        mean_m3=51_234,
        dry_m3=2_890,
        dry_share=0.2,
        good_share=0.3,
        mean_mm=51.2,
        counted_share=1,
        from_year=1994,
        to_year=2024,
        margin={"factor": 2, "holds": 0.59},
        source=recharge_source(load_settings()),
    )
    text = recharge_section(found)
    assert "se filtran unos 51.000 m³" in text
    assert "En año seco, 2900 m³ o menos. Años buenos: unos 3 de cada 10." in text
    assert "entre 26.000 y 100.000 m³" in text
    assert "en 6 de cada 10 sitios" in text
    assert "no un permiso ni una garantía" in text
    assert "uno de cada 5" in text
    assert "de octubre de 1994 a septiembre de 2024, en cuadros de 500 m: 51 litros" in text
    assert "SIMPA" in text
    assert "de la superficie" not in text
    part = found.model_copy(update={"counted_share": 0.42, "dry_m3": 0.0})
    text = recharge_section(part)
    assert "42\u00a0% de la superficie" in text
    assert "En año seco, casi nada." in text
    for reason in RechargeUnknown:
        text = recharge_section(AreaRecharge(state="unknown", reason=reason))
        assert "No se sabe:" in text
        assert 'data-missing="recharge"' in text


def zones_legend(comparison: AreaComparison | None) -> str:
    writer = _Writer.__new__(_Writer)
    writer.c = catalogue()
    writer.analysis = AreaAnalysis.model_construct(comparison=comparison)
    return writer._zone_legend(load_settings().comparison.layer)


def test_the_map_of_zones_explains_each_ground_and_never_promises_more_water() -> None:
    assert zones_legend(None) == ""
    # One ground that rises: its ramp from low to high, no name to tell it from another.
    one = zones_legend(farm(40, ("Margas", "Margas")).answer)
    assert one.count("linear-gradient") == 1
    assert "Más bajo \u2013 37 m más alto" in one
    assert "1.º" not in one
    # Two flat grounds: a colour each, in the order to look at them.
    two = zones_legend(farm(2, ("Margas", "Gravas")).answer)
    assert "linear-gradient" not in two
    assert two.index("1.º Gravas. Llano") < two.index("2.º Margas. Llano")
    assert "Otro color: otro tipo de terreno" in two
    # The caption of the map says what the shade is not.
    assert "ni dice cuánta hay" in catalogue().t("national.unit.zone")


def test_every_message_the_report_names_is_in_the_catalogue() -> None:
    messages = json.loads((REPO_ROOT / "web/src/i18n/es.json").read_text(encoding="utf-8"))
    named: set[str] = set()
    for module in ("document.py", "pack.py"):
        source = (REPO_ROOT / "src/subphora/report" / module).read_text(encoding="utf-8")
        named |= set(re.findall(r"""(?:\.t|lookup)\(\s*["']([a-zA-Z0-9_.-]+)["']""", source))
    built = (
        [f"report.limit.{n}" for n in range(1, 7)]
        + [f"drought.unknown.{reason}" for reason in DroughtUnknown]
        + [f"recharge.unknown.{reason}" for reason in RechargeUnknown]
        + [f"drought.rain.{kind}" for kind in RainMemory]
        + [f"drought.course.{course}" for course in LevelCourse]
        + [f"zones.ground.{state}" for state in GroundState]
        + ["zones.check", "zones.noneCheck", "detailed.candidatesHintZones", "detailed.tieZone"]
        + [f"report.legalShort.{state}" for state in LegalState]
        + [f"report.kind.{kind}" for kind in ObservationKind]
        + [f"pack.missing.{missing}" for missing in Missing]
        + [f"report.dataset.{dataset}" for dataset in DATASETS]
    )
    assert sorted((named | set(built)) - set(messages)) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"layers": ["terrain-slope-missing"]}, "not layers of the detailed map"),
        ({"time_zone": "Europe/Atlantis"}, "is not a time zone"),
        ({"time_zones": {"Canarias": "Atlantic/Canary"}}, "is not an EPSG code"),
        ({"layers": ["potential-index", "potential-index"]}, "listed twice"),
    ],
)
def test_report_settings_refuse(change: dict[str, Any], message: str) -> None:

    raw = load_settings().model_dump(mode="json")
    raw["report"] = {**raw["report"], **change}
    with pytest.raises(ValueError, match=message):
        Settings.model_validate(raw)


# ── A farm of separate parcels ─────────────────────────────────────────────────────────

# Two parcels of about 220 m a side with some 170 m of someone else's land between them.
_WEST_PARCEL = [[-3.7060, 40.4190], [-3.7034, 40.4190], [-3.7034, 40.4210], [-3.7060, 40.4210]]
_EAST_PARCEL = [[-3.7014, 40.4190], [-3.6988, 40.4190], [-3.6988, 40.4210], [-3.7014, 40.4210]]
_IN_WEST, _IN_GAP = (-3.7047, 40.42), (-3.7024, 40.42)


def two_parcels(label: str = "Cortijo de prueba") -> AreaOfInterest:
    rings = [[*ring, ring[0]] for ring in (_WEST_PARCEL, _EAST_PARCEL)]
    square = polygon_area([(p[0], p[1]) for p in rings[0]], 98_000)
    west, south, east, north = -3.7060, 40.4190, -3.6988, 40.4210
    centre = ((west + east) / 2, (south + north) / 2)
    return AreaOfInterest.model_validate(
        {
            **square.model_dump(mode="json"),
            "label": label,
            "geometry": {"type": "MultiPolygon", "coordinates": [[ring] for ring in rings]},
            "bbox": [west, south, east, north],
            "centre": list(centre),
            "centre_local": local(*centre, "EPSG:25830"),
        }
    )


def _note(text: str, lon: float, lat: float, target: dict[str, Any] | None) -> dict[str, Any]:
    note = observations("", lon, lat)[0]
    return {**note, "id": str(uuid.uuid7()), "text": text, "target": target}


async def test_what_was_noted_on_the_land_between_two_parcels_stays_out(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, two_parcels())
        analysis = body["job"]["analysis"]
        area_id = analysis["id"]
        first = analysis["candidates"][0]
        target = {
            "area_id": area_id,
            "rank": 1,
            "longitude": first["longitude"],
            "latitude": first["latitude"],
        }
        # 5 m past the western parcel's edge: a phone's error, still the parcel's.
        edge = (-3.7034 + 5 / 84_800, 40.42)
        notes = [
            _note("Nota dentro", *_IN_WEST, None),
            _note("Nota en el borde", *edge, None),
            _note("Nota del vecino", *_IN_GAP, None),
            _note("Nota guiada", *_IN_GAP, target),
        ]
        sent = await client.post("/api/field/observations", json={"observations": notes})
        assert sent.status_code == 200
        for name, (lon, lat) in (("Pozo propio", _IN_WEST), ("Pozo del vecino", _IN_GAP)):
            own = well(lon=lon, lat=lat, name=name)
            put = await client.put(f"/api/wells/{own.id}", content=own.model_dump_json())
            assert put.status_code == 201
        pdf = await client.get(f"/api/parcel/{area_id}/report.pdf")
        packed = await client.get(f"/api/parcel/{area_id}/pack.zip", params={"wells": "true"})
    text = pdf_text(pdf.content)
    assert "Nota dentro" in text
    assert "Nota en el borde" in text
    assert "Nota guiada" in text
    assert "Nota del vecino" not in text
    assert "Registros cercanos hechos fuera del área y no incluidos: 1." in text
    pack, manifest = unpack(packed.content, tmp_path / "pack")
    assert "records_outside" in manifest["missing"]
    assert "hechas fuera del área" in pack.read("LEEME.txt").decode()
    everything = b"".join(pack.read(name) for name in pack.namelist())
    assert b"Nota del vecino" not in everything
    assert b"Pozo del vecino" not in everything
    assert "Pozo propio" in pack.read("wells.csv").decode("utf-8-sig")
    # One feature per parcel, each with its own area; together, the area's.
    meta, _, _, columns = pyogrio.raw.read(tmp_path / "pack" / "layers.gpkg", layer="area")
    area = dict(zip(meta["fields"], columns, strict=True))
    assert list(area["part"]) == [1, 2]
    assert area["area_m2"][0] == pytest.approx(area["area_m2"][1], rel=0.01)
    # The degrees of the test's square, measured on the ground.
    assert area["area_m2"][0] == pytest.approx(49_000, rel=0.02)
    assert set(area["total_area_m2"]) == {analysis["area_m2"]}


async def test_a_renamed_farm_keeps_its_map_under_the_new_name(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, two_parcels("Nombre viejo"))
        _, again = await analyse(client, two_parcels("Nombre nuevo"))
    old, new = body["job"]["analysis"], again["job"]["analysis"]
    assert new == {**old, "label": "Nombre nuevo"}
    # The name is kept on disk: a restart does not bring the old one back.
    offline = FakeSpain(fail={"mapas.igme.es": 500, "servicios.idee.es": 500})
    async with serve(settings, tmp_path, offline) as client:
        job = (await client.get(f"/api/parcel/{old['id']}")).json()
        _, third = await analyse(client, two_parcels("Tercer nombre"))
    assert job["job"]["analysis"]["label"] == "Nombre nuevo"
    assert third["job"]["analysis"]["label"] == "Tercer nombre"
    assert offline.requests == []


async def test_the_soil_of_two_parcels_is_read_in_one_of_them(
    settings: Settings, tmp_path: Path
) -> None:
    async with serve(settings, tmp_path) as client:
        _, body = await analyse(client, two_parcels())
    soil = body["job"]["analysis"]["soil"]
    on_west = -3.7060 <= soil["longitude"] <= -3.7034
    on_east = -3.7014 <= soil["longitude"] <= -3.6988
    assert on_west or on_east
    assert 40.4190 <= soil["latitude"] <= 40.4210
