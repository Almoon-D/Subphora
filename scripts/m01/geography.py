# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Exercise real tile, tap, report image and COG code on a tiny controlled stack."""

import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
from PIL import Image

from subphora.domain.layers import LayerDetail
from subphora.domain.potential import InputSource, NationalError, NationalFailure
from subphora.domain.potential import Variable as V
from subphora.geo.export import write_cog
from subphora.geo.grid import GridWindow, lon_lat_bounds, transform_xy
from subphora.geo.raster import burn
from subphora.geo.render import tile_transform
from subphora.geo.tiles import tiles_covering
from subphora.model.evaluate import Category, InputGrids, Quality, evaluate
from subphora.services.export import ExportService
from subphora.services.national import NationalBuilder
from subphora.services.national_map import NationalMapService
from subphora.services.validation import domain_validations
from subphora.store.national import Category as StoredCategory
from subphora.store.national import CriterionQuality, RegionManifest, read_bands, write_region

from .replay import require
from .world import plots


def stack(root, settings, spec, name, high):
    world = spec["world"]
    x, y = transform_xy(*world["boundary"], "EPSG:4326", world["crs"])
    side = world["plots"]["side_m"]
    origin = x - side / 2, y - side / 2
    cell = settings.parcel.resolution_m
    size = round(side / cell)
    w = GridWindow(world["crs"], cell, origin[0], origin[1] + side, size, size)
    shape = plots({**world, "origin": origin})[0]
    inside = burn(w, [(shape, 1.0)], fill=0) == 1
    code = np.where(inside, float(high), np.nan).astype("f4")
    code[1, 1] = np.nan
    distance = np.full(w.shape, np.nan, "f4")
    categories = [Category("BAJA", "low"), Category("ALTA", "high")]
    values = {V.PERMEABILITY_CLASS: code, V.WATER_POINT_DISTANCE_M: distance}
    quality = {key: Quality(1, 1) for key in ("permeability", "water_points")}
    e = evaluate(
        settings.model, InputGrids(values, {V.PERMEABILITY_CLASS: categories}), quality, distance
    )
    values.update({V.INDEX: e.index.astype("f4"), V.CONFIDENCE: e.confidence.astype("f4")})
    when = datetime.fromisoformat(spec["as_of"])
    source = InputSource(
        service_id="synthetic",
        publisher="Synthetic",
        attribution="Synthetic",
        retrieved_at=when,
        detail=LayerDetail(cell_m=cell),
        resolution_m=cell,
    )
    m = RegionManifest(
        region_id=name,
        name=name,
        grid="control",
        crs=w.crs,
        cell_m=cell,
        west=w.west,
        north=w.north,
        width=size,
        height=size,
        bbox=lon_lat_bounds(w.bounds, w.crs),
        built_at=when,
        bands=tuple(values),
        model=settings.model,
        validation=domain_validations([], {}),
        categories={
            V.PERMEABILITY_CLASS: tuple(
                StoredCategory(cls=c.cls, label=c.label) for c in categories
            )
        },
        sources=dict.fromkeys(quality, source),
        distance_cap_m=settings.parcel.buffer_m,
        quality={k: CriterionQuality(resolution=1, age=1) for k in quality},
    )
    write_region(root, m, values)
    return w, values[V.INDEX]


def check_exports(root, settings, w, index):
    service = ExportService(settings, SimpleNamespace(root=root), Mock(), Mock())
    figures = service._maps("a")
    figure = next(f for f in figures if f.layer.variable == V.INDEX)
    require(figure.bounds == w.bounds)
    pixels = np.asarray(Image.open(io.BytesIO(figure.png)).convert("RGBA"))
    require(np.array_equal(pixels[:, :, 3] > 0, np.isfinite(index)))
    path = root / "export.tif"
    opts = settings.report.pack
    write_cog(path, {"index": index}, w.transform, w.crs, opts.cog_blocksize, opts.cog_compress)
    bands, transform, crs = read_bands(path, ["index"])
    require(
        transform == w.transform
        and crs == w.crs
        and np.array_equal(bands["index"], index, equal_nan=True)
    )
    return pixels


async def check(root, settings, spec):
    world = spec["world"]
    layer = settings.national.tiles.layer("potential-index")
    colours = [bytes.fromhex(c[1:]) for c in layer.colours]
    reports = []
    for order, high in [("single", True), ("high_first", True), ("low_first", False)]:
        folder = root / order
        output = settings.national.build.output_path(folder)
        w, index = stack(output, settings, spec, "a", high)
        if order != "single":
            stack(output, settings, spec, "b", not high)
        exports = check_exports(output, settings, w, index)
        for size in world["check_sizes"]:
            zooms = world["check_zooms"]
            tiles = settings.national.tiles.model_copy(
                update={
                    "tile_size": size,
                    "min_zoom": min(zooms),
                    "max_zoom": max(zooms),
                    "layers": [layer],
                }
            )
            national = settings.national.model_copy(update={"tiles": tiles})
            config = settings.model_copy(update={"national": national})
            builder = NationalBuilder(Mock(), config, Mock(), folder)
            with ThreadPoolExecutor(max_workers=1) as pool:
                await builder.render(pool)
            service = NationalMapService(config, folder)
            try:
                for kind, k in [
                    ("hole", (w.height // 2, w.width // 2)),
                    ("no_data", (1, 1)),
                    ("west", (3, 3)),
                    ("east", (3, w.width - 4)),
                ]:
                    row, col = k
                    xy = w.transform @ (col + 0.5, row + 0.5)
                    point = transform_xy(*xy, w.crs, "EPSG:4326")
                    other = transform_xy(*point, "EPSG:4326", "EPSG:25829")
                    require(w.cell_of(*transform_xy(*other, "EPSG:25829", w.crs)) == k)
                    try:
                        tap = (await service.explain(*point)).estimate
                    except NationalError as error:
                        require(error.failure == NationalFailure.OUTSIDE_BUILT_AREA)
                        tap = None
                    if tap is None:
                        require(np.isnan(index[k]) and exports[k][3] == 0)
                        expected = None
                    else:
                        require(np.float32(tap.score) == index[k])
                        if high:
                            require(tap.score in layer.breaks)
                        expected = colours[int(np.digitize(tap.score, layer.breaks))]
                        require(bytes(exports[k][:3]) == expected)
                    for z in zooms:
                        ((tx, ty),) = tiles_covering((*point, *point), z)
                        png = await service.tile(layer.id, z, tx, ty)
                        px, py = ~tile_transform(z, tx, ty, size) @ transform_xy(
                            *point, "EPSG:4326", "EPSG:3857"
                        )
                        pixel = (
                            Image.open(io.BytesIO(png)).convert("RGBA").getpixel((int(px), int(py)))
                        )
                        actual = bytes(pixel[:3]) if pixel[3] else None
                        if order == "single" or tap is None:
                            require(expected == actual)
                        reports.append(
                            {
                                "order": order,
                                "probe": kind,
                                "zoom": z,
                                "size": size,
                                "tap_class": colours.index(expected) if expected else None,
                                "tile_class": colours.index(actual) if actual else None,
                                "agree": expected == actual,
                            }
                        )
            finally:
                service.close()
    return {
        "samples": reports,
        "report_and_cog": "matched",
        "round_trip": "matched",
        "mismatches": sum(not r["agree"] for r in reports),
    }
