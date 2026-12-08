# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Evidence of past water (decision 0048): the places of IGN's Nomenclátor whose names speak
of water, read over a box for the national build and the detailed map alike.

The box is cut into tiles aligned on multiples of ``tile_deg`` degrees, so neighbouring
areas share cached answers. Per tile, a hits request counts the places the name filter
matches, then one GML answer must hold that many (the service counts rows, not places,
so a short answer is refused and asked again, never cached). A place is kept only where a
whole word of one of its names is a word looked for, and it is not a town, a road or an
administrative unit named after the water.
"""

import asyncio
import math
import re
from collections.abc import Sequence
from datetime import date

from subphora.config.national import PastWaterDataset
from subphora.domain.past_water import PastWaterPoint
from subphora.geo.grid import Bounds, transform_bounds
from subphora.services.fetching import Fetched
from subphora.services.inputs import InputFetcher
from subphora.sources.national import InputParseError
from subphora.sources.ngbe import NamedPlace, name_filter, parse_hits, parse_places, place_params

_LON_LAT = "EPSG:4326"


def degree_tiles(bounds: Bounds, tile_deg: float) -> list[Bounds]:
    """The tiles of ``tile_deg`` degrees, aligned on its multiples, that cover ``bounds``
    (west, south, east, north in degrees)."""
    west, south, east, north = bounds
    columns = range(math.floor(west / tile_deg), math.ceil(east / tile_deg))
    rows = range(math.floor(south / tile_deg), math.ceil(north / tile_deg))
    return [
        (c * tile_deg, r * tile_deg, (c + 1) * tile_deg, (r + 1) * tile_deg)
        for r in rows
        for c in columns
    ]


def word_pattern(dataset: PastWaterDataset) -> re.Pattern[str]:
    """A whole word that is one of the words, with one of the endings, case folded."""
    words = "|".join(sorted((re.escape(w) for w in dataset.words), key=len, reverse=True))
    # Longest first, so "es" is tried before "s" and before none ("").
    endings = "|".join(sorted((re.escape(e) for e in dataset.endings), key=len, reverse=True))
    return re.compile(rf"\b({words})(?:{endings})\b")


def _recorded(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def select_places(
    places: Sequence[NamedPlace], dataset: PastWaterDataset, bounds: Bounds | None = None
) -> list[PastWaterPoint]:
    """The places named for water, each once, inside ``bounds`` (degrees) when given."""
    pattern = word_pattern(dataset)
    excluded = set(dataset.exclude_types)
    kept: dict[str, PastWaterPoint] = {}
    for place in places:
        if place.id in kept or place.inspire_type in excluded:
            continue
        if bounds is not None:
            west, south, east, north = bounds
            if not (west <= place.longitude <= east and south <= place.latitude <= north):
                continue
        for name, source in zip(place.names, place.name_sources, strict=True):
            match = pattern.search(name.casefold())
            if match is None:
                continue
            kept[place.id] = PastWaterPoint(
                id=place.id,
                name=name,
                word=match.group(1),
                kind=place.local_type,
                name_source=source,
                longitude=place.longitude,
                latitude=place.latitude,
                recorded=_recorded(place.recorded),
            )
            break
    return list(kept.values())


async def read_past_water(
    inputs: InputFetcher, dataset: PastWaterDataset, bounds: Bounds, crs: str
) -> tuple[list[PastWaterPoint], list[Fetched]]:
    """The places named for water within ``bounds`` (in ``crs``); raises InputFailure."""
    service = inputs.service(dataset.service)
    lon_lat = transform_bounds(bounds, crs, _LON_LAT)

    async def tile(box: Bounds) -> tuple[list[NamedPlace], list[Fetched]]:
        filter_xml = name_filter(
            dataset.name_path, dataset.geometry_path, dataset.namespaces, dataset.words, box
        )
        count, counted = await inputs.get(
            service,
            service.base_url,
            place_params(dataset.type_name, filter_xml, hits=True, max_rows=dataset.max_rows),
            parse_hits,
        )
        if count == 0:
            return [], [counted]

        def complete(content: bytes) -> list[NamedPlace]:
            places = parse_places(content)
            if len(places) < count:
                # The row limit cut the answer: asked again, never cached as complete.
                raise InputParseError(f"{len(places)} of {count} places answered", transient=True)
            return places

        places, answered = await inputs.get(
            service,
            service.base_url,
            place_params(dataset.type_name, filter_xml, hits=False, max_rows=dataset.max_rows),
            complete,
        )
        return places, [counted, answered]

    tiles = await asyncio.gather(*(tile(box) for box in degree_tiles(lon_lat, dataset.tile_deg)))
    places = [place for found, _ in tiles for place in found]
    fetched = [answer for _, answers in tiles for answer in answers]
    return select_places(places, dataset, lon_lat), fetched


__all__ = ["degree_tiles", "read_past_water", "select_places", "word_pattern"]
