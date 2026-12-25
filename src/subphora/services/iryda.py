# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The boreholes drilled by the former land-reform institute (IRYDA) near a place, read from
IGME: an index of points, and one sheet each with its layers and pumping tests.

Their logs join the inventory's in the most probable composition (decision 0068), and the
detailed map lists the nearest ones with what their tests gave. Reading them never fails a
page: what was read before the first failure or the end of the time budget is used, and
``complete`` says whether something is missing.
"""

import asyncio
import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Any

from subphora.config import Settings
from subphora.config.composition import OutcomeSettings
from subphora.domain.old_boreholes import OldBorehole, OldBoreholes, Outcome, PumpingTest
from subphora.geo.grid import Bounds, buffered
from subphora.geo.raster import Geometry
from subphora.model.section import BoreholePoint, inside_rings
from subphora.services.composition import Logs, box_gap
from subphora.services.fetching import CachedFetcher, Fetched, UpstreamFailure
from subphora.services.inputs import InputFailure, InputFetcher
from subphora.sources import CatalogueClient
from subphora.sources.boundaries import BoundaryParseError
from subphora.sources.iryda import Sheet, parse_sheet
from subphora.store import FileCache
from subphora.store.file_cache import Clock, utc_now

# Ids of the inventory's boreholes have three parts: these never match one.
_ID_PREFIX = "iryda-"
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_FIRST_YEAR = 1850


@dataclass(frozen=True, slots=True)
class IrydaBorehole:
    point: BoreholePoint
    place: str | None
    year: int | None


@dataclass(slots=True)
class IrydaRead:
    """The nearest boreholes, the sheets read by borehole id, and whether every one asked
    for answered."""

    boreholes: list[IrydaBorehole] = field(default_factory=list)
    sheets: dict[str, Sheet] = field(default_factory=dict)
    fetched: list[Fetched] = field(default_factory=list)
    complete: bool = False


def _text(value: Any) -> str:
    return "" if value is None else " ".join(str(value).split())


def _number(value: Any) -> float | None:
    """0 is the archive's blank."""
    return float(value) if isinstance(value, int | float) and value else None


def _year(milliseconds: Any) -> int | None:
    if not isinstance(milliseconds, int | float):
        return None
    try:
        year = (_EPOCH + timedelta(milliseconds=milliseconds)).year
    except OverflowError:
        return None
    return year if year >= _FIRST_YEAR else None


def _place(feature: dict[str, Any]) -> tuple[Any, ...]:
    return tuple((feature.get("geometry") or {}).get("coordinates") or ())


class IrydaReader:
    def __init__(
        self,
        client: CatalogueClient,
        settings: Settings,
        cache: FileCache,
        clock: Clock = utc_now,
    ) -> None:
        self._inputs = InputFetcher(client, settings, cache, clock)
        self._fetcher = CachedFetcher(client, cache, clock)
        self._settings = settings

    async def index(self, box: Bounds, crs: str) -> list[IrydaBorehole]:
        """The boreholes in ``box`` deep enough to use, in ``crs``; raises InputFailure. The
        service turns the box into its own CRS and answers some around it: those are left
        out, so that two boxes side by side never share one. So are those at a point that
        many share: it stands for a town or a scheme, not for where they were drilled."""
        west, south, east, north = box
        dataset = self._settings.composition.iryda
        features, _ = await self._inputs.arcgis(
            dataset.index_service,
            dataset.index_path,
            box,
            crs,
            [
                dataset.link_field,
                dataset.place_field,
                dataset.kind_field,
                dataset.depth_field,
                dataset.ground_field,
                *dataset.date_fields,
            ],
            None,
        )
        shared = Counter(_place(feature) for feature in features)
        found: dict[str, IrydaBorehole] = {}
        for feature in features:
            properties: dict[str, Any] = feature.get("properties") or {}
            geometry = feature.get("geometry") or {}
            at: Any = geometry.get("coordinates")
            number = re.search(r"/(\d+)$", _text(properties.get(dataset.link_field)))
            depth = _number(properties.get(dataset.depth_field))
            if (
                number is None
                or depth is None
                or depth < self._settings.composition.logs.min_depth_m
                or geometry.get("type") != "Point"
                or shared[_place(feature)] >= dataset.placeholder_from
                or not (west <= at[0] < east and south <= at[1] < north)
            ):
                continue
            borehole = _ID_PREFIX + number[1]
            years = (_year(properties.get(f)) for f in dataset.date_fields)
            found.setdefault(
                borehole,
                IrydaBorehole(
                    point=BoreholePoint(
                        x=float(at[0]),
                        y=float(at[1]),
                        kind=_text(properties.get(dataset.kind_field)) or dataset.kind_unnamed,
                        depth_m=depth,
                        ground_m=_number(properties.get(dataset.ground_field)),
                        id=borehole,
                    ),
                    place=_text(properties.get(dataset.place_field)) or None,
                    year=next((y for y in years if y is not None), None),
                ),
            )
        return list(found.values())

    async def sheet(self, borehole: str) -> tuple[Sheet, Fetched]:
        """A borehole's sheet; raises UpstreamFailure or BoundaryParseError."""
        dataset = self._settings.composition.iryda
        service = self._settings.sources.service(dataset.service)
        path = dataset.path.format(number=borehole.removeprefix(_ID_PREFIX))
        fetched = await self._fetcher.fetch(service, service.base_url + path, {})
        sheet = parse_sheet(fetched.content)
        await self._fetcher.store(service, fetched)
        return sheet, fetched

    async def near(self, box: Bounds, crs: str, count: int) -> IrydaRead:
        """The ``count`` boreholes nearest to ``box`` (in ``crs``) and their sheets."""
        logs = self._settings.composition.logs
        result = IrydaRead()

        async def one(borehole: str) -> None:
            sheet, fetched = await self.sheet(borehole)
            result.sheets[borehole] = sheet
            result.fetched.append(fetched)

        async def read() -> None:
            reachable = sorted(
                (gap, b.point.id or "", b)
                for b in await self.index(buffered(box, logs.max_distance_m), crs)
                if (gap := box_gap(b.point.x, b.point.y, box)) <= logs.max_distance_m
            )
            result.boreholes.extend(b for *_, b in reachable[:count])
            async with asyncio.TaskGroup() as group:
                for _, borehole, _ in reachable[:count]:
                    group.create_task(one(borehole))
            result.complete = True

        try:
            async with asyncio.timeout(logs.budget_s):
                await read()
        except* TimeoutError, InputFailure, UpstreamFailure, BoundaryParseError:
            pass  # ``complete`` says it, and the page with it
        return result


def joined(
    logs: Logs, inventory: Sequence[BoreholePoint], iryda: IrydaRead, settings: Settings
) -> tuple[Logs, list[BoreholePoint]]:
    """The inventory's logs with IRYDA's, and the boreholes of both, less those of IRYDA that
    are one of the inventory's with a log."""
    dataset = settings.composition.iryda
    logged = [p for p in inventory if p.id is not None and logs.layers.get(p.id)]

    def twin(point: BoreholePoint) -> bool:
        return any(
            abs(p.depth_m - point.depth_m) <= dataset.twin_depth_m
            and (p.x - point.x) ** 2 + (p.y - point.y) ** 2 < dataset.twin_m**2
            for p in logged
        )

    own = [b.point for b in iryda.boreholes if not twin(b.point)]
    layers = {
        p.id: iryda.sheets[p.id].layers for p in own if p.id is not None and p.id in iryda.sheets
    }
    return (
        Logs(
            asked=logs.asked + len(own),
            layers=logs.layers | layers,
            fetched=logs.fetched,
            failed=logs.failed or not iryda.complete,
        ),
        [*inventory, *own],
    )


def best_test(sheet: Sheet, depth_m: float) -> PumpingTest | None:
    """The step of its pumping tests with the most flow; None without a usable one. A few
    sheets give a level below the borehole's own bottom: those steps are left out."""
    steps = [t for t in sheet.tests if t.drawdown_m < depth_m]
    best = max(steps, key=lambda t: (t.flow_l_s, -t.drawdown_m), default=None)
    if best is None:
        return None
    return PumpingTest(flow_l_s=best.flow_l_s, drawdown_m=best.drawdown_m, year=best.year)


def outcome(sheet: Sheet, depth_m: float, settings: OutcomeSettings) -> Outcome:
    """Whether the borehole found water, as far as its sheet tells."""
    remark = (sheet.remark or "").upper()

    def says(patterns: Sequence[re.Pattern[str]]) -> bool:
        return any(p.search(remark) for p in patterns)

    if says(settings.failed) and not says(settings.not_failed):
        return Outcome.NOT_FOUND
    test = best_test(sheet, depth_m)
    flows = [] if test is None else [test.flow_l_s]
    if not flows:
        written = (m for p in settings.flow for m in p.finditer(remark))
        flows = [float(m[1].replace(",", ".")) for m in written]
    if flows:
        return Outcome.FOUND if max(flows) >= settings.min_flow_l_s else Outcome.NOT_FOUND
    if says(settings.flowing) or (sheet.cased and sheet.level_m is not None):
        return Outcome.FOUND
    return Outcome.UNCLEAR if sheet.cased or sheet.pumped else Outcome.NOT_FOUND


def land_gap(x: float, y: float, land: Sequence[Geometry]) -> float:
    """The distance from a point to the polygons, 0 inside one. A farm's parcels can lie
    apart, so its box holds ground that is far from all of them."""
    polygons = [shape["coordinates"] for shape in land]
    if inside_rings(x, y, polygons):
        return 0.0
    gaps = []
    for (x0, y0), (x1, y1) in (e for rings in polygons for r in rings for e in pairwise(r)):
        dx, dy = x1 - x0, y1 - y0
        length = dx * dx + dy * dy
        along = min(max(((x - x0) * dx + (y - y0) * dy) / length, 0.0), 1.0) if length else 0.0
        gaps.append(math.hypot(x - x0 - along * dx, y - y0 - along * dy))
    return min(gaps)


def old_boreholes(iryda: IrydaRead, land: Sequence[Geometry], settings: Settings) -> OldBoreholes:
    """The facts an area's page lists, from the sheets read: the nearest boreholes with a
    pumping test or a remark, then those without, up to ``listed``."""
    searched_m = settings.composition.logs.max_distance_m
    listed = []
    for borehole in iryda.boreholes:
        point = borehole.point
        sheet = iryda.sheets.get(point.id or "")
        distance_m = land_gap(point.x, point.y, land)
        if point.id is None or sheet is None or distance_m > searched_m:
            continue
        listed.append(
            OldBorehole(
                id=point.id,
                place=borehole.place,
                distance_m=distance_m,
                depth_m=point.depth_m,
                year=borehole.year,
                remark=sheet.remark,
                test=best_test(sheet, point.depth_m),
                outcome=outcome(sheet, point.depth_m, settings.composition.iryda.outcome),
            )
        )
    count = settings.composition.iryda.listed
    told = sorted(listed, key=lambda b: (b.test is None and b.remark is None, b.distance_m))
    return OldBoreholes(
        searched_m=searched_m,
        complete=iryda.complete,
        provenance=min(
            (f.provenance for f in iryda.fetched), key=lambda p: p.retrieved_at, default=None
        ),
        boreholes=tuple(sorted(told[:count], key=lambda b: b.distance_m)),
    )


__all__ = [
    "IrydaBorehole",
    "IrydaRead",
    "IrydaReader",
    "best_test",
    "joined",
    "land_gap",
    "old_boreholes",
    "outcome",
]
