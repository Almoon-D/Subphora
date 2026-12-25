# Copyright (c) 2026 Almoon-D. All rights reserved.
"""IGME's borehole logs and dated water levels, one well per request
(docs/knowledge/igme.md): the answer is a JSON object whose ``result`` lists the layers, one
row per material, with ``top`` and ``bottom`` in metres below the ground, or null where the
inventory only names the unit; or the readings, with their date, the metres below the ground
to the water and, for one taken after pumping, for how long."""

import json
import math
from dataclasses import dataclass
from datetime import date
from typing import Any

from subphora.sources.boundaries import BoundaryParseError


@dataclass(frozen=True, slots=True)
class LogRecord:
    top_m: float
    bottom_m: float
    text: str
    age: str | None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return float(value)


def _rows(content: bytes) -> list[dict[str, Any]]:
    try:
        rows = json.loads(content)["result"]
    except (ValueError, KeyError, TypeError) as exc:
        raise BoundaryParseError("the borehole's answer is not the expected JSON") from exc
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise BoundaryParseError("the borehole's answer has no list of objects")
    return rows


def parse_log(content: bytes) -> tuple[LogRecord, ...]:
    """The layers that have depths, from the top down, each once; none when the body is
    empty (the service holds no log). A layer with no top starts at the ground; one whose
    depths make no sense is left out."""
    if not content:
        return ()
    found: dict[LogRecord, None] = {}
    for row in _rows(content):
        top, bottom = _number(row.get("top")) or 0.0, _number(row.get("bottom"))
        if bottom is None or top < 0 or bottom <= top:
            continue
        text = str(row.get("lithology") or "").strip()
        age = str(row.get("age") or "").strip() or None
        found[LogRecord(top, bottom, text, age)] = None
    return tuple(sorted(found, key=lambda r: (r.top_m, r.bottom_m)))


def parse_levels(content: bytes) -> tuple[tuple[date, float], ...]:
    """The dated depths to the water (metres below the ground), oldest first; none when the
    body is empty. A reading with no date or depth, above the ground, or taken after pumping
    is left out."""
    if not content:
        return ()
    found = []
    for row in _rows(content):
        depth = _number(row.get("nivelpzM"))
        if depth is None or depth < 0 or row.get("durbombeo") is not None:
            continue
        try:
            day = date.fromisoformat(str(row.get("fechaPz"))[:10])
        except ValueError:
            continue
        found.append((day, depth))
    return tuple(sorted(found))


__all__ = ["LogRecord", "parse_levels", "parse_log"]
