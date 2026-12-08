# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Reading the national piezometry database: an Access file the owner downloads by hand
(its form is human-only and is never automated, docs/knowledge/water-authorities.md).

The file is read with mdbtools' ``mdb-export`` (``brew install mdbtools`` or
``apt install mdbtools``), which prints a table as CSV; dates are asked as ISO dates, since
its default prints two-digit years. A ``.zip`` is unpacked to a temporary folder first.

The basin authorities' spreadsheets (also hand downloads) are ``.xlsx`` workbooks, alone or
inside a zip, read row by row with openpyxl. Nothing here touches the network.
"""

import csv
import fnmatch
import hashlib
import io
import subprocess
import tempfile
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

_ACCESS_SUFFIXES = (".accdb", ".mdb")
_DATE_FORMAT = "%Y-%m-%d"
_CHUNK = 1 << 20


class PiezometryReadError(Exception):
    """The file cannot be read: missing, not an Access database, or no mdb-export."""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


@contextmanager
def access_file(path: Path) -> Iterator[Path]:
    """The Access database itself: ``path``, or the one database inside a zip."""
    if not path.is_file():
        raise PiezometryReadError(f"{path} does not exist: download it by hand first")
    if path.suffix.lower() in _ACCESS_SUFFIXES:
        yield path
        return
    if not zipfile.is_zipfile(path):
        raise PiezometryReadError(f"{path.name} is neither an Access database nor a zip")
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith(_ACCESS_SUFFIXES)]
        if len(names) != 1:
            raise PiezometryReadError(f"{path.name} must hold one Access database, not {names}")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / Path(names[0]).name
            with archive.open(names[0]) as source, target.open("wb") as sink:
                while chunk := source.read(_CHUNK):
                    sink.write(chunk)
            yield target


def export_table(database: Path, table: str, mdb_export: str) -> Iterator[dict[str, str]]:
    """The rows of one table as dicts of column to text (empty where null)."""
    command = [mdb_export, "-D", _DATE_FORMAT, "-T", _DATE_FORMAT, str(database), table]
    try:
        result = subprocess.run(command, capture_output=True, check=False)
    except FileNotFoundError:
        raise PiezometryReadError(
            f"{mdb_export} is not installed: install mdbtools (brew install mdbtools, "
            "or apt install mdbtools)"
        ) from None
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()[:300]
        raise PiezometryReadError(f"{mdb_export} could not read {table}: {detail}")
    text = result.stdout.decode("utf-8", "replace")
    yield from csv.DictReader(io.StringIO(text))


def zip_members(path: Path, pattern: str) -> list[str]:
    """The names inside the zip ``path`` that match the glob ``pattern``, sorted."""
    if not path.is_file():
        raise PiezometryReadError(f"{path} does not exist: download it by hand first")
    if not zipfile.is_zipfile(path):
        raise PiezometryReadError(f"{path.name} is not a zip")
    with zipfile.ZipFile(path) as archive:
        return sorted(n for n in archive.namelist() if fnmatch.fnmatch(Path(n).name, pattern))


@contextmanager
def _worksheet(path: Path, sheet: str | None, member: str | None) -> Iterator[Worksheet]:
    """One sheet (the first when ``sheet`` is None) of the workbook ``path``, or of the
    workbook ``member`` inside the zip ``path``, opened read-only."""
    if not path.is_file():
        raise PiezometryReadError(f"{path} does not exist: download it by hand first")
    name = member or path.name
    try:
        if member is None:
            book = load_workbook(path, read_only=True, data_only=True)
        else:
            with zipfile.ZipFile(path) as archive:
                content = io.BytesIO(archive.read(member))
            book = load_workbook(content, read_only=True, data_only=True)
    except (BadZipFile, KeyError, OSError, ValueError) as exc:
        raise PiezometryReadError(f"{name} is not a readable .xlsx workbook: {exc}") from None
    try:
        if sheet is not None and sheet not in book.sheetnames:
            raise PiezometryReadError(f"{name} has no sheet {sheet!r} (it has {book.sheetnames})")
        worksheet = book[sheet] if sheet is not None else book.worksheets[0]
        yield worksheet
    finally:
        book.close()


def workbook_rows(
    path: Path, sheet: str | None = None, member: str | None = None
) -> Iterator[tuple[object, ...]]:
    """The rows of one sheet (the first when ``sheet`` is None) of the workbook ``path``,
    or of the workbook ``member`` inside the zip ``path``, as tuples of cell values."""
    with _worksheet(path, sheet, member) as worksheet:
        yield from worksheet.iter_rows(values_only=True)


def _fill(cell: object) -> str | None:
    """A cell's solid fill colour as a key ("FFFFFF00", or "theme:7:0.6"), or None."""
    fill = getattr(cell, "fill", None)
    if fill is None or fill.fill_type != "solid":
        return None
    colour = fill.fgColor
    if colour.type == "rgb":
        return str(colour.rgb)
    if colour.type == "theme":
        return f"theme:{colour.theme}:{round(float(colour.tint), 2)}"
    return f"{colour.type}:{colour.value}"


def workbook_fills(
    path: Path, sheet: str
) -> Iterator[tuple[tuple[object, ...], tuple[str | None, ...]]]:
    """The rows of one sheet of the workbook ``path``: each cell's value and its solid
    fill colour (see ``_fill``), for files that mark readings by colour."""
    with _worksheet(path, sheet, None) as worksheet:
        for row in worksheet.iter_rows():
            yield (
                tuple(getattr(cell, "value", None) for cell in row),
                tuple(_fill(cell) for cell in row),
            )
