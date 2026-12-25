# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The places around an area where someone has seen whether there is water below (decision
0070): piezometers, the inventory's old wells with a dated level, and the State's old
boreholes whose sheet tells what they found; and the wells with a water right (decision 0073),
of which nobody tells what was seen. Everything was already read by others; nothing is asked
again here.
"""

from collections.abc import Sequence

from subphora.config import Settings
from subphora.domain.old_boreholes import Outcome
from subphora.domain.old_wells import OldWellLevels
from subphora.domain.registered_wells import RegisteredWell
from subphora.domain.views import KnownKind, KnownPlace, KnownWater
from subphora.geo.grid import transform_xy
from subphora.geo.raster import Geometry
from subphora.model.depth import PiezometerPoint
from subphora.services.iryda import IrydaRead, best_test, land_gap, outcome

_LON_LAT = "EPSG:4326"


def known_water(
    piezometers: Sequence[PiezometerPoint],
    old_wells: OldWellLevels | None,
    iryda: IrydaRead,
    registered: Sequence[RegisteredWell],
    land: Sequence[Geometry],
    crs: str,
    settings: Settings,
) -> KnownWater:
    """Those within ``views.known.within_m`` of ``land``, everything in ``crs``."""
    known = settings.views.known
    places: list[KnownPlace] = []

    def add(kind: KnownKind, x: float, y: float, position_m: float, **told: object) -> None:
        distance_m = land_gap(x, y, land)
        if distance_m <= known.within_m:
            lon, lat = transform_xy(x, y, crs, _LON_LAT)
            places.append(
                KnownPlace.model_validate(
                    {
                        "kind": kind,
                        "longitude": lon,
                        "latitude": lat,
                        "distance_m": distance_m,
                        "position_m": position_m,
                        **told,
                    }
                )
            )

    for right in registered:
        x, y = transform_xy(right.longitude, right.latitude, _LON_LAT, crs)
        add(
            KnownKind.REGISTERED,
            x,
            y,
            known.position_m.registered,
            water=None,
            depth_m=right.depth_m,
        )

    for p in piezometers:
        add(
            KnownKind.PIEZOMETER,
            p.x,
            p.y,
            known.position_m.piezometer,
            water=True,
            level_m=None if p.ground_m is None else p.ground_m - p.level_m,
        )
    for well in () if old_wells is None else old_wells.wells:
        add(
            KnownKind.OLD_WELL,
            well.x,
            well.y,
            known.position_m.old_well,
            water=True,
            year=well.year,
            level_m=well.depth_m,
        )
    for borehole in iryda.boreholes:
        point = borehole.point
        sheet = iryda.sheets.get(point.id or "")
        if sheet is None:
            continue
        became = outcome(sheet, point.depth_m, settings.composition.iryda.outcome)
        if became is Outcome.UNCLEAR:
            continue
        test = best_test(sheet, point.depth_m)
        add(
            KnownKind.BOREHOLE,
            point.x,
            point.y,
            known.position_m.borehole,
            water=became is Outcome.FOUND,
            year=borehole.year,
            level_m=sheet.level_m,
            flow_l_s=None if test is None else test.flow_l_s,
            depth_m=point.depth_m,
        )
    return KnownWater(
        within_m=known.within_m,
        places=tuple(sorted(places, key=lambda p: (p.distance_m, p.kind, p.longitude))),
    )


__all__ = ["known_water"]
