# Copyright (c) 2026 Almoon-D. All rights reserved.
"""AEMET OpenData's answers (docs/knowledge/aemet.md).

- Every call answers in two steps: a JSON with ``estado`` and, when it is 200, a ``datos``
  URL on the same host, fetched next for the data itself. "No data" is ``estado`` 404 in
  an HTTP 200; a refused key is HTTP 401; the per-minute limit is HTTP 429. A ``datos``
  URL expires: fetched late, it answers a JSON object (``estado`` 404, "datos expirados")
  instead of the data.
- Answers are ISO-8859-15 text.
- The inventory gives each station's position in degrees, minutes and seconds with a
  hemisphere letter (``402441N``, ``034040W``).
- Monthly values: one row per month, ``fecha`` ``YYYY-M`` (month 13 is the year), the
  total precipitation ``p_mes`` in mm as text; a month without a row or without
  ``p_mes`` is missing. "Ip" (inappreciable, under 0.1 mm) reads as 0.
- Normals: one row per month, ``mes`` ``01`` to ``13``; on row 13 ``p_mes_md`` is the mean
  annual total and ``p_mes_n`` the years behind it.
"""

import json
import re
from dataclasses import dataclass
from typing import Any

_CHARSET = "iso-8859-15"
_OK = 200
_NO_DATA = 404
_DMS = re.compile(r"^(\d{2,3})(\d{2})(\d{2})([NSEW])$")
_MONTH = re.compile(r"^(\d{4})-(\d{1,2})$")
_INAPPRECIABLE = "Ip"
_YEAR_ROW = "13"
_SECONDS_PER_DEGREE = 3600
_SECONDS_PER_MINUTE = 60


class AemetAnswerError(ValueError):
    """An answer that is not what AEMET documents."""


class AemetNoData(Exception):
    """AEMET holds nothing for the request (estado 404)."""


@dataclass(frozen=True, slots=True)
class Station:
    id: str
    name: str
    province: str
    longitude: float
    latitude: float
    altitude_m: float | None


@dataclass(frozen=True, slots=True)
class Normal:
    annual_mm: float
    years: int


def _json(content: bytes) -> Any:
    try:
        return json.loads(content.decode(_CHARSET))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AemetAnswerError(f"not JSON: {exc}") from exc


def data_url(content: bytes) -> str:
    """The ``datos`` URL of a first-step answer; raises AemetNoData or AemetAnswerError."""
    answer = _json(content)
    if not isinstance(answer, dict):
        raise AemetAnswerError("the first step is not a JSON object")
    state = answer.get("estado")
    if state == _NO_DATA:
        raise AemetNoData(str(answer.get("descripcion", "")))
    url = answer.get("datos")
    if state != _OK or not isinstance(url, str) or not url.startswith("https://"):
        raise AemetAnswerError(f"estado {state}: {answer.get('descripcion', '')}")
    return url


def data_refusal(content: bytes) -> str | None:
    """What a second-step answer says instead of the data ("datos expirados"), or None
    when it holds data (a JSON list)."""
    try:
        answer = _json(content)
    except AemetAnswerError:
        return None
    if isinstance(answer, dict) and "estado" in answer:
        return f"estado {answer.get('estado')}: {answer.get('descripcion', '')}"
    return None


def _rows(content: bytes) -> list[dict[str, Any]]:
    rows = _json(content)
    if not isinstance(rows, list):
        raise AemetAnswerError("the data are not a JSON list")
    return [row for row in rows if isinstance(row, dict)]


def degrees(text: str) -> float:
    """Degrees from AEMET's ``DDMMSSH`` (or ``DDDMMSSH``); raises AemetAnswerError."""
    match = _DMS.match(text.strip())
    if match is None:
        raise AemetAnswerError(f"not a position: {text!r}")
    d, m, s, hemisphere = match.groups()
    value = int(d) + int(m) / _SECONDS_PER_MINUTE + int(s) / _SECONDS_PER_DEGREE
    return -value if hemisphere in "SW" else value


def _number(value: Any) -> float | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text == _INAPPRECIABLE:
        return 0.0
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


def parse_inventory(content: bytes) -> list[Station]:
    """The stations with an id, a name and a readable position."""
    stations = []
    for row in _rows(content):
        station, name = row.get("indicativo"), row.get("nombre")
        if not isinstance(station, str) or not station or not isinstance(name, str):
            continue
        try:
            latitude = degrees(str(row.get("latitud", "")))
            longitude = degrees(str(row.get("longitud", "")))
        except AemetAnswerError:
            continue
        stations.append(
            Station(
                id=station,
                name=name.strip(),
                province=str(row.get("provincia") or "").strip(),
                longitude=longitude,
                latitude=latitude,
                altitude_m=_number(row.get("altitud")),
            )
        )
    return stations


def parse_monthly(content: bytes) -> dict[tuple[int, int], float]:
    """The monthly totals published, by (year, month); the year rows (13) left out."""
    totals = {}
    for row in _rows(content):
        match = _MONTH.match(str(row.get("fecha", "")))
        if match is None:
            continue
        year, month = int(match.group(1)), int(match.group(2))
        value = _number(row.get("p_mes"))
        if 1 <= month <= 12 and value is not None and value >= 0:
            totals[year, month] = value
    return totals


def parse_normal(content: bytes) -> Normal | None:
    """The mean annual total and its years, or None when the normals do not state it."""
    for row in _rows(content):
        if str(row.get("mes", "")) != _YEAR_ROW:
            continue
        annual = _number(row.get("p_mes_md"))
        years = _number(row.get("p_mes_n"))
        if annual is None or annual <= 0 or years is None or years < 1:
            return None
        return Normal(annual_mm=annual, years=int(years))
    return None


__all__ = [
    "AemetAnswerError",
    "AemetNoData",
    "Normal",
    "Station",
    "data_refusal",
    "data_url",
    "degrees",
    "parse_inventory",
    "parse_monthly",
    "parse_normal",
]
