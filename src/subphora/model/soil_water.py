# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The water a soil holds for plants, from its texture, organic matter, bulk density and
stones: the equations of Saxton and Rawls (2006), with their coefficients in
``config/defaults/soil.yaml`` (decision 0047).

- Field capacity (33 kPa) and wilting point (1500 kPa) from sand, clay and organic matter
  (equations 1-2); saturation from them (3, 5); the normal density (6).
- The measured bulk density moves field capacity (7-9): the density factor is the measured
  density over the normal one, held inside the paper's range, and says when it was held.
- Stones hold no water: the fine earth's available water is scaled by the share of the
  volume that is not coarse fragments (SoilGrids gives that share as a volume).
- A range from SoilGrids' 5 % and 95 % quantiles: the available water at every
  combination of the inputs' low, central and high values (sand and clay that add to more
  than the whole left out), lowest and highest. It bounds what the quantiles allow, layer
  by layer; it is not a probability interval, and it is labelled so.
"""

from dataclasses import dataclass
from itertools import product

import numpy as np
from numpy.typing import NDArray

from subphora.config.soil import Equation, WaterSettings

type Values = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class WaterContent:
    """Volumetric water contents of the fine earth (fractions), and the flags."""

    wilting_point: Values
    field_capacity: Values
    saturation: Values
    # Field capacity less wilting point, in the fine earth, never below 0.
    available: Values
    # The measured density lay outside the paper's density factors and was held at one.
    density_limited: NDArray[np.bool_]
    # Clay or organic matter beyond the soils the equations were fitted on.
    outside_range: NDArray[np.bool_]


def _solve(equation: Equation, sand: Values, clay: Values, om: Values) -> Values:
    e = equation.estimate
    t = (
        e.sand * sand
        + e.clay * clay
        + e.om * om
        + e.sand_om * sand * om
        + e.clay_om * clay * om
        + e.sand_clay * sand * clay
        + e.constant
    )
    c = equation.correction
    return np.asarray(t + (c.t2 * t * t + c.t * t + c.constant), dtype=np.float64)


def organic_matter_pct(settings: WaterSettings, carbon_g_kg: Values) -> Values:
    """Organic matter (% by weight) from organic carbon (g/kg)."""
    return np.asarray(carbon_g_kg, dtype=np.float64) / 10.0 * settings.organic_matter_per_carbon


def water_content(
    settings: WaterSettings,
    sand: Values,
    clay: Values,
    om_pct: Values,
    bulk_density: Values | None = None,
) -> WaterContent:
    """The contents at the given sand and clay (fractions), organic matter (%) and, when
    known, bulk density of the fine earth (g/cm³)."""
    sand = np.asarray(sand, dtype=np.float64)
    clay = np.asarray(clay, dtype=np.float64)
    om = np.asarray(om_pct, dtype=np.float64)
    wilting = _solve(settings.wilting_point, sand, clay, om)
    field = _solve(settings.field_capacity, sand, clay, om)
    excess = _solve(settings.saturation_excess, sand, clay, om)
    saturation = field + excess + settings.saturation.sand * sand + settings.saturation.constant
    limited = np.zeros(np.shape(field), dtype=bool)
    if bulk_density is not None:
        density = settings.particle_density
        normal = (1.0 - saturation) * density
        factor = np.asarray(bulk_density, dtype=np.float64) / normal
        low, high = settings.density_factor
        limited = (factor < low) | (factor > high)
        dense = normal * np.clip(factor, low, high)
        dense_saturation = 1.0 - dense / density
        field = field - settings.density_share * (saturation - dense_saturation)
        saturation = dense_saturation
    outside = (clay > settings.max_clay) | (om > settings.max_organic_matter_pct)
    return WaterContent(
        wilting_point=wilting,
        field_capacity=field,
        saturation=saturation,
        available=np.maximum(field - wilting, 0.0),
        density_limited=np.asarray(limited, dtype=bool),
        outside_range=np.asarray(outside, dtype=bool),
    )


@dataclass(frozen=True, slots=True)
class LayerInputs:
    """One layer's SoilGrids values (low, central, high), in the profile's units: sand and
    clay in %, organic carbon in g/kg, bulk density in kg/dm³, coarse fragments in vol %."""

    sand: tuple[float, float, float]
    clay: tuple[float, float, float]
    carbon: tuple[float, float, float]
    bulk_density: tuple[float, float, float]
    stones: tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class LayerWater:
    """A layer's available water in mm: from its central inputs, and the range."""

    mm: float
    low_mm: float
    high_mm: float
    density_limited: bool
    outside_range: bool


def available_mm(
    settings: WaterSettings,
    sand_pct: Values,
    clay_pct: Values,
    carbon_g_kg: Values,
    bulk_density: Values,
    stones_pct: Values,
    thickness_mm: float,
) -> tuple[Values, WaterContent]:
    """The available water of a layer of ``thickness_mm``, in mm, and its contents."""
    content = water_content(
        settings,
        np.asarray(sand_pct, dtype=np.float64) / 100.0,
        np.asarray(clay_pct, dtype=np.float64) / 100.0,
        organic_matter_pct(settings, carbon_g_kg),
        bulk_density,
    )
    fine = 1.0 - np.clip(np.asarray(stones_pct, dtype=np.float64) / 100.0, 0.0, 1.0)
    return content.available * fine * thickness_mm, content


def layer_water(settings: WaterSettings, inputs: LayerInputs, thickness_mm: float) -> LayerWater:
    """A layer's available water from its central values, and its range over every
    combination of its inputs' quantiles."""
    combinations = np.array(list(product(range(3), repeat=5)))
    sand = np.array(inputs.sand)[combinations[:, 0]]
    clay = np.array(inputs.clay)[combinations[:, 1]]
    feasible = sand + clay <= 100.0
    values, _ = available_mm(
        settings,
        sand[feasible],
        clay[feasible],
        np.array(inputs.carbon)[combinations[feasible, 2]],
        np.array(inputs.bulk_density)[combinations[feasible, 3]],
        np.array(inputs.stones)[combinations[feasible, 4]],
        thickness_mm,
    )
    central, content = available_mm(
        settings,
        np.array([inputs.sand[1]]),
        np.array([inputs.clay[1]]),
        np.array([inputs.carbon[1]]),
        np.array([inputs.bulk_density[1]]),
        np.array([inputs.stones[1]]),
        thickness_mm,
    )
    mm = float(central[0])
    return LayerWater(
        mm=mm,
        low_mm=min(mm, float(values.min())) if values.size else mm,
        high_mm=max(mm, float(values.max())) if values.size else mm,
        density_limited=bool(content.density_limited[0]),
        outside_range=bool(content.outside_range[0]),
    )


__all__ = [
    "LayerInputs",
    "LayerWater",
    "WaterContent",
    "available_mm",
    "layer_water",
    "organic_matter_pct",
    "water_content",
]
