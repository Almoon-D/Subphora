# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``subphora piezometry import``: the national piezometry database and the basin
authorities' spreadsheets (hand downloads in ``data/``) summarised per piezometer, and the
imported levels as the detailed map reads them (MASTER_PLAN §4.3, depth).

- A basin file's levels join the national piezometer of the same code; a piezometer only
  the basin file holds is added with its own coordinates and body (Júcar's code, or
  Guadiana's body name matched to a national one; unmatched, it is left out). A date
  measured by both keeps the national level.

- A level is the water-table elevation (m a.s.l.) of a measurement; rows without one,
  without a date or for an unknown piezometer are skipped.
- A piezometer keeps the median of its levels over the ``recent_years`` before its last
  measurement, with the configured quantiles as its seasonal range; it is left out with
  too few measurements there, a last one older than ``max_age_years``, no monitored body
  or no coordinates in a known UTM zone. Nothing is filled in.
- Coordinates follow the row's UTM zone (30 or 31), whatever the column names say.
- A reading a basin file flags as taken while pumping (or doubtful, or wrong) is never a
  level, and another source's reading of the same piezometer and month is dropped with it
  when it is the same reading: within ``flag_within_m`` of its level (Júcar, which can
  hold a static and a dynamic reading in one month), or any (Guadiana, one a month). The
  national database flags nothing.
- Each kept piezometer carries its trend over the longer window (decision 0049), from the
  same levels.
"""

import logging
import math
import statistics
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from itertools import combinations
from pathlib import Path

import numpy as np

from subphora.config import Settings
from subphora.config.depth import LevelSummary, PiezometrySettings
from subphora.countries.es.crs import utm_crs, utm_zone
from subphora.domain.depth import LevelsSource
from subphora.domain.drought import RainMemory
from subphora.domain.piezometry import Piezometer, PiezometryDataset
from subphora.geo.grid import transform_xy
from subphora.model.depth import HeldOut, PiezometerPoint, held_out, relief_near
from subphora.model.drought import DroughtHeldOut, drought_record
from subphora.model.drought import held_out as held_out_drought
from subphora.model.trend import level_trend
from subphora.services.basin_levels import BasinLevels, read_basin
from subphora.sources.piezometry import access_file, export_table, sha256_of
from subphora.store.piezometry import write_piezometry

_log = logging.getLogger(__name__)
_LON_LAT = "EPSG:4326"
# The check reports its result by this many bands of distance.
_CHECK_BANDS = 4
# And by these estimated depths to the water.
_CHECK_DEPTHS_M = (0.0, 10.0, 30.0, 100.0)
_DAYS_PER_YEAR = 365.25


def _number(text: str | None) -> float | None:
    if text is None or not text.strip():
        return None
    try:
        value = float(text.strip().replace(",", "."))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _date(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return date.fromisoformat(text.strip()[:10])
    except ValueError:
        return None


def _id(text: str | None) -> int | None:
    value = _number(text)
    return None if value is None or not value.is_integer() else int(value)


def _text(row: dict[str, str], column: str) -> str:
    return (row.get(column) or "").strip()


@dataclass(frozen=True, slots=True)
class LevelsSummary:
    level: float
    low: float
    high: float
    count: int
    first: date
    last: date


def summarise(
    levels: list[tuple[date, float]], summary: LevelSummary, today: date
) -> LevelsSummary | None:
    """A piezometer's (or a well's) recent median level and seasonal range, or None (left
    out: too old, or too few recent measurements)."""
    if not levels:
        return None
    last = max(d for d, _ in levels)
    if (today - last).days > summary.max_age_years * _DAYS_PER_YEAR:
        return None
    start = last - timedelta(days=summary.recent_years * _DAYS_PER_YEAR)
    recent = [(d, v) for d, v in levels if d > start]
    if len(recent) < summary.min_measurements:
        return None
    values = np.array([v for _, v in recent], dtype=np.float64)
    low, median, high = np.quantile(values, [summary.low_quantile, 0.5, summary.high_quantile])
    return LevelsSummary(
        level=float(median),
        low=float(low),
        high=float(high),
        count=len(recent),
        first=min(d for d, _ in recent),
        last=last,
    )


@dataclass(slots=True)
class _Station:
    """A piezometer before its summary: where it is, its body, and its tagged levels."""

    id: str
    code: str
    name: str
    body: str
    body_label: str
    longitude: float
    latitude: float
    ground_m: float | None
    levels: dict[date, tuple[float, str]]
    # Readings a basin file flags, by month (year, month): their level, the service that
    # flags them, and how near another source's reading of that month must be to be the
    # same one (None: any).
    flagged: dict[tuple[int, int], list[tuple[float | None, str, float | None]]] = field(
        default_factory=lambda: defaultdict(list)
    )

    def add(self, levels: list[tuple[date, float]], service: str) -> None:
        for day, value in levels:
            # A date measured twice keeps the first source's value (the national one).
            self.levels.setdefault(day, (value, service))

    def flag(
        self, readings: list[tuple[date, float | None]], service: str, within_m: float | None
    ) -> None:
        for day, level in readings:
            self.flagged[(day.year, day.month)].append((level, service, within_m))

    def _is_flagged(self, day: date, value: float, service: str) -> bool:
        return any(
            by != service
            and (within is None or (level is not None and abs(value - level) <= within))
            for level, by, within in self.flagged.get((day.year, day.month), ())
        )

    def kept(self) -> dict[date, tuple[float, str]]:
        """Its levels without another source's copy of a flagged reading."""
        return {
            day: (value, service)
            for day, (value, service) in self.levels.items()
            if not self._is_flagged(day, value, service)
        }

    @property
    def left_out_flagged(self) -> int:
        return sum(len(readings) for readings in self.flagged.values())


def _fold(text: str) -> str:
    """A body name compared without accents, case, spaces, punctuation or a leading
    number ("6-Mancha Occidental II") and a trailing note ("(AC. SUP)")."""
    plain = unicodedata.normalize("NFKD", text.split("(")[0]).encode("ascii", "ignore").decode()
    return "".join(ch for ch in plain.lower().lstrip("0123456789-. ") if ch.isalnum())


@dataclass(frozen=True, slots=True)
class _Read:
    """The stations of every file, and what was read: the services in order, each one's file
    name and sha256, and how many stations and levels."""

    stations: dict[str, _Station]
    services: list[str]
    files: dict[str, tuple[str, str]]
    read: int
    levels_read: int


def _read_stations(settings: Settings, root: Path) -> _Read:
    piezometry = settings.piezometry
    path = piezometry.input_path(root)
    stations, read, levels_read, national = _national(piezometry, path)
    services = [piezometry.service]
    files = {piezometry.service: (path.name, national)}
    for basin in piezometry.basins:
        basin_path = basin.input if basin.input.is_absolute() else root / basin.input
        if not basin_path.is_file():
            _log.info("%s: %s not found, skipped", basin.service, basin_path)
            continue
        found = read_basin(basin, basin_path)
        files[basin.service] = (basin_path.name, sha256_of(basin_path))
        services.append(basin.service)
        levels_read += found.rows_read
        read += _join(stations, found, basin.service, basin.crs, basin.flag_within_m, piezometry)
    return _Read(stations, services, files, read, levels_read)


@dataclass(frozen=True, slots=True)
class Series:
    """A station's place and its levels, without the readings its sources flag."""

    code: str
    longitude: float
    latitude: float
    levels: list[tuple[date, float]]


def read_series(settings: Settings, root: Path) -> list[Series]:
    """Every station's whole series, from the files ``import_piezometry`` reads."""
    return [
        Series(
            code=station.code,
            longitude=station.longitude,
            latitude=station.latitude,
            levels=[(day, value) for day, (value, _) in station.kept().items()],
        )
        for station in _read_stations(settings, root).stations.values()
    ]


def import_piezometry(settings: Settings, root: Path, now: datetime) -> PiezometryDataset:
    """Read the national database and the basin files present, summarise each piezometer
    and write the result; raises PiezometryReadError when a file cannot be read."""
    piezometry = settings.piezometry
    found = _read_stations(settings, root)
    stations, services, files = found.stations, found.services, found.files
    today = now.date()
    rain = settings.rain_memory.by_code()
    summaries = [_summarised(s, piezometry, rain, today) for s in stations.values()]
    kept = [p for p, _ in (x for x in summaries if x is not None)]
    periods: dict[str, list[date]] = defaultdict(list)
    for _, used in (x for x in summaries if x is not None):
        for service_id, days in used.items():
            periods[service_id].extend(days)
    if not kept:
        raise ValueError("no piezometer has enough recent levels: check the files and summary")
    sources = []
    for service_id in services:
        if not periods[service_id]:
            continue
        service = settings.sources.service(service_id)
        name, digest = files[service_id]
        sources.append(
            LevelsSource(
                service_id=service.id,
                publisher=service.publisher,
                attribution=service.attribution,
                file_name=name,
                sha256=digest,
                imported_at=now,
                levels_from=min(periods[service_id]),
                levels_to=max(periods[service_id]),
            )
        )
    dataset = PiezometryDataset(
        sources=tuple(sources),
        piezometers_read=found.read,
        levels_read=found.levels_read,
        left_out=found.read - len(kept),
        piezometers=tuple(kept),
    )
    write_piezometry(piezometry.output_path(root), dataset)
    _log.info("%d piezometers kept of %d", len(kept), found.read)
    return dataset


def _national(
    settings: PiezometrySettings, path: Path
) -> tuple[dict[str, _Station], int, int, str]:
    """The national database's placed stations by code, the stations and levels read, and
    the file's sha256."""
    columns = settings.columns
    with access_file(path) as database:
        digest = sha256_of(path)
        rows = list(export_table(database, settings.tables.piezometers, settings.mdb_export))
        by_id: dict[int, list[tuple[date, float]]] = defaultdict(list)
        levels_read = 0
        for row in export_table(database, settings.tables.levels, settings.mdb_export):
            levels_read += 1
            key, when, level = (
                _id(row.get(columns.level_id)),
                _date(row.get(columns.date)),
                _number(row.get(columns.level)),
            )
            if key is not None and when is not None and level is not None:
                by_id[key].append((when, level))
    stations: dict[str, _Station] = {}
    for row in rows:
        key = _id(row.get(columns.id))
        body = _text(row, columns.body)
        zone = _id(row.get(columns.zone))
        crs = settings.zones.get(str(zone)) if zone is not None else None
        x, y = _number(row.get(columns.x)), _number(row.get(columns.y))
        if key is None or not body or body == "-" or crs is None or x is None or y is None:
            continue  # read and left out: no body or no place
        lon, lat = transform_xy(x, y, crs, _LON_LAT)
        code = _text(row, columns.code) or str(key)
        station = _Station(
            id=str(key),
            code=code,
            name=_text(row, columns.name),
            body=settings.body_code(body),
            body_label=_text(row, columns.body_label),
            longitude=lon,
            latitude=lat,
            ground_m=_number(row.get(columns.ground)),
            levels={},
        )
        station.add(by_id.get(key, []), settings.service)
        stations[code] = station
    return stations, len(rows), levels_read, digest


def _join(
    stations: dict[str, _Station],
    found: BasinLevels,
    service: str,
    crs: str,
    flag_within_m: float | None,
    settings: PiezometrySettings,
) -> int:
    """Add a basin file's levels to the stations of the same code, and its other stations
    with their own place and body; returns how many new stations were read."""
    bodies = {_fold(s.body_label): s.body for s in stations.values() if s.body_label and s.body}
    added = 0
    for code, station in found.stations.items():
        levels = found.levels.get(code, [])
        flagged = found.flagged.get(code, [])
        known = stations.get(code)
        if known is not None:
            known.add(levels, service)
            known.flag(flagged, service, flag_within_m)
            continue
        added += 1
        body = station.body or bodies.get(_fold(station.body_label))
        if not levels or body is None:
            continue  # read and left out: no level, or a body named nowhere else
        lon, lat = transform_xy(station.x, station.y, crs, _LON_LAT)
        new = _Station(
            id=f"{service}:{code}",
            code=code,
            name=station.name,
            body=settings.body_code(body),
            body_label=station.body_label,
            longitude=lon,
            latitude=lat,
            ground_m=station.ground_m,
            levels={},
        )
        new.add(levels, service)
        new.flag(flagged, service, flag_within_m)
        stations[f"{service}:{code}"] = new
    return added


def _summarised(
    station: _Station,
    settings: PiezometrySettings,
    rain: Mapping[str, RainMemory],
    today: date,
) -> tuple[Piezometer, dict[str, tuple[date, date]]] | None:
    """The piezometer's summary and, per source, the first and last day it gives in the
    summarised window; None when it is left out."""
    kept = station.kept()
    levels = [(day, value) for day, (value, _) in kept.items()]
    summary = summarise(levels, settings.summary, today)
    if summary is None:
        return None
    days: dict[str, list[date]] = defaultdict(list)
    for day, (_, service_id) in kept.items():
        if summary.first <= day <= summary.last:
            days[service_id].append(day)
    order = [settings.service, *(b.service for b in settings.basins)]
    piezometer = Piezometer(
        id=station.id,
        code=station.code,
        name=station.name,
        body=station.body,
        body_label=station.body_label,
        longitude=station.longitude,
        latitude=station.latitude,
        ground_m=station.ground_m,
        level_m=summary.level,
        level_low_m=summary.low,
        level_high_m=summary.high,
        measurements=summary.count,
        first=summary.first,
        last=summary.last,
        sources=tuple(s for s in order if s in days),
        trend=level_trend(station.id, levels, settings.trend, today, station.left_out_flagged),
        drought=drought_record(levels, summary.level, settings.drought),
        rain=rain.get(station.code),
    )
    return piezometer, {s: (min(d), max(d)) for s, d in days.items()}


def held_out_levels(dataset: PiezometryDataset, settings: Settings) -> list[HeldOut]:
    """Every imported piezometer estimated from its neighbours alone (``held_out``). Each
    body is measured in the UTM zone of its first piezometer."""
    table = settings.piezometry.water_table
    bodies: dict[str, list[Piezometer]] = defaultdict(list)
    for piezometer in dataset.piezometers:
        bodies[piezometer.body].append(piezometer)
    checks: list[HeldOut] = []
    for members in bodies.values():
        crs = utm_crs(utm_zone(members[0].longitude))
        checks += held_out([_projected(p, crs) for p in members], table)
    return checks


def held_out_droughts(dataset: PiezometryDataset, settings: Settings) -> list[DroughtHeldOut]:
    """Every piezometer with a drought record estimated from its neighbours alone."""
    piezometry = settings.piezometry
    bodies: dict[str, list[Piezometer]] = defaultdict(list)
    for piezometer in dataset.piezometers:
        bodies[piezometer.body].append(piezometer)
    checks: list[DroughtHeldOut] = []
    for members in bodies.values():
        crs = utm_crs(utm_zone(members[0].longitude))
        points = [_projected(p, crs) for p in members]
        checks += held_out_drought(
            points, piezometry.water_table, piezometry.drought, settings.rain_memory
        )
    return checks


def held_out_bands(
    checks: Sequence[HeldOut], settings: Settings
) -> list[tuple[str, list[HeldOut]]]:
    """The checks by quarters of the maximum distance to the nearest piezometer used, and
    by the depth estimated: a range that holds on average may still fail for deep water."""
    step = settings.piezometry.water_table.max_distance_m / _CHECK_BANDS
    by_distance = [
        (
            f"nearest {band * step:.0f}-{(band + 1) * step:.0f} m",
            [c for c in checks if min(int(c.nearest_m // step), _CHECK_BANDS - 1) == band],
        )
        for band in range(_CHECK_BANDS)
    ]
    by_depth = [
        (
            f"water {low:g} m deep or more"
            if math.isinf(high)
            else f"water {low:g}-{high:g} m deep",
            [c for c in checks if low <= c.depth_m < high],
        )
        for low, high in zip(_CHECK_DEPTHS_M, (*_CHECK_DEPTHS_M[1:], math.inf), strict=True)
    ]
    return [*by_distance, *by_depth]


@dataclass(frozen=True, slots=True)
class ReliefPairs:
    """Pairs of piezometers of one body whose ground differs by ``relief_m`` or more, up to
    ``below_m`` (infinite in the last)."""

    relief_m: float
    below_m: float
    pairs: int
    # The share where the lower one has the shallower water, and the median metres deeper
    # per metre higher.
    agreement: float
    metres_per_metre: float


def relief_pairs(dataset: PiezometryDataset, settings: Settings) -> list[ReliefPairs]:
    """How the depth to water follows the height of the ground between near piezometers of
    one body, from each relief of ``comparison.water.agreement`` to the next: what comparing
    the spots of an area rests on (decision 0060). Without their ground elevation, or with
    a level above it, they are not compared."""
    water = settings.comparison.water
    near, far = water.pair_distance_m
    bodies: dict[str, list[Piezometer]] = defaultdict(list)
    for piezometer in dataset.piezometers:
        if piezometer.ground_m is not None and piezometer.ground_m >= piezometer.level_m:
            bodies[piezometer.body].append(piezometer)
    found: list[tuple[float, float]] = []
    for members in bodies.values():
        crs = utm_crs(utm_zone(members[0].longitude))
        points = [_projected(p, crs) for p in members]
        for (p, a), (q, b) in combinations(zip(members, points, strict=True), 2):
            if near <= math.hypot(a.x - b.x, a.y - b.y) <= far:
                rise = (p.ground_m or 0.0) - (q.ground_m or 0.0)
                deeper = rise - (p.level_m - q.level_m)
                found.append((abs(rise), deeper if rise > 0 else -deeper))
    reliefs = [a.relief_m for a in water.agreement]
    bands = []
    for low, high in zip(reliefs, [*reliefs[1:], math.inf], strict=True):
        held = [(rise, deeper) for rise, deeper in found if low <= rise < high]
        if held:
            bands.append(
                ReliefPairs(
                    relief_m=low,
                    below_m=high,
                    pairs=len(held),
                    agreement=sum(deeper > 0 for _, deeper in held) / len(held),
                    metres_per_metre=statistics.median(deeper / rise for rise, deeper in held),
                )
            )
    return bands


def _projected(p: Piezometer, crs: str) -> PiezometerPoint:
    x, y = transform_xy(p.longitude, p.latitude, _LON_LAT, crs)
    return PiezometerPoint(
        x=x,
        y=y,
        body=p.body,
        level_m=p.level_m,
        low_m=p.level_low_m,
        high_m=p.level_high_m,
        ground_m=p.ground_m,
        sources=p.sources,
        trend=p.trend,
        drought=p.drought,
        rain=p.rain,
    )


def piezometer_points(
    dataset: PiezometryDataset,
    crs: str,
    bounds: tuple[float, float, float, float],
    settings: PiezometrySettings,
) -> list[PiezometerPoint]:
    """The piezometers near enough to ``bounds`` (in ``crs``) to be used there, projected,
    each with the relief of its body's levels around it."""
    west, south, east, north = bounds
    reach = max(settings.water_table.max_distance_m, settings.drought.max_distance_m)
    relief = settings.water_table.relief
    # Levels imported before droughts were read have no record at all: that is said.
    read = any(p.drought is not None for p in dataset.piezometers)
    points = [replace(_projected(p, crs), drought_read=read) for p in dataset.piezometers]
    near = [
        p
        for p in points
        if west - reach <= p.x <= east + reach and south - reach <= p.y <= north + reach
    ]
    bodies = {
        body: [p for p in points if p.body == body] for body in dict.fromkeys(p.body for p in near)
    }
    return [replace(p, relief=relief_near(p.x, p.y, bodies[p.body], relief)) for p in near]
