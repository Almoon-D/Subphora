# Copyright (c) 2026 Almoon-D. All rights reserved.
"""What stands on a block's ground (decision 0075): the constructions of the national map's
vector tiles, and the wells that are not among the block's public boreholes. Both only help
to find one's way in the block: no estimate reads them, so a service that fails leaves the
block without its constructions, and the block says so.
"""

import asyncio
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from subphora.config import Settings
from subphora.config.section import ConstructionSettings
from subphora.domain.block import (
    BlockBorehole,
    BlockConstruction,
    BlockWell,
    ConstructionKind,
    WellKind,
)
from subphora.domain.views import KnownKind, KnownWater
from subphora.domain.wells import WellRecord
from subphora.geo.grid import (
    Bounds,
    geometry_bounds,
    lon_lat_bounds,
    transform_geometry,
    transform_xy,
)
from subphora.geo.raster import Geometry
from subphora.geo.tiles import tiles_covering
from subphora.geo.vector_tiles import VectorTileError, polygons_named
from subphora.services.fetching import Fetched
from subphora.services.inputs import InputFailure, InputFetcher

_LON_LAT = "EPSG:4326"
_WEB_MERCATOR = "EPSG:3857"
# What the other wells of an area are in the block; its public boreholes are there already.
_KNOWN = {
    KnownKind.PIEZOMETER: WellKind.PIEZOMETER,
    KnownKind.REGISTERED: WellKind.REGISTERED,
    KnownKind.OLD_WELL: WellKind.OLD_WELL,
}


@dataclass(frozen=True, slots=True)
class Constructions:
    found: tuple[BlockConstruction, ...]
    fetched: tuple[Fetched, ...]
    # Whether every tile was read and nothing was left out.
    complete: bool


def _inside(x: float, y: float, box: Bounds) -> bool:
    west, south, east, north = box
    return west <= x <= east and south <= y <= north


def _middle(geometry: Geometry) -> tuple[float, float]:
    west, south, east, north = geometry_bounds([geometry])
    return (west + east) / 2, (south + north) / 2


def _plan_size(geometry: Geometry) -> float:
    west, south, east, north = geometry_bounds([geometry])
    return (east - west) * (north - south)


def _polygons(geometry: Geometry) -> list[Geometry]:
    if geometry["type"] == "Polygon":
        return [geometry]
    return [{"type": "Polygon", "coordinates": c} for c in geometry["coordinates"]]


def read_tile(
    content: bytes, tile: tuple[int, int, int], settings: ConstructionSettings, crs: str
) -> list[tuple[ConstructionKind, Geometry]]:
    """The constructions of a tile, one polygon each, in ``crs``; raises VectorTileError."""
    return [
        (kind, polygon)
        for layer, classes in settings.layers.items()
        for name, kind in classes.items()
        for found in polygons_named(content, tile, layer, settings.class_field, name)
        for polygon in _polygons(transform_geometry(found, _WEB_MERCATOR, crs))
    ]


async def read_constructions(
    inputs: InputFetcher, settings: ConstructionSettings, box: Bounds, crs: str
) -> Constructions:
    """Those whose middle lies in ``box`` (in ``crs``), the largest first."""
    service = inputs.service(settings.service)
    zoom = settings.zoom

    async def one(x: int, y: int) -> tuple[list[tuple[ConstructionKind, Geometry]], Fetched] | None:
        url = service.base_url + settings.path.format(z=zoom, x=x, y=y)
        try:
            fetched = await inputs.fetch_or_empty(service, url, settings.empty_statuses)
            found = await asyncio.to_thread(read_tile, fetched.content, (zoom, x, y), settings, crs)
        except InputFailure, VectorTileError:
            return None
        await inputs.keep(service, fetched)
        return found, fetched

    tiles = tiles_covering(lon_lat_bounds(box, crs), zoom)
    answers = await asyncio.gather(*(one(x, y) for x, y in tiles))
    read = [a for a in answers if a is not None]
    found = [
        (kind, polygon)
        for outlines, _ in read
        for kind, polygon in outlines
        if _inside(*_middle(polygon), box)
    ]
    found.sort(key=lambda item: _plan_size(item[1]), reverse=True)
    return Constructions(
        found=tuple(
            BlockConstruction(
                kind=kind,
                rings=tuple(
                    tuple((round(x, 2), round(y, 2)) for x, y in ring)
                    for ring in polygon["coordinates"]
                ),
            )
            for kind, polygon in found[: settings.max_count]
        ),
        fetched=tuple(f for _, f in read),
        complete=len(read) == len(answers) and len(found) <= settings.max_count,
    )


def block_wells(
    known: KnownWater | None,
    own: Sequence[WellRecord],
    boreholes: Iterable[BlockBorehole],
    box: Bounds,
    crs: str,
    settings: Settings,
) -> tuple[BlockWell, ...]:
    """The owner's wells and the known ones inside ``box``, but those that are one of its
    public ``boreholes`` (an old well with a level is in the same inventory)."""
    same_m = settings.section.block.same_well_m
    drawn = [(b.x, b.y) for b in boreholes]
    wells: list[BlockWell] = []

    def add(
        kind: WellKind, lon: float, lat: float, depth_m: float | None, level_m: float | None
    ) -> None:
        x, y = transform_xy(lon, lat, _LON_LAT, crs)
        if _inside(x, y, box):
            wells.append(BlockWell(kind=kind, x=x, y=y, depth_m=depth_m or None, level_m=level_m))

    for record in own:
        well = record.well
        add(WellKind.OWN, well.longitude, well.latitude, well.depth_m, None)
    for place in () if known is None else known.places:
        kind = _KNOWN.get(place.kind)
        if kind is not None:
            add(kind, place.longitude, place.latitude, place.depth_m, place.level_m)
    return tuple(
        w
        for w in wells
        if w.kind is not WellKind.OLD_WELL
        or all(math.hypot(w.x - x, w.y - y) > same_m for x, y in drawn)
    )


__all__ = [
    "Constructions",
    "block_wells",
    "read_constructions",
    "read_tile",
]
