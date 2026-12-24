# Copyright (c) 2026 Almoon-D. All rights reserved.
"""IGME's borehole logs, one well per request (docs/knowledge/igme.md): the answer is a
JSON object whose ``result`` lists the layers, one row per material, with ``top`` and
``bottom`` in metres below the ground, or null where the inventory only names the unit."""

import json
import math
from dataclasses import dataclass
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


def parse_log(content: bytes) -> tuple[LogRecord, ...]:
    """The layers that have depths, from the top down, each once; none when the body is
    empty (the service holds no log). A layer with no top starts at the ground; one whose
    depths make no sense is left out."""
    if not content:
        return ()
    try:
        rows = json.loads(content)["result"]
    except (ValueError, KeyError, TypeError) as exc:
        raise BoundaryParseError("the borehole log is not the expected JSON") from exc
    if not isinstance(rows, list):
        raise BoundaryParseError("the borehole log has no list of layers")
    found: dict[LogRecord, None] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise BoundaryParseError("a layer of the borehole log is not an object")
        top, bottom = _number(row.get("top")) or 0.0, _number(row.get("bottom"))
        if bottom is None or top < 0 or bottom <= top:
            continue
        text = str(row.get("lithology") or "").strip()
        age = str(row.get("age") or "").strip() or None
        found[LogRecord(top, bottom, text, age)] = None
    return tuple(sorted(found, key=lambda r: (r.top_m, r.bottom_m)))


__all__ = ["LogRecord", "parse_log"]
