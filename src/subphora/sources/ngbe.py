# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Requests and answers of IGN's Nomenclátor (NGBE) INSPIRE WFS (decision 0048,
docs/knowledge/ign-cnig.md).

Observed behaviour (2026-12-08):
- A FES 2.0 filter in the ``FILTER`` parameter: ``PropertyIsLike`` on a name with
  ``matchCase="false"``, combined with ``BBOX`` on ``gn:geometry``. A box in
  ``urn:ogc:def:crs:EPSG::4326`` takes latitude first; with ``srsName=EPSG:4326`` the
  answer's ``gml:pos`` is longitude first.
- The service counts a place once per name its query joins: ``count`` limits rows, not
  places, ``startIndex`` pages by rows and the ``next`` link is missing on pages that are
  not the last. The GeoJSON output repeats a place once per row. So one GML answer per
  box with a row limit far above its places, checked against ``resultType=hits``, whose
  ``numberMatched`` counts places.
"""

import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from subphora.sources.national import Bounds, InputParseError

_GML = "http://www.opengis.net/gml/3.2"
_WFS = "http://www.opengis.net/wfs/2.0"
_GN = "http://inspire.ec.europa.eu/schemas/gn/4.0"
_XLINK = "http://www.w3.org/1999/xlink"
_GMD = "http://www.isotc211.org/2005/gmd"
_FES = "http://www.opengis.net/fes/2.0"
_EXCEPTION_ROOTS = frozenset({"ExceptionReport", "ServiceExceptionReport"})
_LAT_LON = "urn:ogc:def:crs:EPSG::4326"


@dataclass(frozen=True, slots=True)
class NamedPlace:
    """One place as the service answers it: its names, kind and position in degrees."""

    id: str
    names: tuple[str, ...]
    # The source of each name, in the order of ``names``.
    name_sources: tuple[str, ...]
    # The Spanish kind (localType, "Hidrónimo puntual") and the INSPIRE type code.
    local_type: str
    inspire_type: str
    longitude: float
    latitude: float
    # The date its record began (beginLifespanVersion), as ISO text; None when not given.
    recorded: str | None


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def name_filter(
    name_path: str,
    geometry_path: str,
    namespaces: Mapping[str, str],
    words: Sequence[str],
    bounds: Bounds,
) -> str:
    """A FES 2.0 filter: a name holding any of ``words`` (case ignored), inside ``bounds``
    (west, south, east, north in degrees)."""
    west, south, east, north = bounds
    declared = " ".join(f'xmlns:{p}="{_escape(uri)}"' for p, uri in sorted(namespaces.items()))
    likes = "".join(
        '<fes:PropertyIsLike wildCard="*" singleChar="." escapeChar="!" matchCase="false">'
        f"<fes:ValueReference>{_escape(name_path)}</fes:ValueReference>"
        f"<fes:Literal>*{_escape(word)}*</fes:Literal></fes:PropertyIsLike>"
        for word in words
    )
    any_word = likes if len(words) == 1 else f"<fes:Or>{likes}</fes:Or>"
    box = (
        f"<fes:BBOX><fes:ValueReference>{_escape(geometry_path)}</fes:ValueReference>"
        f'<gml:Envelope xmlns:gml="{_GML}" srsName="{_LAT_LON}">'
        f"<gml:lowerCorner>{south:.6f} {west:.6f}</gml:lowerCorner>"
        f"<gml:upperCorner>{north:.6f} {east:.6f}</gml:upperCorner>"
        "</gml:Envelope></fes:BBOX>"
    )
    return (
        f'<fes:Filter xmlns:fes="{_FES}" {declared}><fes:And>{box}{any_word}</fes:And></fes:Filter>'
    )


def place_params(type_name: str, filter_xml: str, *, hits: bool, max_rows: int) -> dict[str, str]:
    """GetFeature in GML 3.2, longitude first; ``hits`` asks only for the count."""
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": type_name,
        "srsName": "EPSG:4326",
        "FILTER": filter_xml,
    }
    if hits:
        params["resultType"] = "hits"
    else:
        params["count"] = str(max_rows)
    return params


def _root(content: bytes) -> ET.Element:
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        raise InputParseError(f"not XML: {exc}") from exc
    local = root.tag.rsplit("}", 1)[-1]
    if local in _EXCEPTION_ROOTS:
        message = " ".join(" ".join(root.itertext()).split())
        raise InputParseError(f"the service refused: {message[:200]}", transient=True)
    if root.tag != f"{{{_WFS}}}FeatureCollection":
        raise InputParseError(f"expected a wfs:FeatureCollection, got {local}")
    return root


def parse_hits(content: bytes) -> int:
    """The number of places a ``resultType=hits`` answer reports."""
    matched = _root(content).get("numberMatched")
    if matched is None or not matched.isdigit():
        raise InputParseError("a hits answer without numberMatched")
    return int(matched)


def _text(element: ET.Element | None) -> str:
    return "" if element is None or element.text is None else element.text.strip()


def _place(element: ET.Element) -> NamedPlace:
    place_id = element.get(f"{{{_GML}}}id")
    position = _text(element.find(f"{{{_GN}}}geometry/{{{_GML}}}Point/{{{_GML}}}pos")).split()
    if not place_id or len(position) != 2:
        raise InputParseError("a place without an id or a point")
    try:
        longitude, latitude = float(position[0]), float(position[1])
    except ValueError:
        raise InputParseError(f"{place_id}: a position that is not two numbers") from None
    names: list[str] = []
    sources: list[str] = []
    for name in element.iter(f"{{{_GN}}}GeographicalName"):
        text = _text(name.find(f"{{{_GN}}}spelling/{{{_GN}}}SpellingOfName/{{{_GN}}}text"))
        if text:
            names.append(text)
            sources.append(_text(name.find(f"{{{_GN}}}sourceOfName")))
    kind = element.find(f"{{{_GN}}}type")
    href = "" if kind is None else kind.get(f"{{{_XLINK}}}href", "")
    began = _text(element.find(f"{{{_GN}}}beginLifespanVersion"))
    return NamedPlace(
        id=place_id,
        names=tuple(names),
        name_sources=tuple(sources),
        local_type=_text(element.find(f"{{{_GN}}}localType/{{{_GMD}}}LocalisedCharacterString")),
        inspire_type=href.rstrip("/").rsplit("/", 1)[-1],
        longitude=longitude,
        latitude=latitude,
        recorded=began or None,
    )


def parse_places(content: bytes) -> list[NamedPlace]:
    """Every place of a GML answer, each once (the service may repeat one)."""
    root = _root(content)
    seen: dict[str, NamedPlace] = {}
    for element in root.iter(f"{{{_GN}}}NamedPlace"):
        place = _place(element)
        seen.setdefault(place.id, place)
    return list(seen.values())


__all__ = ["NamedPlace", "name_filter", "parse_hits", "parse_places", "place_params"]
