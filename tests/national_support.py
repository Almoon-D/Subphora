# Copyright (c) 2026 Almoon-D. All rights reserved.
"""A synthetic Spain for the national build: every nationwide service behind one
httpx.MockTransport, answering any window with made-up but well-formed data.

- IGN MDT WCS: a GeoTIFF of the requested window at the coverage's cell (25 m or 5 m), a
  valley running north-south whose floor falls to the south.
- SoilGrids WCS: 25 % clay everywhere; on its own grid (``X``/``Y`` subsets), a loam at
  every depth (``SOIL``, the 5 % and 95 % quantiles at 0.6 and 1.4 times the median),
  with no soil mapped west of ``_NO_SOIL_X`` (a town).
- JRC Global Surface Water (``read_band``): water seen 60 % of the time within 50 m of the
  valley floor, never elsewhere.
- IGME permeability: one polygon over the whole window, class ALTA, in two pages.
- IGME water points: two springs and a surface stream at the window's centre, none with a
  recorded yield; with ``wells``, also a productive borehole every ``wells`` metres along
  the valley floor and a borehole without a recorded yield beside each.
- MITECO groundwater bodies: one body over the window's west half (all of it with
  ``whole_body``), status Malo.
- IGN administrative units: a small square around a point in Madrid.
- IGME MAGNA faults: a fault running north-south through the window's centre and a
  contact (not a fault) running east-west.
- IGME MAGNA structural measurements: a bedding dip of 20° toward the east at the box's
  centre and a cleavage (not bedding) beside it; none at all when ``bedding`` is false.
- IGME MAGNA lithology: limestone west of 500 m before the box's centre, marl from there
  to the centre (where the fault runs) and sandstone east of it; none when ``lithology``
  is false.
- The borehole of the water points (300 m east of the centre) went 120 m deep; IGME's log
  service says it crossed gravel and sand to 40 m, clay to 90 m and limestone, or holds no
  log (``logs`` false).
- With ``iryda``, two boreholes of the land-reform institute east of the centre (400 m, whose
  sheet is the fixture ``iryda/sheet_1202.html``; 2,500 m, a sheet with neither layers nor
  tests), one too shallow to use and one outside the box asked; without it,
  none.
- With ``registers``, the basin authorities' registers have eight wells in force east of the
  box's centre, every 100 m, 40 to 90 m deep and two of unknown depth, one of them twice;
  and records that do not count: a refused one, one of river water, one far outside the
  box. Without it, none.
- Earth Search: one Sentinel-2 scene of tile MGRS-30TVK per summer searched, 5 % cloud.
  Its bands (``read_band``, in place of GDAL's range reader) cover the region in EPSG:25830:
  NDVI 0.5 within ``green_m`` of the valley floor (0.2 elsewhere), clear sky everywhere.
- SIGPAC vector tiles: 404 at every zoom (no enclosure, so nothing irrigated).
"""

import io
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import httpx
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin

from subphora.config import Settings
from subphora.sources import CatalogueClient
from subphora.sources.sentinel import Band, BandRead
from tests.support import fast_settings

type Handler = Callable[[httpx.Request], httpx.Response]

IRYDA_SHEET = Path(__file__).parent / "fixtures" / "iryda" / "sheet_1202.html"
# A real tile of the IGN's base map near Daimiel, answered for every tile asked.
BASE_TILE = Path(__file__).parent / "fixtures" / "sources" / "ign_mapabase_15_16054_12510.pbf"
# The valley floor of the synthetic terrain: a north-south line at this easting.
_VALLEY_CRS = "EPSG:25830"
_VALLEY_X = 440_000.0
# SoilGrids' grid (Interrupted Goode Homolosine) and the synthetic soil's medians, in its
# integers: clay, sand and silt in g/kg, carbon in dg/kg, density in cg/cm³, stones in ‰.
IGH = "+proj=igh +lon_0=0 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"
SOIL = {"clay": 200, "sand": 400, "silt": 400, "soc": 150, "bdod": 140, "cfvo": 100}
_QUANTILE_FACTOR = {"Q0.05": 0.6, "Q0.5": 1.0, "Q0.95": 1.4}
# West of this easting of SoilGrids' grid no soil is mapped (0 in every coverage).
_NO_SOIL_X = -1.0e9
# A small area in Madrid (degrees), the boundary of the synthetic province.
MADRID = (-3.71, 40.41, -3.69, 40.43)
# Places of the synthetic Nomenclátor answered wherever a box holds them (public places, the
# names made up): a well 300 m from the Daimiel point of the browser tests; a spring 300 m
# from the Madrid point of the detailed-map tests, with a town and a farm beside it whose
# names do not count.
_NAMED_PLACES = [
    ("4", "Pozo de la Noria", "Hidrónimo puntual", "hydrography", -3.608, 39.069),
    ("5", "Fuente del Berro", "Hidrónimo puntual", "hydrography", -3.6965, 40.4205),
    ("6", "Fuente Vaqueros", "Núcleos de población", "populatedPlace", -3.6955, 40.4205),
    ("7", "Cortijo Pozoblanco", "Edificación", "building", -3.6945, 40.4205),
]
_NUMBER = r"(-?\d+(?:\.\d+)?)"


def terrain_elevation(xs: Any, ys: Any) -> Any:
    """The synthetic terrain (EPSG:25830): a valley at ``_VALLEY_X`` falling to the south."""
    return 600 + np.abs(xs - _VALLEY_X) * 0.05 + (ys - 4_470_000) * 0.01


def small_settings() -> Settings:
    """The real configuration with no waiting, a 1 km buffer and tiles up to zoom 9."""
    settings = fast_settings()
    national = settings.national.model_copy(
        update={
            "buffer_m": 1000.0,
            "tiles": settings.national.tiles.model_copy(update={"max_zoom": 9}),
        }
    )
    return settings.model_copy(update={"national": national})


def geotiff(
    bounds: tuple[float, float, float, float],
    crs: str,
    cell: float,
    fill: Callable[[np.ndarray, np.ndarray], np.ndarray],
    dtype: str,
) -> bytes:
    west, south, east, north = bounds
    width = max(1, round((east - west) / cell))
    height = max(1, round((north - south) / cell))
    columns, rows = np.meshgrid(np.arange(width), np.arange(height))
    xs = west + (columns + 0.5) * cell
    ys = north - (rows + 0.5) * cell
    data = fill(xs, ys).astype(dtype)
    buffer = io.BytesIO()
    with rasterio.open(
        buffer,
        "w",
        driver="GTiff",
        width=width,
        height=height,
        count=1,
        dtype=dtype,
        crs=crs,
        transform=from_origin(west, north, cell, cell),
    ) as dataset:
        dataset.write(data, 1)
    return buffer.getvalue()


def _subsets(request: httpx.Request, first: str, second: str) -> tuple[float, ...]:
    values = parse_qs(request.url.query.decode(), keep_blank_values=True)
    subsets = values.get("subset", []) + values.get("SUBSET", [])
    found: dict[str, tuple[float, float]] = {}
    for subset in subsets:
        match = re.match(rf"(\w+)\({_NUMBER},{_NUMBER}\)", subset)
        if match:
            found[match.group(1)] = (float(match.group(2)), float(match.group(3)))
    return (found[first][0], found[second][0], found[first][1], found[second][1])


def _box(request: httpx.Request, name: str) -> tuple[float, float, float, float]:
    raw = request.url.params[name].split(",")
    west, south, east, north = (float(v) for v in raw[:4])
    return (west, south, east, north)


def _feature(geometry: dict[str, Any], **properties: Any) -> dict[str, Any]:
    return {"type": "Feature", "geometry": geometry, "properties": properties}


def _square(west: float, south: float, east: float, north: float) -> dict[str, Any]:
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return {"type": "Polygon", "coordinates": [ring]}


_GML_PLACE = """<wfs:member><gn:NamedPlace gml:id="ES.IGN.NGBE.{id}">
<gn:beginLifespanVersion>2023-07-13T00:00:00</gn:beginLifespanVersion>
<gn:geometry><gml:Point srsName="EPSG:4326"><gml:pos>{lon:.6f} {lat:.6f}</gml:pos></gml:Point>
</gn:geometry>
<gn:localType><gmd:LocalisedCharacterString locale="es-ES">{kind}</gmd:LocalisedCharacterString>
</gn:localType>
<gn:name><gn:GeographicalName><gn:sourceOfName>MITMA.IGN.BTN25</gn:sourceOfName>
<gn:spelling><gn:SpellingOfName><gn:text>{name}</gn:text></gn:SpellingOfName></gn:spelling>
</gn:GeographicalName></gn:name>
<gn:type xlink:href="https://inspire.ec.europa.eu/codelist/NamedPlaceTypeValue/{type}"/>
</gn:NamedPlace></wfs:member>"""


def named_places_gml(
    places: list[tuple[str, str, str, str, float, float]], request: httpx.Request
) -> bytes:
    """The NGBE WFS's answer: a hits count, or the places in GML 3.2."""
    hits = request.url.params.get("resultType") == "hits"
    members = (
        ""
        if hits
        else "".join(
            _GML_PLACE.format(id=i, name=n, kind=k, type=t, lon=x, lat=y)
            for i, n, k, t, x, y in places
        )
    )
    returned = 0 if hits else len(places)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" '
        'xmlns:gml="http://www.opengis.net/gml/3.2" '
        'xmlns:gn="http://inspire.ec.europa.eu/schemas/gn/4.0" '
        'xmlns:gmd="http://www.isotc211.org/2005/gmd" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'numberMatched="{len(places)}" numberReturned="{returned}">{members}'
        "</wfs:FeatureCollection>"
    ).encode()


def _collection(features: list[dict[str, Any]], **extra: Any) -> httpx.Response:
    return httpx.Response(200, json={"type": "FeatureCollection", "features": features, **extra})


class FakeSpain:
    """Answers every nationwide service; ``fail`` maps a host to a status to answer."""

    def __init__(
        self,
        fail: dict[str, int] | None = None,
        *,
        bedding: bool = True,
        lithology: bool = True,
        timeout: frozenset[str] = frozenset(),
        wells: float | None = None,
        whole_body: bool = False,
        green_m: float = 600.0,
        no_soil_x: float = _NO_SOIL_X,
        past_water: frozenset[str] | None = None,
        logs: bool = True,
        old_levels: bool = False,
        iryda: bool = False,
        registers: bool = False,
    ) -> None:
        self.fail = fail or {}
        self.bedding = bedding
        self.lithology = lithology
        self.wells = wells
        # Whether IGME holds the borehole's log.
        self.logs = logs
        # Whether three old wells of the inventory near the area have dated levels.
        self.old_levels = old_levels
        self.iryda = iryda
        self.registers = registers
        self.whole_body = whole_body
        self.green_m = green_m
        self.no_soil_x = no_soil_x
        # The Nomenclátor's places answered, by id (None: all of them).
        self.past_water = past_water
        # The band files the build asked GDAL to read.
        self.bands_read: list[str] = []
        self.boxes_read: list[tuple[float, float, float, float] | None] = []
        # Hosts whose every request times out.
        self.timeout = timeout
        self.requests: list[httpx.Request] = []

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host = request.url.host
        if host in self.timeout:
            raise httpx.ReadTimeout("synthetic timeout", request=request)
        if host in self.fail:
            return httpx.Response(self.fail[host], content=b"<error/>")
        path = request.url.path
        if host == "servicios.idee.es":
            return self._terrain(request)
        subsets = request.url.params.get_list("SUBSET")
        if host == "maps.isric.org" and any(v.startswith("X(") for v in subsets):
            return self._soil(request)
        if host == "maps.isric.org":
            box = _subsets(request, "long", "lat")
            content = geotiff(box, "EPSG:4326", 0.002, lambda x, _y: np.full(x.shape, 250), "int16")
            return httpx.Response(200, content=content, headers={"content-type": "image/tiff"})
        if host == "mapas.igme.es" and "Permeabilidad" in path:
            return self._permeability(request)
        if host == "mapas.igme.es" and "SondeosIRYDA" in path:
            return self._iryda_index(request)
        if host == "info.igme.es" and path.startswith("/sondeosIryda/"):
            return self._iryda_sheet(request)
        if host == "mapas.igme.es" and "PuntosAgua" in path:
            return self._water_points(request)
        if host == "mapas.igme.es" and path.endswith("IGME_MAGNA_50/MapServer/9/query"):
            return self._faults(request)
        if host == "mapas.igme.es" and path.endswith("IGME_MAGNA_50/MapServer/5/query"):
            return self._bedding(request)
        if host == "mapas.igme.es" and path.endswith("IGME_MAGNA_50/MapServer/11/query"):
            return self._lithology(request)
        if host == "info.igme.es" and "/groundwaterlevel/" in path:
            return self._old_levels(request)
        if host == "info.igme.es":
            return self._borehole_log(request)
        if host == "gis.miteco.gob.es" and request.url.params.get("REQUEST") == "GetFeatureInfo":
            return self._feature_info(request)
        if host == "gis.miteco.gob.es":
            return self._bodies(request)
        if host in ("geoguadiana.chguadiana.es", "mirame.chduero.es"):
            return self._registers(request)
        if host == "earth-search.aws.element84.com":
            return self._scenes(request)
        if host == "sigpac-hubcloud.es" and path.startswith("/mvt/"):
            return httpx.Response(404, content=b"<html>404 - File or directory not found.</html>")
        if host == "vt-mapabase.idee.es":
            return httpx.Response(200, content=BASE_TILE.read_bytes())
        if host == "www.ign.es" and path == "/wfs-inspire/ngbe":
            return self._named_places(request)
        if host == "www.ign.es":
            return _collection([_feature(_square(*MADRID), nationalCode="34132800000")])
        return httpx.Response(404)

    def _named_places(self, request: httpx.Request) -> httpx.Response:
        """The Nomenclátor: a spring at the box's centre, a town and a farm whose names
        hold the words only in part or name a town; answered in GML, as the WFS does."""
        corners = re.findall(rf"Corner>{_NUMBER} {_NUMBER}<", request.url.params["FILTER"])
        (south, west), (north, east) = ((float(a), float(b)) for a, b in corners)
        lon, lat = (west + east) / 2, (south + north) / 2
        places = [
            ("1", "Fuente de la Zarza", "Hidrónimo puntual", "hydrography", lon, lat),
            ("2", "Fuente Vaqueros", "Núcleos de población", "populatedPlace", lon + 0.01, lat),
            ("3", "Cortijo Pozoblanco", "Edificación", "building", lon, lat + 0.01),
        ]
        places += [p for p in _NAMED_PLACES if west <= p[4] <= east and south <= p[5] <= north]
        if self.past_water is not None:
            places = [p for p in places if p[0] in self.past_water]
        return httpx.Response(200, content=named_places_gml(places, request))

    def _soil(self, request: httpx.Request) -> httpx.Response:
        box = _subsets(request, "X", "Y")
        prop, _depth, quantile = request.url.params["COVERAGEID"].split("_")
        value = round(SOIL[prop] * _QUANTILE_FACTOR[quantile])
        no_soil_x = self.no_soil_x

        def fill(xs: np.ndarray, _ys: np.ndarray) -> np.ndarray:
            return np.where(xs < no_soil_x, 0, value)

        content = geotiff(box, IGH, 250.0, fill, "int16")
        return httpx.Response(200, content=content, headers={"content-type": "image/tiff"})

    @staticmethod
    def _terrain(request: httpx.Request) -> httpx.Response:
        box = _subsets(request, "x", "y")
        coverage = request.url.params["CoverageId"]
        crs = f"EPSG:{coverage.removeprefix('Elevacion').split('_')[0]}"
        cell = float(coverage.split("_")[1])
        content = geotiff(box, crs, cell, terrain_elevation, "int16")
        return httpx.Response(200, content=content, headers={"content-type": "image/tiff"})

    @staticmethod
    def _permeability(request: httpx.Request) -> httpx.Response:
        west, south, east, north = _box(request, "geometry")
        offset = int(request.url.params["resultOffset"])
        if offset == 0:
            feature = _feature(
                _square(west, south, east, north), PERME="ALTA", DCO="CARBONATADAS-ALTA"
            )
            return _collection([feature], exceededTransferLimit=True)
        blank = _feature(
            _square(west, south, west + 100, south + 100), PERME=" ", DCO="Masa de agua superficial"
        )
        return _collection([blank])

    def _water_points(self, request: httpx.Request) -> httpx.Response:
        west, south, east, north = _box(request, "geometry")
        x, y = (west + east) / 2, (south + north) / 2

        def point(px: float, py: float, kind: str, **extra: Any) -> dict[str, Any]:
            return _feature({"type": "Point", "coordinates": [px, py]}, Naturaleza=kind, **extra)

        points = [
            point(x, y, "Manantial"),
            point(
                x + 300,
                y,
                "Sondeo",
                PROF_m=120.0,
                COTA_msnm=0.0,
                HOJA="2021",
                Octante="7",
                PUNTO="0053",
            ),
            point(x - 3000, y, "Cauce superficial"),
        ]
        if self.wells:
            crs = f"EPSG:{request.url.params['outSR']}"
            to_grid = Transformer.from_crs(_VALLEY_CRS, crs, always_xy=True)
            to_valley = Transformer.from_crs(crs, _VALLEY_CRS, always_xy=True)
            _, low = to_valley.transform(x, south)
            _, high = to_valley.transform(x, north)
            for northing in np.arange(low, high, self.wells):
                px, py = to_grid.transform(_VALLEY_X, float(northing))
                points.append(point(px, py, "Sondeo", Caudal_Referencia_L_s=2.5))
                qx, qy = to_grid.transform(_VALLEY_X + 2500, float(northing))
                points.append(point(qx, qy, "Pozo", Caudal_Referencia_L_s=0.0))
        if self.old_levels:
            for i, (dx, ground) in enumerate(((-400, 660), (500, 640), (900, 650))):
                ids = {"HOJA": "2021", "Octante": "7", "PUNTO": f"010{i}"}
                points.append(point(x + dx, y + 200, "Pozo", COTA_msnm=ground, **ids))
        return _collection(points, exceededTransferLimit=False)

    def _iryda_index(self, request: httpx.Request) -> httpx.Response:
        if "resultOffset" in request.url.params or "orderByFields" in request.url.params:
            error = {"code": 400, "message": "Pagination is not supported."}
            return httpx.Response(200, json={"error": error})
        if not self.iryda:
            return _collection([])
        west, south, east, north = _box(request, "geometry")
        x, y = (west + east) / 2, (south + north) / 2
        listed = [
            _feature(
                {"type": "Point", "coordinates": [x + dx, y]},
                url_inform=f"http://info.igme.es/sondeosIryda/Consulta/Sondeo/{number}",
                TOPONIMIA=place,
                NATUR_SOND="Sondeo de extracción de agua",
                PROFUNDIDA=depth,
                Z=0,
                FE_FIN_TR=finished,
                FE_INI_TR=None,
            )
            for number, dx, place, depth, finished in (
                (1202, 400, "LA VEGA", 25, -124156800000),
                (7, 2500, " ", 60.5, None),
                (8, 100, "SOMERO", 4, None),
                # Outside the box, as the real service answers in another CRS than its own.
                (9, 1e6, "LEJOS", 90, None),
                # A stand-in for lost positions: five at one point.
                *((n, 50, f"POZO {n}", 90, None) for n in range(21, 26)),
            )
        ]
        return _collection(listed)

    @staticmethod
    def _iryda_sheet(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/1202"):
            return httpx.Response(200, content=IRYDA_SHEET.read_bytes())
        return httpx.Response(200, content="<h4>Datos técnicos del sondeo</h4>".encode())

    def _registers(self, request: httpx.Request) -> httpx.Response:
        if not self.registers:
            return _collection([], numberMatched=0)
        west, south, east, north = _box(request, "bbox")
        x, y = (west + east) / 2, (south + north) / 2
        guadiana = request.url.host == "geoguadiana.chguadiana.es"

        def record(
            dx: float, depth: float | None, *, river: bool = False, refused: bool = False
        ) -> dict[str, Any]:
            point = {"type": "Point", "coordinates": [x + dx, y]}
            if guadiana:
                fields = {
                    "situacion": "Resuelto",
                    "origen agua": "Sup." if river else "Sub.",
                    "estado": "Con Resolución denegatoria de Explotación" if refused else "",
                    "profundidad_m": depth,
                    "volumen_uso-captacion_m3": 9000,
                }
            else:
                fields = {
                    "situacion": "Sin derecho" if refused else "Con concesión/con derecho",
                    "subtipo": "Río" if river else "Pozo",
                    "profundidad": depth,
                    "vol_anual": 9000,
                }
            return _feature(point, **fields)

        records = [
            *(record(100 * i, 30 + 10 * i) for i in range(1, 7)),
            record(700, 0),
            # The well at 300 m, once more for another use.
            record(300, None),
            record(150, 5000),
            record(250, 20, river=True),
            record(350, 20, refused=True),
            record(1e5, 20),
        ]
        return _collection(records, numberMatched=len(records))

    def _old_levels(self, request: httpx.Request) -> httpx.Response:
        """Three old wells with the water 20, 22 and 24 m deep, each with an older reading
        and one taken after pumping; every other well has none."""
        name = request.url.path.rsplit("/", 1)[-1]
        if not self.old_levels or not name.startswith("2021-7-010"):
            return httpx.Response(200, json={"result": []})
        depth = 20 + 2 * int(name[-1])
        readings = [
            {"fechaPz": "1960-05-01T00:00:00", "nivelpzM": 3, "durbombeo": None},
            {"fechaPz": f"197{name[-1]}-05-01T00:00:00", "nivelpzM": depth, "durbombeo": None},
            {"fechaPz": "1980-05-01T00:00:00", "nivelpzM": 90, "durbombeo": 24},
        ]
        return httpx.Response(200, json={"result": readings})

    def _borehole_log(self, request: httpx.Request) -> httpx.Response:
        if not self.logs or not request.url.path.endswith("/2021-7-0053"):
            return httpx.Response(400, content=b"")
        layers = [
            {"top": None, "bottom": 40, "lithology": "Gravas y arenas", "age": "CUATERNARIO"},
            {"top": 40, "bottom": 90, "lithology": "Arcillas", "age": "MIOCENO"},
            {"top": 90, "bottom": 120, "lithology": "Calizas", "age": "MIOCENO"},
        ]
        return httpx.Response(200, json={"result": layers})

    @staticmethod
    def _faults(request: httpx.Request) -> httpx.Response:
        west, south, east, north = _box(request, "geometry")
        x, y = (west + east) / 2, (south + north) / 2
        fault = _feature(
            {"type": "LineString", "coordinates": [[x, south], [x, north]]}, TIPO="Falla conocida"
        )
        contact = _feature(
            {"type": "MultiLineString", "coordinates": [[[west, y], [east, y]]]},
            TIPO="Contacto concordante",
        )
        return _collection([fault, contact])

    def _bedding(self, request: httpx.Request) -> httpx.Response:
        if not self.bedding:
            return _collection([])
        west, south, east, north = _box(request, "geometry")
        x, y = (west + east) / 2, (south + north) / 2

        def measurement(dx: float, kind: str, dip: int) -> dict[str, Any]:
            line = {"type": "LineString", "coordinates": [[x + dx - 10, y], [x + dx + 10, y]]}
            return _feature(line, NOMBRE=kind, DIRECCION=90, BUZAMIENTO=dip)

        return _collection(
            [measurement(0, "Estratificación", 20), measurement(30, "Primera esquistosidad", 80)]
        )

    def _lithology(self, request: httpx.Request) -> httpx.Response:
        if not self.lithology:
            return _collection([])
        west, south, east, north = _box(request, "geometry")
        x = (west + east) / 2
        return _collection(
            [
                _feature(_square(west, south, x - 500, north), DLO="Calizas"),
                _feature(_square(x - 500, south, x, north), DLO="Margas"),
                _feature(_square(x, south, east, north), DLO="Areniscas"),
            ]
        )

    @staticmethod
    def _feature_info(request: httpx.Request) -> httpx.Response:
        """A tap on MITECO's layers: the synthetic body, in poor quantitative status and
        not declared at risk, everywhere; no public water domain."""
        layer = request.url.params["LAYERS"]
        features = []
        if layer == "estado_masas_aguasub_2027":
            features.append(
                {
                    "type": "Feature",
                    "geometry": None,
                    "properties": {
                        "Cód. Masa de agua": "ES030MSBT000",
                        "Nombre masa de agua": "Synthetic body",
                        "Estado cuantitativo": "Malo",
                    },
                }
            )
        return httpx.Response(200, json={"type": "FeatureCollection", "features": features})

    def _bodies(self, request: httpx.Request) -> httpx.Response:
        raw = request.url.params["bbox"].split(",")
        west, south, east, north = (float(v) for v in raw[:4])
        body = _feature(
            _square(west, south, east if self.whole_body else (west + east) / 2, north),
            cod_masa="ES030MSBT000",
            nom_masa="Synthetic body",
            est_cu_desc="Malo",
        )
        return httpx.Response(
            200,
            content=json.dumps(
                {"type": "FeatureCollection", "features": [body], "numberMatched": 1}
            ).encode(),
        )

    @staticmethod
    def _scenes(request: httpx.Request) -> httpx.Response:
        """One clear scene of one tile in the searched summer."""
        year = request.url.params["datetime"][:4]
        base = f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/fake/{year}"
        scale = [{"nodata": 0, "scale": 0.0001, "offset": -0.1}]
        item = {
            "type": "Feature",
            "id": f"S2A_30TVK_{year}0820_0_L2A",
            "properties": {
                "grid:code": "MGRS-30TVK",
                "eo:cloud_cover": 5.0,
                "datetime": f"{year}-08-20T11:00:00Z",
            },
            "assets": {
                "red": {"href": f"{base}/B04.tif", "raster:bands": scale},
                "nir": {"href": f"{base}/B08.tif", "raster:bands": scale},
                "scl": {"href": f"{base}/SCL.tif", "raster:bands": [{"nodata": 0}]},
            },
        }
        return _collection([item], links=[])

    def read_band(
        self,
        client: CatalogueClient,
        band: Band,
        cell_m: float,
        _resampling: object,
        box: tuple[float, float, float, float] | None = None,
    ) -> BandRead:
        """The synthetic scene's band over the region at ``cell_m``, or only under ``box``
        (degrees), after the same host check the real reader makes."""
        client.ensure_allowed(httpx.URL(band.href))
        self.bands_read.append(band.href)
        self.boxes_read.append(box)
        if "GSWE" in band.href:
            return _occurrence(box, cell_m)
        west, north = 400_000.0, 4_520_000.0
        width, height = round(80_000 / cell_m), round(90_000 / cell_m)
        if box is not None:
            to_utm = Transformer.from_crs("EPSG:4326", _VALLEY_CRS, always_xy=True)
            xs_box, ys_box = to_utm.transform([box[0], box[2]], [box[3], box[1]])
            left = max(0, int((min(xs_box) - west) // cell_m))
            top = max(0, int((north - max(ys_box)) // cell_m))
            right = min(width, int((max(xs_box) - west) // cell_m) + 1)
            bottom = min(height, int((north - min(ys_box)) // cell_m) + 1)
            west, north = west + left * cell_m, north - top * cell_m
            width, height = max(1, right - left), max(1, bottom - top)
        xs = west + (np.arange(width) + 0.5) * cell_m
        green = np.broadcast_to(np.abs(xs - _VALLEY_X) <= self.green_m, (height, width))
        name = band.href.rsplit("/", 1)[-1]
        if name == "SCL.tif":
            data = np.full((height, width), 4, dtype=np.uint8)
        elif name == "B04.tif":
            data = np.full((height, width), 2000, dtype=np.uint16)
        else:
            # Reflectance 0.15 (NDVI 0.2) or 0.3 (NDVI 0.5) over red at 0.1.
            data = np.where(green, 4000, 2500).astype(np.uint16)
        return BandRead(
            data=data, transform=from_origin(west, north, cell_m, cell_m), crs=_VALLEY_CRS
        )


def _occurrence(box: tuple[float, float, float, float] | None, pixel: float) -> BandRead:
    """The JRC occurrence under ``box``: 60 % within 50 m of the valley floor, else 0."""
    assert box is not None, "the occurrence is read under the window only"
    west, south, east, north = box
    width = max(1, round((east - west) / pixel))
    height = max(1, round((north - south) / pixel))
    lons = west + (np.arange(width) + 0.5) * pixel
    lats = north - (np.arange(height) + 0.5) * pixel
    to_utm = Transformer.from_crs("EPSG:4326", _VALLEY_CRS, always_xy=True)
    xs, _ = to_utm.transform(*np.meshgrid(lons, lats))
    data = np.where(np.abs(np.asarray(xs) - _VALLEY_X) <= 50, 60, 0).astype(np.uint8)
    return BandRead(data=data, transform=from_origin(west, north, pixel, pixel), crs="EPSG:4326")
