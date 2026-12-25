# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The detailed maps of areas on disk, one per area id (MASTER_PLAN §4.3, parcel scale).

Layout under the jobs' output directory (git-ignored, hard rule 6):

- ``regions/<id>.tif`` and ``regions/<id>.json``: the area's grid stack and its manifest,
  in the national build's format (``store.national``), so a cell is explained the same way.
- ``images/<id>/<layer>.png``: each published layer as one Web Mercator image.
- ``outlines/<id>.json``: the area analysed (its polygons, or the disc around a point) in
  the grid's CRS, as GeoJSON geometries.
- ``depth/<id>.tif``: the depth to water and its range over the grid (bands ``depth_m``,
  ``low_m``, ``high_m``; NaN where unknown); only when piezometric levels were imported or old
  wells with levels were read.
- ``dem/<id>.tif``: the terrain model over the area's window (area and buffer), in the
  grid's CRS, which the 3D view's elevation tiles are encoded from.
- ``soil/<id>.tif``: SoilGrids' coverages over the area on their own 250 m grid, a band
  per coverage named by it (decision 0047).
- ``past_water/<id>.json``: the places of IGN's Nomenclátor named for water around the
  area, with their source (decision 0048); only when they were read.
- ``old_wells/<id>.json``: the dated levels of the inventory's old wells around the area
  (decision 0064); only when some was read.
- ``analyses/<id>.json``: the area's analysis (summary and candidates). It is written
  last, so an area without one was never finished and is computed again.

Every file is written to a temporary name and renamed into place. The functions block.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from numpy.typing import NDArray

from subphora.domain.old_wells import OldWellLevels
from subphora.domain.parcel_map import AreaAnalysis
from subphora.domain.past_water import PastWater
from subphora.store.national import write_bytes, write_json

_ANALYSES = "analyses"
_IMAGES = "images"
_OUTLINES = "outlines"
_DEPTH = "depth"


def outline_path(root: Path, area_id: str) -> Path:
    return root / _OUTLINES / f"{area_id}.json"


def write_outline(root: Path, area_id: str, polygons: list[dict[str, Any]]) -> None:
    write_bytes(outline_path(root, area_id), json.dumps(polygons).encode())


def read_outline(root: Path, area_id: str) -> list[dict[str, Any]] | None:
    """The area's polygons in the grid's CRS, or None; raises ValueError when unreadable."""
    path = outline_path(root, area_id)
    try:
        polygons = json.loads(path.read_bytes())
    except FileNotFoundError:
        return None
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc
    if not isinstance(polygons, list) or not all(
        isinstance(p, dict) and p.get("type") == "Polygon" for p in polygons
    ):
        raise ValueError(f"{path.name}: not a list of polygons")
    return polygons


def depth_path(root: Path, area_id: str) -> Path:
    return root / _DEPTH / f"{area_id}.tif"


def write_depth(
    root: Path,
    area_id: str,
    crs: str,
    transform: rasterio.Affine,
    bands: Mapping[str, NDArray[np.float32]],
) -> None:
    _write_bands(depth_path(root, area_id), crs, transform, bands)


def write_dem(
    root: Path, area_id: str, crs: str, transform: rasterio.Affine, elevation: NDArray[np.float32]
) -> None:
    _write_bands(dem_path(root, area_id), crs, transform, {"elevation_m": elevation})


def _write_bands(
    path: Path,
    crs: str,
    transform: rasterio.Affine,
    bands: Mapping[str, NDArray[np.float32]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    first = next(iter(bands.values()))
    temporary = path.with_name(f".tmp-{path.name}")
    try:
        with rasterio.open(
            temporary,
            "w",
            driver="GTiff",
            width=first.shape[1],
            height=first.shape[0],
            count=len(bands),
            dtype="float32",
            crs=crs,
            transform=transform,
            nodata=float("nan"),
            compress="deflate",
        ) as dataset:
            for index, (name, band) in enumerate(bands.items(), start=1):
                dataset.write(np.asarray(band, dtype=np.float32), index)
                dataset.set_band_description(index, name)
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def soil_path(root: Path, area_id: str) -> Path:
    return root / "soil" / f"{area_id}.tif"


def dem_path(root: Path, area_id: str) -> Path:
    """The terrain read for the area's window, for the 3D view (``dem/<id>.tif``)."""
    return root / "dem" / f"{area_id}.tif"


def analysis_path(root: Path, area_id: str) -> Path:
    return root / _ANALYSES / f"{area_id}.json"


def image_path(root: Path, area_id: str, layer_id: str) -> Path:
    return root / _IMAGES / area_id / f"{layer_id}.png"


def write_image(root: Path, area_id: str, layer_id: str, png: bytes) -> None:
    write_bytes(image_path(root, area_id, layer_id), png)


def past_water_path(root: Path, area_id: str) -> Path:
    return root / "past_water" / f"{area_id}.json"


def write_past_water(root: Path, past_water: PastWater) -> None:
    write_json(past_water_path(root, past_water.area_id), past_water)


def read_past_water(root: Path, area_id: str) -> PastWater | None:
    """The area's named places of past water, or None when none were read; raises
    ValueError for a file that cannot be read."""
    path = past_water_path(root, area_id)
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return None
    try:
        return PastWater.model_validate_json(content)
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc


def old_wells_path(root: Path, area_id: str) -> Path:
    return root / "old_wells" / f"{area_id}.json"


def write_old_wells(root: Path, area_id: str, levels: OldWellLevels | None) -> None:
    """None takes away those of an earlier try that did not finish."""
    if levels is None:
        old_wells_path(root, area_id).unlink(missing_ok=True)
    else:
        write_json(old_wells_path(root, area_id), levels)


def read_old_wells(root: Path, area_id: str) -> OldWellLevels | None:
    """The old wells an area's depths may rest on, or None when none was read; raises
    ValueError for a file that cannot be read."""
    path = old_wells_path(root, area_id)
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return None
    try:
        return OldWellLevels.model_validate_json(content)
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc


def write_analysis(root: Path, analysis: AreaAnalysis) -> None:
    """The commit: the area is finished once this is written."""
    write_json(analysis_path(root, analysis.id), analysis)


def read_analysis(root: Path, area_id: str) -> AreaAnalysis | None:
    """The finished analysis, or None; raises ValueError for one that cannot be read."""
    path = analysis_path(root, area_id)
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return None
    try:
        return AreaAnalysis.model_validate_json(content)
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc


__all__ = [
    "analysis_path",
    "dem_path",
    "depth_path",
    "image_path",
    "outline_path",
    "past_water_path",
    "read_analysis",
    "read_outline",
    "read_past_water",
    "soil_path",
    "write_analysis",
    "write_dem",
    "write_depth",
    "write_image",
    "write_outline",
    "write_past_water",
]
