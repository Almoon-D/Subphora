# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Downloading the soil profile's coverages and the surface-water occurrence over an area,
and answering the profile at a tapped point of a finished detailed map (decision 0047).

- SoilGrids is read on its own 250 m grid, by windows of a fixed grid so neighbouring areas
  share cached windows: every property, depth and quantile of ``soil.yaml``, each a request
  through the catalogue client at ISRIC's pace.
- The JRC occurrence is read from the 10° tile holding the window, by HTTP ranges (GDAL),
  only the blocks under the window; the read is kept in the file cache.
- The profile at a point comes from the area's stored stack; the geological map's unit
  under it from MAGNA 1:50,000, as in the cross-section. A failure of the geological map
  leaves the profile standing, with the reason.
"""

import asyncio
import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from rasterio.enums import Resampling as GdalResampling

from subphora.config import Settings
from subphora.config.soil import PROPERTIES, QUANTILES, SurfaceWaterSettings
from subphora.domain.parcel_map import ParcelError, ParcelFailure
from subphora.domain.potential import InputSource
from subphora.domain.soil import BelowProfile, BelowState, SoilProfile
from subphora.geo.grid import Bounds, GridWindow, lon_lat_bounds, transform_xy
from subphora.geo.raster import RasterReadError, burn, write_geotiff
from subphora.geo.soil import cell_centre, cell_of, read_stack, window_boxes
from subphora.model.soil_profile import cell_values, profile_at_cell
from subphora.services.fetching import Fetched
from subphora.services.inputs import InputFailure, InputFetcher
from subphora.sources import CatalogueClient, HostNotAllowedError
from subphora.sources.national import check_tiff, soilgrids_native_params
from subphora.sources.sentinel import Band, BandRead, BandReadError, read_band
from subphora.store.parcels import soil_path

_LON_LAT = "EPSG:4326"
# A point's geological unit is read over this small box around it (metres).
_POINT_BOX_M = 1.0

# Reads a band under a box in degrees (``sources.sentinel.read_band``); tests swap it.
type BandReader = Callable[
    [CatalogueClient, Band, float, GdalResampling, tuple[float, float, float, float] | None],
    BandRead,
]


@dataclass(frozen=True, slots=True)
class SoilDownload:
    """The coverages' windows (GeoTIFFs) by coverage name, and every answer read."""

    windows: dict[str, list[bytes]]
    fetched: list[Fetched]


class SoilFetcher:
    def __init__(
        self,
        client: CatalogueClient,
        inputs: InputFetcher,
        settings: Settings,
        reader: BandReader = read_band,
    ) -> None:
        self._client = client
        self._inputs = inputs
        self._settings = settings
        self._reader = reader

    async def profile_stack(self, bounds: Bounds, crs: str) -> SoilDownload:
        """Every coverage of the profile over ``bounds`` (in ``crs``); raises InputFailure."""
        profile = self._settings.soil.profile
        boxes = window_boxes(bounds, crs, profile.crs, profile.window_m)
        requests = []
        for prop in PROPERTIES:
            service = self._inputs.service(profile.properties[prop].service)
            for depth in profile.depths:
                for which in QUANTILES:
                    coverage = profile.coverage(prop, depth, which)
                    for box in boxes:
                        requests.append((coverage, service, soilgrids_native_params(coverage, box)))
        answers = await asyncio.gather(
            *(
                self._inputs.get(service, service.base_url, params, check_tiff)
                for _, service, params in requests
            )
        )
        windows: dict[str, list[bytes]] = {}
        for (coverage, _, _), (_, fetched) in zip(requests, answers, strict=True):
            windows.setdefault(coverage, []).append(fetched.content)
        return SoilDownload(windows=windows, fetched=[fetched for _, fetched in answers])

    async def surface_water(self, window: GridWindow) -> tuple[bytes, Fetched]:
        """The occurrence under the window, as a GeoTIFF in degrees; raises InputFailure."""
        settings = self._settings.soil.surface_water
        service = self._inputs.service(settings.service)
        west, south, east, north = lon_lat_bounds(window.bounds, window.crs)
        row, column = settings.tile_of((west + east) / 2, (south + north) / 2)
        tiles = {settings.tile_of(lon, lat) for lon in (west, east) for lat in (south, north)}
        if len(tiles) > 1:
            # A window across a 10° line is read from the tile of its centre only.
            west, south, east, north = _clip_to_tile(
                settings, row, column, (west, south, east, north)
            )
        href = service.base_url + settings.file.format(row=row, column=column)
        box = (west, south, east, north)
        key = (
            "occurrence:"
            + hashlib.sha256(f"{href}|{','.join(f'{v:.6f}' for v in box)}".encode()).hexdigest()
        )
        hit = await self._inputs.recall(service, key)
        if hit is not None:
            return hit.content, hit
        band = Band(href=href, scale=1.0, offset=0.0, nodata=float(settings.no_data))
        try:
            # The tile's cells are in degrees: asking for its own pixel reads every one.
            read = await asyncio.to_thread(
                self._reader,
                self._client,
                band,
                settings.pixel_deg,
                GdalResampling.nearest,
                box,
            )
        except (BandReadError, HostNotAllowedError) as exc:
            raise InputFailure(f"{service.publisher}: {exc}") from exc
        content = await asyncio.to_thread(
            write_geotiff, read.data.astype("float32"), read.transform, read.crs
        )
        fetched = await self._inputs.remember(service, key, content)
        return content, fetched

    def source(self, fetched: list[Fetched]) -> InputSource:
        """The profile's source: the clay service stands for SoilGrids, read at its cell."""
        profile = self._settings.soil.profile
        return self._inputs.source(profile.properties["clay"].service, profile.detail, fetched)

    async def below(self, lon: float, lat: float, crs: str) -> BelowProfile:
        """The geological map's unit at a point (MAGNA 1:50,000), as the cross-section reads
        it; a failing service says why instead."""
        lithology = self._settings.section.lithology
        x, y = transform_xy(lon, lat, _LON_LAT, crs)
        box = (x - _POINT_BOX_M, y - _POINT_BOX_M, x + _POINT_BOX_M, y + _POINT_BOX_M)
        try:
            features, fetched = await self._inputs.arcgis(
                lithology.service,
                lithology.path,
                box,
                crs,
                [lithology.label_field],
                lithology.page_size,
            )
        except InputFailure as exc:
            return BelowProfile(state=BelowState.UNAVAILABLE, detail=exc.detail)
        source = self._inputs.source(lithology.service, lithology.detail, fetched)
        label = _unit_at(features, lithology.label_field, x, y, crs)
        if label is None:
            return BelowProfile(state=BelowState.NOT_MAPPED, source=source)
        return BelowProfile(state=BelowState.MAPPED, label=label, source=source)


def _clip_to_tile(settings: SurfaceWaterSettings, row: int, column: int, box: Bounds) -> Bounds:
    size = settings.tile_px * settings.pixel_deg
    west = settings.origin[0] + column / settings.tile_px * size
    north = settings.origin[1] - row / settings.tile_px * size
    return (
        max(box[0], west),
        max(box[1], north - size),
        min(box[2], west + size),
        min(box[3], north),
    )


def _unit_at(
    features: list[dict[str, object]], field: str, x: float, y: float, crs: str
) -> str | None:
    """The label of the polygon holding the point (the first one listed, if several)."""
    window = GridWindow(
        crs=crs, cell_m=_POINT_BOX_M, west=x - 0.5, north=y + 0.5, width=1, height=1
    )
    for feature in features:
        geometry = feature.get("geometry")
        properties = feature.get("properties")
        label = (
            str((properties or {}).get(field) or "").strip() if isinstance(properties, dict) else ""
        )
        if not label or not isinstance(geometry, dict):
            continue
        if burn(window, [(geometry, 1.0)], fill=0.0)[0, 0] == 1.0:
            return label
    return None


async def profile_at(
    root: Path,
    area_id: str,
    lon: float,
    lat: float,
    source: InputSource,
    settings: Settings,
) -> SoilProfile:
    """The profile at a point of an area's stored stack; raises ParcelError."""
    path = soil_path(root, area_id)
    try:
        stack = await asyncio.to_thread(read_stack, path)
    except (RasterReadError, OSError) as exc:
        raise ParcelError(ParcelFailure.UNREADABLE, f"the soil of {area_id}: {exc}") from exc
    if stack is None:
        raise ParcelError(ParcelFailure.UNREADABLE, f"the soil of {area_id} is missing")
    cell = cell_of(stack, lon, lat)
    if cell is None:
        raise ParcelError(ParcelFailure.OUTSIDE_GRID, "the point lies outside the area's soil")
    return profile_at_cell(
        settings.soil.profile,
        settings.soil.water,
        cell_values(stack, *cell),
        (lon, lat),
        cell_centre(stack, *cell),
        source,
    )


__all__ = ["SoilDownload", "SoilFetcher", "profile_at"]
