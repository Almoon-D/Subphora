# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The soil profile at a SoilGrids cell and the available water over a stack of cells,
from SoilGrids' integers (decision 0047). Context only: nothing here feeds the index."""

import numpy as np
from numpy.typing import NDArray

from subphora.config.soil import (
    PROPERTIES,
    QUANTILES,
    Depth,
    ProfileSettings,
    Property,
    WaterSettings,
)
from subphora.domain.potential import InputSource
from subphora.domain.soil import (
    LayerWater,
    ProfileState,
    ProfileWater,
    Quantiles,
    SoilLayer,
    SoilProfile,
    SoilValues,
)
from subphora.geo.soil import SoilStack
from subphora.model.soil_water import LayerInputs, available_mm, layer_water

type Grid = NDArray[np.float32]
# The properties a layer needs for soil to be mapped there (organic carbon and stones can
# be 0 in a real soil).
_MAPPED: tuple[Property, ...] = ("clay", "sand", "silt", "bdod")


def _has_soil(profile: ProfileSettings, values: dict[str, float], depth: Depth) -> bool:
    return any(
        values[profile.coverage(p, depth, "central")] != profile.nodata_value for p in _MAPPED
    )


def _quantiles(
    profile: ProfileSettings, values: dict[str, float], prop: Property, depth: Depth
) -> Quantiles:
    divisor = profile.properties[prop].divisor
    low, central, high = (
        values[profile.coverage(prop, depth, which)] / divisor for which in QUANTILES
    )
    return Quantiles(low=low, central=central, high=high)


def _triple(q: Quantiles) -> tuple[float, float, float]:
    return (q.low, q.central, q.high)


def profile_at_cell(
    profile: ProfileSettings,
    water: WaterSettings,
    values: dict[str, float],
    point: tuple[float, float],
    cell: tuple[float, float],
    source: InputSource,
) -> SoilProfile:
    """The profile from a cell's integers by coverage name (``point`` and ``cell``: the
    point asked and the cell's centre, in degrees)."""
    layers: list[SoilLayer] = []
    for depth in profile.depths:
        if not _has_soil(profile, values, depth):
            layers.append(
                SoilLayer(top_cm=depth.top_cm, bottom_cm=depth.bottom_cm, values=None, water=None)
            )
            continue
        props = {p: _quantiles(profile, values, p, depth) for p in PROPERTIES}
        result = layer_water(
            water,
            LayerInputs(
                sand=_triple(props["sand"]),
                clay=_triple(props["clay"]),
                carbon=_triple(props["soc"]),
                bulk_density=_triple(props["bdod"]),
                stones=_triple(props["cfvo"]),
            ),
            depth.thickness_mm,
        )
        layers.append(
            SoilLayer(
                top_cm=depth.top_cm,
                bottom_cm=depth.bottom_cm,
                values=SoilValues(**props),
                water=LayerWater(
                    mm=result.mm,
                    low_mm=result.low_mm,
                    high_mm=result.high_mm,
                    density_limited=result.density_limited,
                    outside_range=result.outside_range,
                ),
            )
        )
    waters = [layer.water for layer in layers]
    with_soil = sum(w is not None for w in waters)
    state = (
        ProfileState.COMPLETE
        if with_soil == len(layers)
        else ProfileState.NO_SOIL
        if with_soil == 0
        else ProfileState.PARTIAL
    )
    total = None
    if state is ProfileState.COMPLETE:
        present = [w for w in waters if w is not None]
        total = ProfileWater(
            mm=sum(w.mm for w in present),
            low_mm=sum(w.low_mm for w in present),
            high_mm=sum(w.high_mm for w in present),
            top_cm=0,
            bottom_cm=profile.bottom_cm,
        )
    return SoilProfile(
        longitude=point[0],
        latitude=point[1],
        cell_longitude=cell[0],
        cell_latitude=cell[1],
        cell_m=profile.cell_m,
        state=state,
        layers=tuple(layers),
        water=total,
        units={p: profile.properties[p].unit for p in PROPERTIES},
        source=source,
        method=water.source,
    )


def cell_values(stack: SoilStack, row: int, column: int) -> dict[str, float]:
    return {name: float(band[row, column]) for name, band in stack.bands.items()}


def water_grid(profile: ProfileSettings, water: WaterSettings, stack: SoilStack) -> Grid:
    """The profile's available water (mm) at every cell of the stack, from the medians;
    NaN where a layer has no soil mapped (its total would be a guess)."""
    total = np.zeros(stack.shape, dtype=np.float64)
    mapped = np.ones(stack.shape, dtype=bool)

    def central(prop: Property, depth: Depth) -> NDArray[np.float64]:
        band = stack.bands[profile.coverage(prop, depth, "central")]
        return np.asarray(band, dtype=np.float64) / profile.properties[prop].divisor

    for depth in profile.depths:
        mapped &= np.any(
            [
                stack.bands[profile.coverage(p, depth, "central")] != profile.nodata_value
                for p in _MAPPED
            ],
            axis=0,
        )
        layer, _ = available_mm(
            water,
            central("sand", depth),
            central("clay", depth),
            central("soc", depth),
            central("bdod", depth),
            central("cfvo", depth),
            depth.thickness_mm,
        )
        total += np.nan_to_num(layer)
    return np.where(mapped, total, np.nan).astype(np.float32)


__all__ = ["cell_values", "profile_at_cell", "water_grid"]
