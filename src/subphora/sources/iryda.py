# Copyright (c) 2026 Almoon-D. All rights reserved.
"""IGME's sheets of the boreholes drilled by the former land-reform institute (IRYDA), one
web page per borehole (docs/knowledge/igme.md): the layers it crossed, what the drillers
noted and its pumping tests.

The page is plain HTML: a heading (``h4``) opens each part, and its figures come in tables
and in ``dt``/``dd`` pairs, with a decimal comma. Layers keep the line breaks of the old
printed sheets as a hyphen and a space ("GRAVI- LLAS"): they are joined again.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser

from subphora.sources.borehole_logs import LogRecord
from subphora.sources.boundaries import BoundaryParseError

# What a sheet has and an error page has not.
_SHEET = "Datos técnicos del sondeo"
_LAYERS = "Litologías"
_TESTS = "Ensayos de bombeo"
_CASING = "Entubaciones"
_REMARK = "Observaciones:"
_REST = "Nivel del agua:"
_LEVEL = "Nivel de agua:"
_STATIC = "Nivel estático:"
_TEST_DATE = "Fecha ensayo:"
# Columns of a test's table: its number, minutes pumped, l/s, metres to the water at the end.
_MIN_TEST_CELLS = 4
_FLOW, _PUMPED_LEVEL = 2, 3
_LAYER_CELLS = 3
# The database's blank date is the year 1.
_FIRST_YEAR = 1850

_NUMBER = re.compile(r"-?\d+(,\d+)?")
_BROKEN_WORD = re.compile(r"(?<=[^\W\d_])- (?=[^\W\d_])")


@dataclass(frozen=True, slots=True)
class PumpingTest:
    """One step of a pumping test: the flow, how far the water fell (metres below its
    level at rest) and the year, None when the sheet gives none."""

    flow_l_s: float
    drawdown_m: float
    year: int | None


@dataclass(frozen=True, slots=True)
class Sheet:
    layers: tuple[LogRecord, ...]
    # As written, None when nothing was noted.
    remark: str | None
    tests: tuple[PumpingTest, ...]
    # Whether it was lined with a tube, and whether the sheet has a pumping test, usable or
    # not.
    cased: bool = False
    pumped: bool = False
    # Metres down to the water when it was drilled; None where the sheet gives none.
    level_m: float | None = None


def _number(text: str) -> float | None:
    return float(text.replace(",", ".")) if _NUMBER.fullmatch(text) else None


def _year(text: str) -> int | None:
    try:
        year = datetime.strptime(text, "%d/%m/%Y").year
    except ValueError:
        return None
    return year if year >= _FIRST_YEAR else None


class _Reader(HTMLParser):
    """Collects the page's headings, pairs and table rows, in their order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[str] = []
        self.layers: list[list[str]] = []
        self.tests: list[PumpingTest] = []
        self.remark = ""
        self.level = ""
        self._text: list[str] | None = None
        self._term = ""
        self._row: list[str] = []
        self._rest: float | None = None
        self._tested: int | None = None

    def handle_starttag(self, tag: str, _attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h4", "dt", "dd", "td"}:
            self._text = []
        elif tag == "tr":
            self._row = []

    def handle_data(self, data: str) -> None:
        if self._text is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "tr":
            self._end_row()
        if tag not in {"h4", "dt", "dd", "td"} or self._text is None:
            return
        text = " ".join("".join(self._text).split())
        self._text = None
        if tag == "h4":
            self.headings.append(text)
        elif tag == "td":
            self._row.append(text)
        elif tag == "dt":
            self._term = text
        elif self.headings and self.headings[-1] == _TESTS:
            self._pair(text)
        elif self.headings and self.headings[-1] == _SHEET and self._term == _REMARK:
            self.remark = text
        elif self.headings and self.headings[-1] == _SHEET and self._term == _LEVEL:
            self.level = text

    def _pair(self, value: str) -> None:
        if self._term == _STATIC:
            # Opens a test: nothing of the one before holds.
            self._rest, self._tested = _number(value), None
        elif self._term == _REST:
            level = _number(value)
            self._rest = self._rest if level is None else level
        elif self._term == _TEST_DATE:
            self._tested = _year(value)

    def _end_row(self) -> None:
        part = self.headings[-1] if self.headings else ""
        if part == _LAYERS and len(self._row) == _LAYER_CELLS:
            self.layers.append(self._row)
        elif part == _TESTS and len(self._row) >= _MIN_TEST_CELLS and self._rest is not None:
            flow, level = _number(self._row[_FLOW]), _number(self._row[_PUMPED_LEVEL])
            if flow is not None and flow > 0 and level is not None and level > self._rest:
                self.tests.append(PumpingTest(flow, level - self._rest, self._tested))


def parse_sheet(content: bytes) -> Sheet:
    """The layers with depths, from the top down, and the steps of the pumping tests that
    lowered the water; raises BoundaryParseError when the page is not a borehole's sheet."""
    reader = _Reader()
    reader.feed(content.decode("utf-8", errors="replace"))
    reader.close()
    if _SHEET not in reader.headings:
        raise BoundaryParseError("the page is not a borehole's sheet")
    layers: dict[LogRecord, None] = {}
    for top_text, bottom_text, text in reader.layers:
        top, bottom = _number(top_text), _number(bottom_text)
        if top is None or bottom is None or top < 0 or bottom <= top:
            continue
        layers[LogRecord(top, bottom, _BROKEN_WORD.sub("", text), None)] = None
    return Sheet(
        layers=tuple(sorted(layers, key=lambda r: (r.top_m, r.bottom_m))),
        remark=_BROKEN_WORD.sub("", reader.remark) or None,
        tests=tuple(reader.tests),
        cased=_CASING in reader.headings,
        pumped=_TESTS in reader.headings,
        # 0 is the archive's blank.
        level_m=_number(reader.level) or None,
    )


__all__ = ["PumpingTest", "Sheet", "parse_sheet"]
