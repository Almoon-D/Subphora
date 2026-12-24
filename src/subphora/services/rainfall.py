# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Building and reading the recent-rainfall layer from AEMET (decision 0045).

- The station inventory, then per station its normal and, when it has a usable one or
  not, its monthly totals of the last complete hydrological year; each a two-step call
  (``sources.aemet``) with the owner's key in the ``api_key`` header, never in a URL,
  a log or the cache key.
- Each answer's data are cached under the request path (the ``datos`` URL expires within
  minutes and is never a key): normals for ``normals_cache_lifetime_s``, the rest for the
  catalogue's lifetime. A build stopped half-way resumes from the cache.
- The catalogue client spaces the calls for AEMET's per-minute limit; an HTTP 429 still
  waits ``rate_limit_wait_s`` and asks again, at most ``rate_limit_retries`` times.
- A station AEMET holds nothing for keeps its months missing: the layer says so, and
  never fills them in.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from subphora.config import Settings
from subphora.config.national import Rainfall
from subphora.domain.rainfall import (
    MonthTotal,
    RainfallClass,
    RainfallLayer,
    RainfallMap,
    RainfallState,
    StationRainfall,
)
from subphora.services.fetching import UpstreamFailure, provenance
from subphora.sources import CatalogueClient, SourceError, SourceTimeoutError
from subphora.sources.aemet import (
    AemetAnswerError,
    AemetNoData,
    Normal,
    Station,
    data_refusal,
    data_url,
    parse_inventory,
    parse_monthly,
    parse_normal,
)
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now
from subphora.store.national import write_json

_log = logging.getLogger(__name__)

_OK = 200
_KEY_REFUSED = 401
_RATE_LIMITED = 429
_SERVER_ERROR = 500
_MONTHS = 12

type Box = tuple[float, float, float, float]
type Sleep = Callable[[float], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class _Answer:
    content: bytes
    retrieved_at: datetime


def year_months(first: date) -> list[date]:
    """The twelve months of a hydrological year, by their first day."""
    months = []
    year, month = first.year, first.month
    for _ in range(_MONTHS):
        months.append(date(year, month, 1))
        year, month = (year + 1, 1) if month == _MONTHS else (year, month + 1)
    return months


def station_rainfall(
    station: Station,
    months: list[date],
    totals: dict[tuple[int, int], float],
    normal: Normal | None,
    min_normal_years: int,
) -> StationRainfall:
    """One station's year against its normal; missing months stay missing."""
    month_totals = tuple(
        MonthTotal(month=m, total_mm=totals.get((m.year, m.month))) for m in months
    )
    values = [m.total_mm for m in month_totals]
    total = None if any(v is None for v in values) else round(sum(v or 0.0 for v in values), 1)
    usable = normal if normal is not None and normal.years >= min_normal_years else None
    percent = None if total is None or usable is None else 100 * total / usable.annual_mm
    state = (
        RainfallState.INCOMPLETE_YEAR
        if total is None
        else RainfallState.NO_NORMAL
        if usable is None
        else RainfallState.COMPARED
    )
    return StationRainfall(
        station=station.id,
        name=station.name,
        province=station.province,
        longitude=station.longitude,
        latitude=station.latitude,
        altitude_m=station.altitude_m,
        months=month_totals,
        total_mm=total,
        normal_mm=None if usable is None else usable.annual_mm,
        normal_years=None if usable is None else usable.years,
        percent_of_normal=percent,
        state=state,
    )


def _inside(station: Station, box: Box | None) -> bool:
    if box is None:
        return True
    west, south, east, north = box
    return west <= station.longitude <= east and south <= station.latitude <= north


class RainfallBuilder:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        key: str,
        clock: Clock = utc_now,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._client = client
        self._rainfall = settings.national.context.rainfall
        self._service = settings.sources.service(self._rainfall.service)
        self._cache = cache
        self._key = key
        self._clock = clock
        self._sleep = sleep

    async def _get(self, url: str) -> bytes:
        """One GET with the key, asked again after a "limit reached" or a server error,
        each counted apart; raises UpstreamFailure."""
        publisher = self._service.publisher
        limited = failed = 0
        while True:
            try:
                response = await self._client.get(
                    url,
                    headers={"api_key": self._key},
                    max_bytes=self._service.max_response_bytes,
                )
            except SourceTimeoutError as exc:
                raise UpstreamFailure(f"{publisher}: {exc}", timeout=True) from exc
            except SourceError as exc:
                raise UpstreamFailure(f"{publisher}: {exc}") from exc
            if response.status_code == _RATE_LIMITED:
                limited += 1
                if limited > self._rainfall.rate_limit_retries:
                    raise UpstreamFailure(f"{publisher}: the request limit was still reached")
                _log.info("AEMET: limit reached; asking again in a minute")
                await self._sleep(self._rainfall.rate_limit_wait_s)
                continue
            if response.status_code >= _SERVER_ERROR:
                failed += 1
                if failed > self._rainfall.server_error_retries:
                    raise UpstreamFailure(
                        f"{publisher}: HTTP {response.status_code} after {failed} attempts"
                    )
                _log.info("AEMET: HTTP %d; asking again", response.status_code)
                await self._sleep(self._rainfall.server_error_wait_s)
                continue
            if response.status_code == _KEY_REFUSED:
                raise UpstreamFailure(f"{publisher}: the key was refused (HTTP 401)")
            if response.status_code != _OK:
                raise UpstreamFailure(f"{publisher}: HTTP {response.status_code}")
            return response.content

    async def _two_steps(self, path: str) -> bytes:
        """The data of a two-step call; empty when AEMET holds nothing. A ``datos`` URL
        that expired before it was read is asked for again. Raises UpstreamFailure."""
        publisher = self._service.publisher
        refusal = ""
        for _ in range(self._rainfall.rate_limit_retries + 1):
            first = await self._get(self._service.base_url + path)
            try:
                url = data_url(first)
            except AemetNoData:
                return b""
            except AemetAnswerError as exc:
                raise UpstreamFailure(f"{publisher}: {path}: {exc}") from exc
            content = await self._get(url)
            refused = data_refusal(content)
            if refused is None:
                return content
            refusal = refused
            _log.info("AEMET: %s; asking again", refused)
        raise UpstreamFailure(f"{publisher}: {path}: {refusal}")

    async def _data(self, path: str, lifetime_s: int) -> _Answer | None:
        """The data of a two-step call, from the cache when fresh; None when AEMET holds
        nothing. Raises UpstreamFailure."""
        service = self._service
        hit = await asyncio.to_thread(self._cache.get, service.id, path, lifetime_s)
        if hit is not None:
            return None if not hit.content else _Answer(hit.content, hit.fetched_at)
        content = await self._two_steps(path)
        now = self._clock()
        await asyncio.to_thread(self._cache.put, service.id, path, content, now, lifetime_s)
        return None if not content else _Answer(content, now)

    async def build(self, box: Box | None = None) -> RainfallLayer:
        """The layer of the stations inside ``box`` (degrees; every station when None);
        raises UpstreamFailure."""
        rainfall = self._rainfall
        lifetime = self._service.politeness.cache_lifetime_s
        first, last = rainfall.hydrological_year(self._clock().date())
        months = year_months(first)
        inventory = await self._data(rainfall.inventory_path, lifetime)
        if inventory is None:
            raise UpstreamFailure(f"{self._service.publisher}: the inventory is empty")
        try:
            stations = [s for s in parse_inventory(inventory.content) if _inside(s, box)]
        except AemetAnswerError as exc:
            raise UpstreamFailure(f"{self._service.publisher}: inventory: {exc}") from exc
        dates = [inventory.retrieved_at]
        result = []
        for index, station in enumerate(stations, start=1):
            normal_answer = await self._data(
                rainfall.normals_path.format(station=station.id),
                rainfall.normals_cache_lifetime_s,
            )
            monthly_answer = await self._data(
                rainfall.monthly_path.format(first=first.year, last=last.year, station=station.id),
                lifetime,
            )
            try:
                normal = None if normal_answer is None else parse_normal(normal_answer.content)
                totals = {} if monthly_answer is None else parse_monthly(monthly_answer.content)
            except AemetAnswerError as exc:
                raise UpstreamFailure(
                    f"{self._service.publisher}: station {station.id}: {exc}"
                ) from exc
            dates.extend(a.retrieved_at for a in (normal_answer, monthly_answer) if a)
            result.append(
                station_rainfall(station, months, totals, normal, rainfall.min_normal_years)
            )
            if index % 50 == 0:
                _log.info("AEMET: %d of %d stations read", index, len(stations))
        return RainfallLayer(
            first_month=months[0],
            last_month=months[-1],
            built_at=self._clock(),
            source=provenance(self._service, min(dates)),
            stations=tuple(result),
        )


def rainfall_path(settings: Settings, root: Path) -> Path:
    return settings.national.build.output_path(root) / settings.national.context.rainfall.file


def write_rainfall(path: Path, layer: RainfallLayer) -> None:
    write_json(path, layer)


def read_rainfall(path: Path) -> RainfallLayer | None:
    """The layer built, or None before the first build; raises ValueError when the file
    cannot be read (written by another version: build it again). Blocks."""
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return None
    try:
        return RainfallLayer.model_validate_json(content)
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}; run `subphora national rainfall` again") from exc


def classes(rainfall: Rainfall) -> tuple[RainfallClass, ...]:
    """The map's colour classes by percent of the normal."""
    edges: list[float | None] = [None, *rainfall.breaks, None]
    return tuple(
        RainfallClass(min=edges[i], max=edges[i + 1], colour=colour)
        for i, colour in enumerate(rainfall.colours)
    )


def rainfall_map(rainfall: Rainfall, layer: RainfallLayer | None) -> RainfallMap:
    return RainfallMap(
        built=layer is not None,
        layer=layer,
        classes=classes(rainfall),
        visible=rainfall.visible,
        opacity=rainfall.opacity,
        tap_radius_px=rainfall.tap_radius_px,
    )


__all__ = [
    "RainfallBuilder",
    "rainfall_map",
    "rainfall_path",
    "read_rainfall",
    "station_rainfall",
    "write_rainfall",
    "year_months",
]
