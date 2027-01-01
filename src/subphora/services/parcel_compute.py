# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The CPU work of an area's detailed map, run in a worker process: its grids from the
downloaded inputs, scored by the model, its candidates and means, and its map images.

The job carries everything it needs (settings, downloaded bytes and features, paths) and
returns the finished analysis, so it pickles to a worker and back. Nothing here touches
the network. The grids are computed over the area's window (area plus buffer), then kept
only inside the area: what lies in the buffer is there for flow and distances, not
scored, explained or drawn.

The skill of each domain comes from the national map's validation (the area is far too
small to validate on its own); each candidate gets its depth to water from the imported
piezometers of its own groundwater body, and the drilling cost of that depth. The
late-summer vegetation anomaly is read only where that validation admitted it in a domain
of the area: elsewhere no dataset is read and the criterion is not part of the model.

Beside the index, as context only (decision 0047): the soil's available water from
SoilGrids' stack, kept on its own 250 m cells (each 5 m cell takes the SoilGrids cell it
lies in, never an interpolation); the surface-water occurrence; the soil profile at the
area's centre; and the terrain of the whole window, for the 3D view.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import takewhile
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from subphora.config.comparison import ComparisonSettings, ZoneLayer
from subphora.config.depth import DrillingSettings, PiezometrySettings
from subphora.config.legal import Texts as LegalTexts
from subphora.config.materials import MaterialsSettings
from subphora.config.model import Criterion, ModelSettings
from subphora.config.national import NationalSettings, VegetationDataset
from subphora.config.parcel import CandidateSettings, ParcelSettings
from subphora.config.rain_memory import RainMemorySettings
from subphora.config.recharge import RechargeSettings
from subphora.config.section import LithologyDataset
from subphora.config.soil import SoilSettings
from subphora.config.views import DrawnLayer, ViewsSettings
from subphora.domain.comparison import AreaComparison
from subphora.domain.depth import LevelsSource
from subphora.domain.layers import LayerDetail
from subphora.domain.legal import LegalState, LegalStatus
from subphora.domain.old_boreholes import OldBoreholes
from subphora.domain.old_wells import OldWellLevels
from subphora.domain.parcel_map import (
    AreaAnalysis,
    AreaSummary,
    Candidate,
    CandidateTie,
    ContextLayer,
    ContextState,
    CriterionSummary,
    NoCandidates,
    Site,
    SiteDistance,
)
from subphora.domain.parcels import LocalPoint
from subphora.domain.past_water import PastWater, PastWaterPoint
from subphora.domain.potential import (
    AUXILIARY,
    CATEGORICAL,
    RESULTS,
    InputSource,
    MissingInput,
    MissingReason,
    Variable,
)
from subphora.domain.registered_wells import RegisteredWells
from subphora.domain.soil import SoilProfile
from subphora.domain.validation import MEASURED, NO_BODY, DomainValidation
from subphora.domain.views import KnownWater
from subphora.geo.grid import (
    GridWindow,
    geometry_bounds,
    lon_lat_bounds,
    transform_points,
    transform_xy,
)
from subphora.geo.raster import (
    FloatGrid,
    Geometry,
    Resampling,
    burn,
    distance_to_points,
    line_density,
    nearest_value,
    warp_into,
)
from subphora.geo.render import overlay_image
from subphora.geo.soil import SoilStack, cell_centre, cell_of, mosaic, write_stack
from subphora.geo.terrain import derive
from subphora.geo.vegetation import anomaly
from subphora.model import (
    Category,
    DepthGrid,
    Evaluation,
    InputGrids,
    PiezometerPoint,
    Quality,
    area_means,
    cautious_index,
    confidence_of,
    dataset_quality,
    depth_at,
    depth_grid,
    drilling_cost,
    evaluate,
    explain_cell,
    select_candidates,
    tied_cells,
)
from subphora.model.drought import drought_outlook
from subphora.model.soil_profile import cell_values, profile_at_cell, water_grid
from subphora.model.trend import depth_scenario
from subphora.model.views import area_chance, depth_range
from subphora.services.comparison import ComparisonInputs, compare_area, drawn_shades, spot_at
from subphora.services.national_compute import (
    body_grid,
    groundwater_grid,
    permeability_grid,
    warped,
    water_point_positions,
)
from subphora.services.recharge import recharge_of
from subphora.services.validation import (
    admitted_grids,
    domain_codes,
    domain_keys,
    domain_validations,
    skill_grid,
)
from subphora.store.national import Category as StoredCategory
from subphora.store.national import CriterionQuality, RegionManifest, write_region
from subphora.store.parcels import (
    soil_path,
    write_analysis,
    write_dem,
    write_depth,
    write_image,
    write_old_wells,
    write_outline,
    write_past_water,
)

_LON_LAT = "EPSG:4326"
_INSIDE = 1.0
# The context datasets' keys among the job's sources and failures.
SOIL_PROFILE = "soil_profile"
SURFACE_WATER = "surface_water"
PAST_WATER = "past_water"
# The geological map the comparison of spots reads (decision 0060), likewise.
LITHOLOGY = "lithology"

# The dataset each input variable is read from on the detailed map.
PARCEL_VARIABLE_DATASET: dict[Variable, str] = {
    Variable.PERMEABILITY_CLASS: "permeability",
    Variable.ELEVATION_M: "terrain",
    Variable.SLOPE_DEG: "terrain",
    Variable.TWI: "terrain",
    Variable.DRAINAGE_DISTANCE_M: "terrain",
    Variable.CLAY_PCT: "soil",
    Variable.GROUNDWATER_STATUS: "groundwater_bodies",
    Variable.WATER_POINT_DISTANCE_M: "water_points",
    Variable.LINEAMENT_DENSITY: "faults",
    Variable.BEDDING_DIP_DEG: "bedding",
    Variable.VEGETATION_ANOMALY: "vegetation",
    Variable.PAST_WATER_DISTANCE_M: PAST_WATER,
}


@dataclass(frozen=True, slots=True)
class ParcelInputs:
    """An area's downloaded inputs, as their services answered them: features in the
    window's CRS (groundwater bodies in their dataset's ``srs``), rasters as GeoTIFFs."""

    permeability: list[dict[str, Any]]
    terrain: list[bytes]
    soil: list[bytes]
    groundwater_bodies: list[dict[str, Any]]
    water_points: list[dict[str, Any]]
    faults: list[dict[str, Any]]
    bedding: list[dict[str, Any]]
    # The late-summer composites around the area (GeoTIFFs) and the share of each cell of
    # the window in irrigated enclosures; None when no domain of the area admitted it.
    vegetation: list[bytes] | None = None
    irrigated_share: FloatGrid | None = None
    # SoilGrids' windows by coverage name, and the surface-water occurrence (GeoTIFF);
    # None when they could not be read (the reason is in the spec's context_failures).
    soil_profile: dict[str, list[bytes]] | None = None
    surface_water: bytes | None = None
    # The places named for water around the area (decision 0048); None when not read.
    past_water: list[PastWaterPoint] | None = None
    # The geological map's units over the area; None when not read.
    lithology: list[dict[str, Any]] | None = None


@dataclass(frozen=True, slots=True)
class ParcelJobSpec:
    root: Path
    area_id: str
    label: str | None
    # The area's outline in the window's CRS (a point's disc), and its size.
    area: list[Geometry]
    area_m2: float
    window: GridWindow
    built_at: datetime
    parcel: ParcelSettings
    national: NationalSettings
    model: ModelSettings
    piezometry: PiezometrySettings
    rain_memory: RainMemorySettings
    drilling: DrillingSettings
    legal: LegalTexts
    metres_per_scale_unit: float
    # Per dataset (PARCEL_VARIABLE_DATASET's values): where and when it was read.
    sources: dict[str, InputSource]
    inputs: ParcelInputs
    # The national map's validation per domain (body code, or the outside) near the area.
    validations: dict[str, DomainValidation]
    # The imported piezometers near the area, in the window's CRS, and the sources of
    # their levels by service (None when no levels were imported).
    piezometers: list[PiezometerPoint]
    levels: dict[str, LevelsSource] | None
    # The inventory's old wells near the area, where no piezometer is (decision 0064).
    old_wells: OldWellLevels | None
    # The nearest of IRYDA's boreholes, as facts for the page (decision 0068).
    old_boreholes: OldBoreholes
    # The wells with a water right around it, as facts too (decision 0073).
    registered_wells: RegisteredWells
    # The places around where water was seen, or not found (decision 0070).
    known_water: KnownWater
    soil: SoilSettings
    # The comparison of the area's spots, the materials it reads in the geological map's
    # texts, and that map.
    comparison: ComparisonSettings
    materials: MaterialsSettings
    lithology: LithologyDataset
    # The views on one scale for every area.
    views: ViewsSettings
    # The rain that soaks down under the area, its source and the folder of its files.
    recharge: RechargeSettings
    recharge_source: InputSource
    config_dir: Path
    # Per context dataset not read (SOIL_PROFILE, SURFACE_WATER, PAST_WATER, LITHOLOGY): why.
    context_failures: dict[str, str]


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def line_vertices(geometry: Any) -> list[list[tuple[float, float]]]:
    """The vertex lists of a GeoJSON LineString or MultiLineString; none otherwise."""
    if not isinstance(geometry, dict):
        return []
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list):
        return []
    parts = {"LineString": [coordinates], "MultiLineString": coordinates}.get(
        str(geometry.get("type")), []
    )
    return [
        [(float(p[0]), float(p[1])) for p in part if isinstance(p, list) and len(p) >= 2]
        for part in parts
        if isinstance(part, list)
    ]


def fault_lines(spec: ParcelJobSpec) -> list[list[tuple[float, float]]]:
    faults = spec.parcel.faults
    lines = []
    for feature in spec.inputs.faults:
        kind = _text((feature.get("properties") or {}).get(faults.type_field))
        if faults.is_fault(kind):
            lines.extend(line_vertices(feature.get("geometry")))
    return lines


def bedding_dips(spec: ParcelJobSpec) -> tuple[list[tuple[float, float]], list[float]]:
    """The bedding measurements' positions (the middle of each symbol's line) and dips;
    a measurement without a dip is left out."""
    bedding = spec.parcel.bedding
    kinds = set(bedding.kinds)
    positions: list[tuple[float, float]] = []
    dips: list[float] = []
    for feature in spec.inputs.bedding:
        properties = feature.get("properties") or {}
        dip = properties.get(bedding.dip_field)
        if _text(properties.get(bedding.kind_field)) not in kinds or not isinstance(
            dip, int | float
        ):
            continue
        for line in line_vertices(feature.get("geometry"))[:1]:
            if line:
                (x0, y0), (x1, y1) = line[0], line[-1]
                positions.append(((x0 + x1) / 2, (y0 + y1) / 2))
                dips.append(float(dip))
    return positions, dips


def read_datasets(spec: ParcelJobSpec) -> dict[Variable, str]:
    """The dataset of each input variable read for this area (every one but those left
    out, such as a vegetation anomaly no domain of the area admitted)."""
    return {v: d for v, d in PARCEL_VARIABLE_DATASET.items() if d in spec.sources}


def _details(spec: ParcelJobSpec) -> dict[str, tuple[LayerDetail, str]]:
    """Per dataset: its stated detail and ageing profile."""
    national = spec.national.datasets
    parcel = spec.parcel
    vegetation = spec.sources.get("vegetation")
    return {
        # Its edition is the last summer composited, stated with the source.
        "vegetation": (
            national.vegetation.detail if vegetation is None else vegetation.detail,
            national.vegetation.ageing,
        ),
        "permeability": (national.permeability.detail, national.permeability.ageing),
        "terrain": (parcel.terrain.detail, parcel.terrain.ageing),
        "soil": (national.soil.detail, national.soil.ageing),
        "groundwater_bodies": (
            national.groundwater_bodies.detail,
            national.groundwater_bodies.ageing,
        ),
        "water_points": (national.water_points.detail, national.water_points.ageing),
        PAST_WATER: (national.past_water.detail, national.past_water.ageing),
        "faults": (parcel.faults.detail, parcel.faults.ageing),
        "bedding": (parcel.bedding.detail, parcel.bedding.ageing),
    }


def _quality(spec: ParcelJobSpec) -> dict[str, Quality]:
    settings = spec.model.confidence
    details = _details(spec)
    datasets = read_datasets(spec)
    result = {}
    for criterion in spec.model.criteria:
        if criterion.variable not in datasets:
            continue
        detail, ageing = details[datasets[criterion.variable]]
        result[criterion.id] = dataset_quality(
            detail,
            spec.window.cell_m,
            spec.metres_per_scale_unit,
            spec.built_at.year,
            settings.ageing[ageing],
            settings.unknown_value,
        )
    return result


def _grids(spec: ParcelJobSpec) -> tuple[dict[Variable, FloatGrid], dict[Variable, list[Category]]]:
    """Every input variable over the whole window."""
    window = spec.window
    national = spec.national.datasets
    parcel = spec.parcel
    permeability, permeability_categories = permeability_grid(
        window, spec.inputs.permeability, national.permeability
    )
    groundwater, groundwater_categories = groundwater_grid(
        window, spec.inputs.groundwater_bodies, national.groundwater_bodies, spec.model
    )
    elevation = warped(
        window, spec.inputs.terrain, float(national.terrain.sea_value), Resampling.bilinear
    )
    terrain = derive(
        elevation,
        window,
        national.terrain.channel_area_km2,
        national.terrain.min_slope_deg,
        parcel.buffer_m,
    )
    clay = warped(window, spec.inputs.soil, float(national.soil.nodata_value), Resampling.nearest)
    body, body_categories = body_grid(
        window, spec.inputs.groundwater_bodies, national.groundwater_bodies, spec.model
    )
    positions, dips = bedding_dips(spec)
    grids: dict[Variable, FloatGrid] = {
        Variable.PERMEABILITY_CLASS: permeability,
        Variable.ELEVATION_M: elevation,
        Variable.SLOPE_DEG: terrain.slope_deg,
        Variable.TWI: terrain.twi,
        Variable.DRAINAGE_DISTANCE_M: terrain.drainage_distance_m,
        Variable.CLAY_PCT: (clay * national.soil.scale).astype(np.float32),
        Variable.GROUNDWATER_STATUS: groundwater,
        Variable.WATER_POINT_DISTANCE_M: distance_to_points(
            window,
            water_point_positions(spec.inputs.water_points, national.water_points),
            parcel.water_points_radius_m,
        ),
        Variable.LINEAMENT_DENSITY: line_density(window, fault_lines(spec), parcel.faults.radius_m),
        Variable.BEDDING_DIP_DEG: nearest_value(
            window, positions, dips, parcel.bedding.max_distance_m
        ),
        Variable.GROUNDWATER_BODY: body,
    }
    if spec.inputs.past_water is not None:
        grids[Variable.PAST_WATER_DISTANCE_M] = distance_to_points(
            window,
            transform_points(
                [(p.longitude, p.latitude) for p in spec.inputs.past_water], _LON_LAT, window.crs
            ),
            parcel.past_water.radius_m,
        )
    if spec.inputs.vegetation is not None and spec.inputs.irrigated_share is not None:
        grids[Variable.VEGETATION_ANOMALY] = vegetation_grid(
            window, spec.inputs.vegetation, spec.inputs.irrigated_share, national.vegetation
        )
    categories = {
        Variable.PERMEABILITY_CLASS: permeability_categories,
        Variable.GROUNDWATER_STATUS: groundwater_categories,
        Variable.GROUNDWATER_BODY: body_categories,
    }
    return grids, categories


def vegetation_grid(
    window: GridWindow,
    composites: list[bytes],
    irrigated_share: FloatGrid,
    dataset: VegetationDataset,
) -> FloatGrid:
    """The anomaly on the area's window from composites read at the bands' resolution:
    each cell takes its 10 m pixel (nearest, never smoothed), irrigated cells are masked,
    and each is compared with the dry land within ``neighbourhood_m``, which the buffer
    holds."""
    values = warped(window, composites, math.nan, Resampling.nearest)
    irrigated = np.asarray(irrigated_share) >= dataset.irrigation.masked_share
    return anomaly(values, irrigated, window.cell_m, dataset.neighbourhood_m)


def _crop(window: GridWindow, inside: NDArray[np.bool_]) -> tuple[GridWindow, tuple[slice, slice]]:
    """The smallest window of the grid holding every cell of the area."""
    rows = np.flatnonzero(inside.any(axis=1))
    columns = np.flatnonzero(inside.any(axis=0))
    top, bottom = int(rows[0]), int(rows[-1]) + 1
    left, right = int(columns[0]), int(columns[-1]) + 1
    cropped = GridWindow(
        crs=window.crs,
        cell_m=window.cell_m,
        west=window.west + left * window.cell_m,
        north=window.north - top * window.cell_m,
        width=right - left,
        height=bottom - top,
    )
    return cropped, (slice(top, bottom), slice(left, right))


class EmptyAreaError(ValueError):
    """The area holds no cell centre of the grid."""


def compute_parcel(spec: ParcelJobSpec) -> AreaAnalysis:
    """The area's grids, analysis and images, written under ``spec.root``."""
    inside_window = burn(spec.window, [(g, _INSIDE) for g in spec.area], fill=0.0) == _INSIDE
    if not inside_window.any():
        raise EmptyAreaError("the area holds no cell of the grid")
    window, view = _crop(spec.window, inside_window)
    inside = inside_window[view]
    full, categories = _grids(spec)
    write_dem(
        spec.root, spec.area_id, spec.window.crs, spec.window.transform, full[Variable.ELEVATION_M]
    )
    stack = _soil_stack(spec)
    full.update(_context_grids(spec, stack))
    grids = {v: np.where(inside, g[view], np.nan).astype(np.float32) for v, g in full.items()}
    # A context layer with no value inside the area is not drawn (it is listed as empty).
    for variable in (Variable.SOIL_WATER_MM, Variable.SURFACE_WATER_PCT):
        if variable in grids and bool(np.isnan(grids[variable]).all()):
            del grids[variable]
    quality = _quality(spec)
    body_categories = categories[Variable.GROUNDWATER_BODY]
    validations = domain_validations(body_categories, spec.validations)
    by_domain = {v.domain: v for v in validations}
    skill = skill_grid(grids[Variable.GROUNDWATER_BODY], body_categories, by_domain, spec.model)
    # A criterion the national validation admitted in a domain counts there, even
    # where this scale has no input for it (it is then missing, and says so).
    admitted = admitted_grids(
        grids[Variable.GROUNDWATER_BODY], body_categories, by_domain, spec.model
    )
    evaluation = evaluate(
        spec.model,
        InputGrids(values=grids, categories=categories),
        quality,
        grids[Variable.WATER_POINT_DISTANCE_M],
        skill,
        admitted,
    )
    grids[Variable.INDEX] = evaluation.index.astype(np.float32)
    grids[Variable.CONFIDENCE] = evaluation.confidence.astype(np.float32)
    grids[Variable.SKILL] = np.where(np.isnan(evaluation.index), np.nan, skill).astype(np.float32)
    compared = compare_area(
        spec.window,
        full[Variable.ELEVATION_M],
        full[Variable.GROUNDWATER_BODY],
        view,
        inside,
        ComparisonInputs(
            lithology=spec.inputs.lithology,
            failure=spec.context_failures.get(LITHOLOGY),
            ground_source=spec.sources.get(LITHOLOGY),
            terrain_source=spec.sources["terrain"],
        ),
        spec.lithology,
        spec.materials,
        spec.comparison,
    )
    grids.update(compared.grids)
    categories[Variable.GROUND_UNIT] = compared.units
    chances, chance = area_chance(
        grids[Variable.GROUNDWATER_BODY],
        compared.grids[Variable.GROUND_UNIT],
        compared.classes,
        inside,
        window.cell_m**2,
        spec.views.chance,
    )
    if chance is not None:
        grids[Variable.WATER_CHANCE] = chances
    water = _depths(spec, window, grids, body_categories)
    depths = None if water is None else depth_range(water, inside, spec.views.depth)
    if water is not None and depths is not None:
        grids[Variable.WATER_DEPTH_M] = np.where(inside, water.depth, np.nan).astype(np.float32)
    datasets = read_datasets(spec)
    sources = {
        c.id: spec.sources[datasets[c.variable]]
        for c in spec.model.criteria
        if c.variable in datasets
    }
    caps = {
        Variable.DRAINAGE_DISTANCE_M: spec.parcel.buffer_m,
        Variable.WATER_POINT_DISTANCE_M: spec.parcel.water_points_radius_m,
        Variable.PAST_WATER_DISTANCE_M: spec.parcel.past_water.radius_m,
    }
    manifest = RegionManifest(
        region_id=spec.area_id,
        name=spec.label or spec.area_id,
        grid="parcel",
        crs=window.crs,
        cell_m=window.cell_m,
        west=window.west,
        north=window.north,
        width=window.width,
        height=window.height,
        bbox=_lon_lat_box(window),
        built_at=spec.built_at,
        bands=tuple(grids),
        categories={
            v: tuple(StoredCategory(cls=c.cls, label=c.label) for c in items)
            for v, items in categories.items()
        },
        sources=sources,
        quality={
            k: CriterionQuality(resolution=q.resolution, age=q.age) for k, q in quality.items()
        },
        distance_cap_m=max(caps.values()),
        distance_caps=caps,
        model=spec.model,
        validation=validations,
    )
    write_region(spec.root, manifest, dict(grids))
    write_outline(spec.root, spec.area_id, spec.area)
    _write_past_water(spec)
    write_old_wells(spec.root, spec.area_id, spec.old_wells)
    if water is not None:
        # For the export pack, with its range.
        write_depth(
            spec.root,
            spec.area_id,
            window.crs,
            window.transform,
            {"depth_m": water.depth, "low_m": water.low, "high_m": water.high},
        )
    # A layer of an input not read here (the vegetation, where no domain admitted it) is
    # not drawn.
    drawable: tuple[DrawnLayer, ...] = (
        *spec.views.layers,
        spec.comparison.layer,
        *(spec.national.tiles.layer(layer_id) for layer_id in spec.parcel.layers),
        *spec.soil.layers,
    )
    layers = [
        layer
        for layer in drawable
        # Nor the comparison, where nothing tells the spots apart.
        if layer.variable in grids and (layer is not spec.comparison.layer or compared.answer.zones)
    ]
    corners = _write_images(spec, window, grids, layers, compared.answer)
    settings = spec.parcel.candidates
    # In the published index's precision, so rounding does not order equal cells.
    cautious = cautious_index(spec.model, evaluation, admitted).astype(np.float32)
    cells = select_candidates(
        cautious,
        grids[Variable.CONFIDENCE],
        inside,
        window.cell_m,
        settings.count,
        settings.min_confidence,
        settings.min_separation_m,
        neighbourhood_m=settings.neighbourhood_m,
        rating=grids[Variable.SPOT_RATING],
    )
    candidates, no_candidates = _candidates(
        spec, window, grids, inside, cells, categories, quality, by_domain, compared.answer
    )
    # Where nothing orders zones, a tie is of the order and of the index the page shows.
    alike = (
        [grids[Variable.SPOT_RATING]]
        if compared.answer.zones
        else [cautious, grids[Variable.INDEX]]
    )
    analysis = AreaAnalysis(
        id=spec.area_id,
        label=spec.label,
        crs=window.crs,
        cell_m=window.cell_m,
        bbox=corners,
        area_m2=spec.area_m2,
        built_at=spec.built_at,
        layers=tuple(layer.variable for layer in layers),
        summary=_summary(spec, evaluation, inside, sources, grids, body_categories, by_domain),
        candidates=candidates,
        no_candidates=no_candidates,
        tie=_tie(cells, alike, grids[Variable.CONFIDENCE], inside, settings, window.cell_m),
        comparison=compared.answer,
        sources=spec.sources,
        terrain_model=spec.parcel.terrain.model,
        context=_context(spec, grids),
        soil=None if stack is None else _centre_profile(spec, stack, window, inside),
        old_boreholes=spec.old_boreholes,
        registered_wells=spec.registered_wells,
        depth_range=depths,
        chance=chance,
        known_water=spec.known_water,
        recharge=recharge_of(
            window, inside, spec.area_m2, spec.recharge, spec.recharge_source, spec.config_dir
        ),
    )
    write_analysis(spec.root, analysis)
    return analysis


def _soil_stack(spec: ParcelJobSpec) -> SoilStack | None:
    """SoilGrids' coverages over the area on their own grid, written for the taps."""
    if spec.inputs.soil_profile is None:
        return None
    stack = mosaic(spec.inputs.soil_profile, spec.soil.profile.cell_m)
    write_stack(soil_path(spec.root, spec.area_id), stack)
    return stack


def _context_grids(spec: ParcelJobSpec, stack: SoilStack | None) -> dict[Variable, FloatGrid]:
    """The context layers on the window: the soil's available water, each 5 m cell taking
    the 250 m cell it lies in; the surface-water occurrence where water was ever seen."""
    grids: dict[Variable, FloatGrid] = {}
    window = spec.window
    if stack is not None:
        water = water_grid(spec.soil.profile, spec.soil.water, stack)
        target = np.full(window.shape, np.nan, dtype=np.float32)
        warp_into(target, window, water, stack.transform, stack.crs, None, Resampling.nearest)
        grids[Variable.SOIL_WATER_MM] = target
    if spec.inputs.surface_water is not None:
        occurrence = warped(window, [spec.inputs.surface_water], math.nan, Resampling.nearest)
        settings = spec.soil.surface_water
        seen = (occurrence > 0) & (occurrence != settings.no_data)
        grids[Variable.SURFACE_WATER_PCT] = np.where(seen, occurrence, np.nan).astype(np.float32)
    return grids


def _write_past_water(spec: ParcelJobSpec) -> None:
    """The places named for water around the area, with their source, for its map."""
    source = spec.sources.get(PAST_WATER)
    if spec.inputs.past_water is None or source is None:
        return
    write_past_water(
        spec.root,
        PastWater(
            area_id=spec.area_id,
            points=tuple(spec.inputs.past_water),
            publisher=source.publisher,
            attribution=source.attribution,
            retrieved_at=source.retrieved_at,
            words=tuple(spec.national.datasets.past_water.words),
        ),
    )


def _context(spec: ParcelJobSpec, grids: dict[Variable, FloatGrid]) -> tuple[ContextLayer, ...]:
    layers = []
    for key, layer in (
        (SOIL_PROFILE, spec.soil.layer),
        (SURFACE_WATER, spec.soil.surface_water.layer),
    ):
        failure = spec.context_failures.get(key)
        if failure is not None:
            layers.append(
                ContextLayer(layer_id=layer.id, state=ContextState.UNAVAILABLE, detail=failure)
            )
            continue
        grid = grids.get(layer.variable)
        drawn = grid is not None and bool((~np.isnan(grid)).any())
        layers.append(
            ContextLayer(
                layer_id=layer.id, state=ContextState.DRAWN if drawn else ContextState.EMPTY
            )
        )
    past_layer = spec.parcel.past_water.layer_id
    failure = spec.context_failures.get(PAST_WATER)
    if failure is not None:
        layers.append(
            ContextLayer(layer_id=past_layer, state=ContextState.UNAVAILABLE, detail=failure)
        )
    elif spec.inputs.past_water is not None:
        layers.append(
            ContextLayer(
                layer_id=past_layer,
                state=ContextState.DRAWN if spec.inputs.past_water else ContextState.EMPTY,
            )
        )
    return tuple(layers)


def _centre_profile(
    spec: ParcelJobSpec, stack: SoilStack, window: GridWindow, inside: NDArray[np.bool_]
) -> SoilProfile | None:
    """The profile at the centre of the area's box (the point itself, for a point), or at
    the area's cell nearest to it where the centre falls outside the area (a farm of
    separate parcels)."""
    west, south, east, north = geometry_bounds(spec.area)
    x, y = (west + east) / 2, (south + north) / 2
    cell_at = window.cell_of(x, y)
    if inside.any() and (cell_at is None or not inside[cell_at]):
        rows, columns = np.nonzero(inside)
        xs = window.west + (columns + 0.5) * window.cell_m
        ys = window.north - (rows + 0.5) * window.cell_m
        nearest = int(np.argmin((xs - x) ** 2 + (ys - y) ** 2))
        x, y = float(xs[nearest]), float(ys[nearest])
    lon, lat = transform_xy(x, y, window.crs, _LON_LAT)
    cell = cell_of(stack, lon, lat)
    source = spec.sources.get(SOIL_PROFILE)
    if cell is None or source is None:
        return None
    return profile_at_cell(
        spec.soil.profile,
        spec.soil.water,
        cell_values(stack, *cell),
        (lon, lat),
        cell_centre(stack, *cell),
        source,
    )


def _depths(
    spec: ParcelJobSpec,
    window: GridWindow,
    grids: dict[Variable, FloatGrid],
    body_categories: list[Category],
) -> DepthGrid | None:
    """The depth to the water at each cell of the area; None without any level to use."""
    if spec.levels is None and spec.old_wells is None:
        return None
    columns = window.west + (np.arange(window.width) + 0.5) * window.cell_m
    rows = window.north - (np.arange(window.height) + 0.5) * window.cell_m
    xs, ys = np.meshgrid(columns, rows)
    return depth_grid(
        xs,
        ys,
        grids[Variable.ELEVATION_M],
        grids[Variable.GROUNDWATER_BODY],
        [c.cls for c in body_categories],
        spec.piezometers,
        spec.piezometry.water_table,
        spec.old_wells,
        spec.piezometry.old_wells,
    )


def _lon_lat_box(window: GridWindow) -> tuple[float, float, float, float]:
    return lon_lat_bounds(window.bounds, window.crs)


def _write_images(
    spec: ParcelJobSpec,
    window: GridWindow,
    grids: dict[Variable, FloatGrid],
    layers: Sequence[DrawnLayer],
    comparison: AreaComparison,
) -> tuple[float, float, float, float]:
    corners = _lon_lat_box(window)
    for layer in layers:
        values = grids[layer.variable]
        if isinstance(layer, ZoneLayer):
            above = grids[Variable.ABOVE_LOWEST_M]
            values = drawn_shades(comparison, values, above, layer.line_share)
        png, corners = overlay_image(
            values,
            window.transform,
            window.crs,
            layer.breaks,
            layer.colours,
            spec.parcel.image_max_px,
        )
        if png is not None:
            write_image(spec.root, spec.area_id, layer.id, png)
    return corners


def _candidates(
    spec: ParcelJobSpec,
    window: GridWindow,
    grids: dict[Variable, FloatGrid],
    inside: NDArray[np.bool_],
    cells: list[tuple[int, int]],
    categories: dict[Variable, list[Category]],
    quality: dict[str, Quality],
    validations: dict[str, DomainValidation],
    comparison: AreaComparison,
) -> tuple[tuple[Candidate, ...], NoCandidates | None]:
    if not cells:
        scored = bool((inside & ~np.isnan(grids[Variable.INDEX])).any())
        return (), NoCandidates.LOW_CONFIDENCE if scored else NoCandidates.NO_SCORE
    legal = LegalStatus(
        state=LegalState.NOT_EVALUATED,
        source=spec.legal.not_evaluated,
        assessed_at=spec.built_at,
        disclaimer=spec.legal.disclaimer,
    )
    datasets = read_datasets(spec)
    sources = {
        c.id: spec.sources[datasets[c.variable]]
        for c in spec.model.criteria
        if c.variable in datasets
    }
    caps = {
        Variable.DRAINAGE_DISTANCE_M: spec.parcel.buffer_m,
        Variable.WATER_POINT_DISTANCE_M: spec.parcel.water_points_radius_m,
    }
    candidates = []
    for rank, (row, column) in enumerate(cells, start=1):
        x = window.west + (column + 0.5) * window.cell_m
        y = window.north - (row + 0.5) * window.cell_m
        lon, lat = transform_xy(x, y, window.crs, _LON_LAT)
        values: dict[Variable, float] = {
            v: float(g[row, column]) for v, g in grids.items() if v not in RESULTS | AUXILIARY
        }
        body = _category_at(
            grids[Variable.GROUNDWATER_BODY], categories[Variable.GROUNDWATER_BODY], row, column
        )
        domain = NO_BODY if body is None else body.cls
        estimate = explain_cell(
            spec.model,
            values,
            {v: items for v, items in categories.items() if v in CATEGORICAL},
            quality,
            sources,
            values[Variable.WATER_POINT_DISTANCE_M],
            caps,
            validations[domain],
        )
        permeability = _category_at(
            grids[Variable.PERMEABILITY_CLASS], categories[Variable.PERMEABILITY_CLASS], row, column
        )
        unit = _category_at(
            grids[Variable.GROUND_UNIT], categories[Variable.GROUND_UNIT], row, column
        )
        depth = depth_at(
            x,
            y,
            values[Variable.ELEVATION_M],
            None if body is None else (body.cls, body.label),
            spec.piezometers,
            spec.piezometry.water_table,
            permeability is not None and spec.piezometry.is_karst(permeability.label),
            spec.levels,
            old=spec.old_wells,
            old_settings=spec.piezometry.old_wells,
        )
        candidates.append(
            Candidate(
                rank=rank,
                longitude=lon,
                latitude=lat,
                local=LocalPoint(crs=window.crs, x=x, y=y),
                estimate=estimate,
                legal=legal,
                site=_site(values, caps),
                depth=depth,
                cost=drilling_cost(depth, spec.drilling),
                scenario=depth_scenario(
                    x,
                    y,
                    depth,
                    spec.piezometers,
                    spec.piezometry.water_table,
                    spec.piezometry.trend,
                ),
                drought=drought_outlook(
                    x,
                    y,
                    None if body is None else body.cls,
                    depth,
                    spec.piezometers,
                    spec.piezometry.drought,
                    spec.rain_memory,
                ),
                spot=spot_at(
                    comparison,
                    None if unit is None else unit.label,
                    float(grids[Variable.SPOT_RATING][row, column]),
                    float(grids[Variable.ABOVE_LOWEST_M][row, column]),
                ),
            )
        )
    return tuple(candidates), None


def _tie(
    cells: list[tuple[int, int]],
    alike: list[FloatGrid],
    confidence: FloatGrid,
    inside: NDArray[np.bool_],
    settings: CandidateSettings,
    cell_m: float,
) -> CandidateTie | None:
    """The first candidates nothing tells apart (of one zone, or of one index where there
    are no zones), or None when the first one stands alone."""
    if not cells:
        return None
    tied = tied_cells(
        alike, confidence, inside, settings.min_confidence, settings.tie_index, cells[0]
    )
    first = sum(1 for _ in takewhile(lambda cell: tied[cell], cells))
    # None tied, not even the first: it lies where the map does not say what the ground is.
    if first < 2:
        return None
    return CandidateTie(candidates=first, area_m2=int(tied.sum()) * cell_m**2)


def _site(values: dict[Variable, float], caps: dict[Variable, float]) -> Site:
    """The distances at a cell, each None where it reached its cap (none nearer)."""

    def distance(variable: Variable) -> SiteDistance | None:
        value, cap = values[variable], caps[variable]
        if np.isnan(value):
            return None
        return SiteDistance(metres=None if value >= cap else value, reach_m=cap)

    point = distance(Variable.WATER_POINT_DISTANCE_M)
    if point is None:  # the distance to points is measured at every cell
        point = SiteDistance(reach_m=caps[Variable.WATER_POINT_DISTANCE_M])
    return Site(water_point=point, channel=distance(Variable.DRAINAGE_DISTANCE_M))


def _category_at(grid: FloatGrid, items: list[Category], row: int, column: int) -> Category | None:
    """The category of a categorical grid at a cell, or None where it has no feature."""
    value = float(grid[row, column])
    code = -1 if np.isnan(value) else int(value)
    return items[code] if 0 <= code < len(items) else None


def _summary(
    spec: ParcelJobSpec,
    evaluation: Evaluation,
    inside: NDArray[np.bool_],
    sources: dict[str, InputSource],
    grids: dict[Variable, FloatGrid],
    body_categories: list[Category],
    validations: dict[str, DomainValidation],
) -> AreaSummary:
    means = area_means(spec.model, evaluation, inside)
    datasets = read_datasets(spec)
    contributions = tuple(
        CriterionSummary(
            criterion=c.id,
            weight=c.weight,
            mean_share=means.criteria[c.id].mean_share,
            mean_contribution=means.criteria[c.id].mean_contribution,
            present_share=means.criteria[c.id].present_share,
            source=sources[c.id],
        )
        for c in spec.model.criteria
        if c.id in means.criteria
    )
    domains = domain_codes(grids[Variable.GROUNDWATER_BODY], body_categories)
    keys = domain_keys(body_categories)
    present = sorted({int(code) for code in np.unique(domains[inside])})
    touched = tuple(validations[keys[code][0]] for code in present)
    admitted = frozenset().union(*(v.admitted for v in touched))

    def reason(criterion: Criterion) -> MissingReason:
        if criterion.gated and criterion.id not in admitted:
            return MissingReason.NOT_ADMITTED
        if criterion.variable not in datasets:
            return MissingReason.NO_DATASET
        return MissingReason.NO_DATA

    missing = tuple(
        MissingInput(criterion=c.id, weight=c.weight, reason=reason(c))
        for c in spec.model.criteria
        if c.id not in means.criteria
    )
    return AreaSummary(
        cells=means.cells,
        scored_cells=means.scored_cells,
        mean_index=means.mean_index,
        mean_confidence=None
        if means.mean_confidence is None
        else confidence_of(
            means.components,
            spec.model.confidence,
            skill_measured=any(v.state in MEASURED for v in touched),
        ),
        contributions=contributions,
        missing=missing,
        validation=touched,
    )
