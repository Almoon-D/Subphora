# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The wells with a water right near an area, read from the basin authorities' public
registers (decision 0073). Reading them never fails a page: a register that does not answer
leaves ``complete`` false."""

import asyncio
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from subphora.config import Settings
from subphora.config.registers import DepthAroundSettings, WellRegister
from subphora.domain.provenance import Provenance
from subphora.domain.registered_wells import DepthAround, RegisteredWell, RegisteredWells
from subphora.geo.grid import Bounds, buffered, transform_bounds, transform_xy
from subphora.geo.raster import Geometry
from subphora.services.fetching import Fetched
from subphora.services.inputs import InputFailure, InputFetcher
from subphora.services.iryda import land_gap

_LON_LAT = "EPSG:4326"


def _positive(value: Any) -> float | None:
    """The registers write 0 for a blank."""
    if not isinstance(value, int | float) or not math.isfinite(value) or value <= 0:
        return None
    return float(value)


def _in_force(properties: dict[str, Any], register: WellRegister) -> bool:
    return all(properties.get(f) in values for f, values in register.require.items()) and not any(
        properties.get(f) in values for f, values in register.exclude.items()
    )


def _meets(box: Bounds, extent: Bounds) -> bool:
    west, south, east, north = box
    return west < extent[2] and east > extent[0] and south < extent[3] and north > extent[1]


def depth_around(
    wells: Sequence[RegisteredWell], settings: DepthAroundSettings
) -> DepthAround | None:
    """How deep the nearest of ``wells`` (nearest first) of known depth go."""
    depths = [w.depth_m for w in wells if w.depth_m is not None][: settings.nearest]
    if len(depths) < settings.min_wells:
        return None
    low, central, high = np.quantile(depths, [settings.low, 0.5, settings.high])
    return DepthAround(
        wells=len(depths),
        low_m=float(low),
        central_m=float(central),
        high_m=float(high),
        holds=settings.holds,
    )


@dataclass(frozen=True)
class RegisteredRead:
    """What the detailed map says of them, and the nearest ones, which it draws."""

    facts: RegisteredWells
    wells: tuple[RegisteredWell, ...]


class RegisteredWellReader:
    def __init__(self, inputs: InputFetcher, settings: Settings) -> None:
        self._inputs = inputs
        self._settings = settings.registers

    async def _read(
        self, register: WellRegister, box: Bounds, land: Sequence[Geometry], crs: str
    ) -> tuple[list[RegisteredWell], list[Fetched]]:
        """The register's wells in force near the land; raises InputFailure."""
        features, fetched = await self._inputs.wfs(
            register.service,
            register.type_name,
            register.crs,
            register.sort_field,
            register.page_size,
            box,
            crs,
            register.fields,
        )
        # A right with several uses repeats its well: one position is one well.
        places: dict[tuple[int, int], RegisteredWell] = {}
        believable = self._settings.depth
        for feature in features:
            properties: dict[str, Any] = feature.get("properties") or {}
            geometry = feature.get("geometry") or {}
            if geometry.get("type") != "Point" or not _in_force(properties, register):
                continue
            east, north = (float(v) for v in geometry["coordinates"][:2])
            distance_m = land_gap(*transform_xy(east, north, register.crs, crs), land)
            if distance_m > self._settings.searched_m:
                continue
            depth = _positive(properties.get(register.depth_field))
            if depth is not None and not believable.min_m <= depth <= believable.max_m:
                depth = None
            longitude, latitude = transform_xy(east, north, register.crs, _LON_LAT)
            well = RegisteredWell(
                longitude=longitude,
                latitude=latitude,
                distance_m=distance_m,
                depth_m=depth,
                volume_m3=_positive(properties.get(register.volume_field)),
            )
            known = places.get((round(east), round(north)))
            if known is None or (known.depth_m is None and depth is not None):
                places[round(east), round(north)] = well
        return list(places.values()), fetched

    async def near(self, land: Sequence[Geometry], bounds: Bounds, crs: str) -> RegisteredRead:
        """The wells near the ``land``, whose box in ``crs`` is ``bounds``."""
        box = buffered(bounds, self._settings.searched_m)
        in_degrees = transform_bounds(box, crs, _LON_LAT)
        registers = [r for r in self._settings.registers if _meets(in_degrees, r.extent)]
        answers = await asyncio.gather(
            *(self._read(r, box, land, crs) for r in registers), return_exceptions=True
        )
        wells: list[RegisteredWell] = []
        provenance: list[Provenance] = []
        complete = True
        for answer in answers:
            if isinstance(answer, InputFailure):
                complete = False
            elif isinstance(answer, BaseException):
                raise answer
            else:
                wells.extend(answer[0])
                sources = (f.provenance for f in answer[1])
                provenance.append(min(sources, key=lambda p: p.retrieved_at))
        wells.sort(key=lambda w: (w.distance_m, w.longitude, w.latitude))
        facts = RegisteredWells(
            searched_m=self._settings.searched_m,
            published=bool(registers),
            complete=complete,
            count=len(wells),
            depth=depth_around(wells, self._settings.depth),
            wells=tuple(wells[: self._settings.listed]),
            provenance=tuple(provenance),
        )
        return RegisteredRead(facts, tuple(wells[: self._settings.drawn]))


__all__ = ["RegisteredRead", "RegisteredWellReader", "depth_around"]
