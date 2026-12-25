# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The spots of an area compared with each other, from its inputs to what the API answers
(decision 0060). CPU work for the detailed map's worker process, and the answer at one cell.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from subphora.config.comparison import ComparisonSettings, GroundTested
from subphora.config.materials import MaterialsSettings
from subphora.config.section import LithologyDataset
from subphora.domain.comparison import (
    AreaComparison,
    GroundComparison,
    GroundState,
    GroundTest,
    GroundUnit,
    SpotComparison,
    WaterComparison,
    WaterState,
    Zone,
)
from subphora.domain.potential import InputSource, Variable
from subphora.domain.views import AreaChance, Chance
from subphora.geo.grid import GridWindow, transform_xy
from subphora.geo.raster import FloatGrid
from subphora.model.comparison import Comparison, ZoneCells, compare_spots, smoothed, zone_shades
from subphora.model.evaluate import Category
from subphora.model.materials import materials_in, repaired, water_class
from subphora.services.national_compute import categorical
from subphora.store.national import RegionManifest, read_cell

_LON_LAT = "EPSG:4326"


@dataclass(frozen=True, slots=True)
class ComparisonInputs:
    """What the comparison reads: the geological map's polygons in the window's CRS, or why
    they were not read, and where each input came from."""

    lithology: list[dict[str, Any]] | None
    failure: str | None
    ground_source: InputSource | None
    terrain_source: InputSource


@dataclass(frozen=True, slots=True)
class ComparedArea:
    answer: AreaComparison
    grids: dict[Variable, FloatGrid]
    # The geological map's units, a category each (``GROUND_UNIT``'s codes).
    units: list[Category]
    # How easily each unit gives water (materials.yaml), in the units' order.
    classes: list[float | None]


def unit_grid(
    window: GridWindow, features: Sequence[dict[str, Any]], dataset: LithologyDataset
) -> tuple[FloatGrid, list[Category]]:
    """The geological map's units burnt as codes, one per text."""

    def key(properties: dict[str, Any]) -> tuple[str, str] | None:
        text = " ".join(repaired(str(properties.get(dataset.label_field) or "")).split())
        return (text, text) if text else None

    return categorical(window, features, key, lambda _c: 0, window.crs)


def compare_area(
    window: GridWindow,
    ground_m: FloatGrid,
    body_codes: FloatGrid,
    area: tuple[slice, slice],
    inside: NDArray[np.bool_],
    inputs: ComparisonInputs,
    dataset: LithologyDataset,
    materials: MaterialsSettings,
    settings: ComparisonSettings,
) -> ComparedArea:
    """``ground_m`` and ``body_codes`` cover the whole window; ``area`` is the area's part of
    it and ``inside`` its cells there."""
    codes, units = unit_grid(window, inputs.lithology or [], dataset)
    codes = np.where(inside & (codes[area] >= 0), codes[area], np.nan).astype(np.float32)
    classes = [water_class(unit.label, materials) for unit in units]
    height = smoothed(ground_m, window.cell_m, settings.water.smooth_half_m)[area]
    found = compare_spots(height, codes, classes, inside, settings)
    cell_m2 = window.cell_m**2
    bodies = np.unique(np.nan_to_num(body_codes[area][inside], nan=-1.0))
    answer = AreaComparison(
        zones=tuple(
            _zone(rank, zone, found, codes, units, cell_m2)
            for rank, zone in enumerate(found.zones, start=1)
        ),
        ground=_ground(inputs, found, codes, units, classes, materials, cell_m2, settings),
        water=WaterComparison(
            state=WaterState.FLAT if found.step_m is None else WaterState.DIFFERS,
            relief_m=found.relief_m,
            metres_per_metre=settings.water.metres_per_metre,
            agreement=None if found.step_m is None else settings.water.share_at(found.step_m),
            measured_here=len(bodies) == 1 and bodies[0] >= 0,
            source=inputs.terrain_source,
        ),
        not_compared_m2=float(found.left_out.sum()) * cell_m2,
    )
    return ComparedArea(
        answer=answer,
        grids={
            Variable.SPOT_RATING: found.rating,
            Variable.ABOVE_LOWEST_M: found.above_m,
            Variable.GROUND_UNIT: codes,
        },
        units=units,
        classes=classes,
    )


def _texts(
    cells: NDArray[np.bool_], codes: FloatGrid, units: Sequence[Category]
) -> tuple[str, ...]:
    """The texts of the units in some cells, the one with most cells first."""
    held = codes[cells]
    found, counts = np.unique(held[~np.isnan(held)].astype(np.int64), return_counts=True)
    order = sorted(zip(counts.tolist(), found.tolist(), strict=True), key=lambda c: (-c[0], c[1]))
    return tuple(units[code].label for _, code in order)


def _zone(
    rank: int,
    zone: ZoneCells,
    found: Comparison,
    codes: FloatGrid,
    units: Sequence[Category],
    cell_m2: float,
) -> Zone:
    above = found.above_m[zone.cells]
    told = zone.relief_m is not None
    return Zone(
        rank=rank,
        area_m2=float(zone.cells.sum()) * cell_m2,
        ground_group=zone.group + 1,
        ground=_texts(zone.cells, codes, units),
        above_low_m=float(above.min()) if told else None,
        above_high_m=float(above.max()) if told else None,
        ground_relief_m=zone.relief_m,
    )


def _test(result: GroundTested) -> GroundTest:
    return GroundTest(
        pairs=result.pairs,
        within_m=result.within_m,
        right=result.right,
        low=result.low,
        high=result.high,
    )


def _ground(
    inputs: ComparisonInputs,
    found: Comparison,
    codes: FloatGrid,
    units: Sequence[Category],
    classes: Sequence[float | None],
    materials: MaterialsSettings,
    cell_m2: float,
    settings: ComparisonSettings,
) -> GroundComparison:
    if inputs.lithology is None:
        return GroundComparison(state=GroundState.UNAVAILABLE, detail=inputs.failure)
    listed = []
    for code, (unit, value, group) in enumerate(zip(units, classes, found.groups, strict=True)):
        cells = int((codes == code).sum())
        if cells:
            listed.append(
                GroundUnit(
                    text=unit.label,
                    materials=tuple(m.id for m in materials_in(unit.label, materials)),
                    water_class=value,
                    group=None if group is None else group + 1,
                    area_m2=cells * cell_m2,
                )
            )
    if found.ground_differs:
        state = GroundState.DIFFERS
    elif any(u.water_class is not None for u in listed):
        state = GroundState.ALIKE
    else:
        state = GroundState.UNKNOWN
    return GroundComparison(
        state=state,
        tested=_test(settings.ground.tested) if found.ground_differs else None,
        found=_test(settings.ground.found) if found.ground_differs else None,
        units=tuple(sorted(listed, key=lambda u: -u.area_m2)),
        source=inputs.ground_source,
    )


def drawn_shades(
    answer: AreaComparison, rating: FloatGrid, above_m: FloatGrid, line_share: float
) -> FloatGrid:
    """What the comparison's layer draws (``zone_shades``), from the values kept."""
    count = len(answer.zones)
    place = np.round((1.0 - rating) * (count - 1))
    return zone_shades(
        np.where(np.isnan(place), -1, place).astype(np.int64),
        [zone.ground_group - 1 for zone in answer.zones],
        [zone.ground_relief_m for zone in answer.zones],
        above_m,
        line_share,
    )


def spot_at(
    answer: AreaComparison, ground: str | None, rating: float, above_m: float
) -> SpotComparison:
    """What the comparison says at a cell, from the values kept there."""
    count = len(answer.zones)
    return SpotComparison(
        zone=None if math.isnan(rating) else round((1.0 - rating) * (count - 1)) + 1,
        zones=count,
        ground=ground,
        above_m=None if math.isnan(above_m) else above_m,
    )


def _cell_values(
    root: Path, manifest: RegionManifest, lon: float, lat: float
) -> dict[Variable, float] | None:
    """The values kept at a point of a finished map; None outside its grid. Blocks."""
    window = GridWindow(
        crs=manifest.crs,
        cell_m=manifest.cell_m,
        west=manifest.west,
        north=manifest.north,
        width=manifest.width,
        height=manifest.height,
    )
    cell = window.cell_of(*transform_xy(lon, lat, _LON_LAT, manifest.crs))
    return None if cell is None else read_cell(root, manifest, *cell)


def chance_at(
    root: Path, manifest: RegionManifest, answer: AreaChance, lon: float, lat: float
) -> Chance | None:
    """The chance of water told at a point of a finished map (decision 0070); None where the
    ground is not told, and outside the grid. Blocks."""
    values = _cell_values(root, manifest, lon, lat)
    share = math.nan if values is None else values[Variable.WATER_CHANCE]
    if math.isnan(share):
        return None
    # The grid keeps the share of the cell's kind of ground, in less precision.
    return min((part.chance for part in answer.parts), key=lambda c: abs(c.share - share))


def compared_at(
    root: Path, manifest: RegionManifest, answer: AreaComparison, lon: float, lat: float
) -> SpotComparison | None:
    """The comparison at a point of a finished map; None outside its grid. Blocks."""
    values = _cell_values(root, manifest, lon, lat)
    if values is None:
        return None
    code = values[Variable.GROUND_UNIT]
    units = manifest.categories[Variable.GROUND_UNIT]
    return spot_at(
        answer,
        None if math.isnan(code) else units[int(code)].label,
        values[Variable.SPOT_RATING],
        values[Variable.ABOVE_LOWEST_M],
    )
