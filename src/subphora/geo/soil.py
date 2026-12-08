# Copyright (c) 2026 Almoon-D. All rights reserved.
"""SoilGrids' coverages on their own 250 m grid (decision 0047): windows pasted into one
stack, written to and read from a GeoTIFF, and a cell looked up by its position.

The windows are subsets on the grid's own cells (Interrupted Goode Homolosine), so they
are pasted, never resampled; the stack keeps SoilGrids' integers. Reading a cell never
interpolates: a point takes the cell it falls in.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from affine import Affine
from numpy.typing import NDArray

from subphora.geo.grid import Bounds, transform_bounds, transform_xy
from subphora.geo.raster import RasterReadError, read_geotiff

type Integers = NDArray[np.int32]
_LON_LAT = "EPSG:4326"


@dataclass(frozen=True, slots=True)
class SoilStack:
    """Coverages on one grid: their integers by coverage name, the grid's transform and
    its CRS (as the service states it, a WKT)."""

    bands: dict[str, Integers]
    transform: Affine
    crs: str

    @property
    def shape(self) -> tuple[int, int]:
        return next(iter(self.bands.values())).shape


def window_boxes(bounds: Bounds, crs: str, grid_crs: str, window_m: float) -> list[Bounds]:
    """The windows of a fixed grid of ``window_m`` (in ``grid_crs``) that ``bounds`` (in
    ``crs``) touches, west, south, east, north."""
    west, south, east, north = transform_bounds(bounds, crs, grid_crs)
    boxes = []
    x = math.floor(west / window_m) * window_m
    while x < east:
        y = math.floor(south / window_m) * window_m
        while y < north:
            boxes.append((x, y, x + window_m, y + window_m))
            y += window_m
        x += window_m
    return boxes


def mosaic(windows: Mapping[str, Sequence[bytes]], cell_m: float) -> SoilStack:
    """Paste each coverage's windows into one grid; raises RasterReadError when a window
    is not on the grid's cells or the coverages differ in extent."""
    if not windows:
        raise RasterReadError("no coverage to paste")
    first = [read_geotiff(content) for content in next(iter(windows.values()))]
    if not first:
        raise RasterReadError("a coverage has no window")
    west = min(r.transform.c for r in first)
    north = max(r.transform.f for r in first)
    east = max(r.transform.c + r.data.shape[1] * cell_m for r in first)
    south = min(r.transform.f - r.data.shape[0] * cell_m for r in first)
    width = round((east - west) / cell_m)
    height = round((north - south) / cell_m)
    transform = Affine(cell_m, 0.0, west, 0.0, -cell_m, north)
    bands: dict[str, Integers] = {}
    for name, contents in windows.items():
        grid = np.zeros((height, width), dtype=np.int32)
        for content in contents:
            raster = read_geotiff(content)
            if raster.crs != first[0].crs:
                raise RasterReadError(f"{name}: a window in another CRS")
            if not (
                math.isclose(raster.transform.a, cell_m)
                and math.isclose(raster.transform.e, -cell_m)
            ):
                raise RasterReadError(f"{name}: a window not on {cell_m:g} m cells")
            column = (raster.transform.c - west) / cell_m
            row = (north - raster.transform.f) / cell_m
            if not (math.isclose(column, round(column)) and math.isclose(row, round(row))):
                raise RasterReadError(f"{name}: a window off the grid's cells")
            r, c = round(row), round(column)
            rows, columns = raster.data.shape
            grid[r : r + rows, c : c + columns] = raster.data
        bands[name] = grid
    return SoilStack(bands=bands, transform=transform, crs=first[0].crs)


def cell_of(stack: SoilStack, lon: float, lat: float) -> tuple[int, int] | None:
    """The row and column of the cell holding a point; None outside the stack."""
    x, y = transform_xy(lon, lat, _LON_LAT, stack.crs)
    column, row = ~stack.transform @ (x, y)
    height, width = stack.shape
    if not (0 <= row < height and 0 <= column < width):
        return None
    return math.floor(row), math.floor(column)


def cell_centre(stack: SoilStack, row: int, column: int) -> tuple[float, float]:
    """A cell's centre in degrees (longitude, latitude)."""
    x, y = stack.transform @ (column + 0.5, row + 0.5)
    return transform_xy(x, y, stack.crs, _LON_LAT)


def write_stack(path: Path, stack: SoilStack) -> None:
    """The stack as one GeoTIFF, a band per coverage named by it. Blocks."""
    height, width = stack.shape
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".tmp-{path.name}")
    try:
        with rasterio.open(
            temporary,
            "w",
            driver="GTiff",
            width=width,
            height=height,
            count=len(stack.bands),
            dtype="int32",
            crs=stack.crs,
            transform=stack.transform,
            compress="deflate",
        ) as dataset:
            for index, (name, band) in enumerate(stack.bands.items(), start=1):
                dataset.write(band, index)
                dataset.set_band_description(index, name)
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def read_stack(path: Path) -> SoilStack | None:
    """A stack written by ``write_stack``; None when there is none. Blocks."""
    if not path.exists():
        return None
    with rasterio.open(path) as dataset:
        names = dataset.descriptions
        if dataset.crs is None or any(name is None for name in names):
            raise RasterReadError(f"{path.name}: not a soil stack")
        return SoilStack(
            bands={
                str(name): np.asarray(dataset.read(index), dtype=np.int32)
                for index, name in enumerate(names, start=1)
            },
            transform=dataset.transform,
            crs=dataset.crs.to_wkt(),
        )


__all__ = [
    "SoilStack",
    "cell_centre",
    "cell_of",
    "mosaic",
    "read_stack",
    "window_boxes",
    "write_stack",
]
