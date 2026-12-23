# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Notebook probe 2 at a frozen date, exclusively through in-memory HTTP transports."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from subphora import __version__
from subphora.services.areas import AreaService
from subphora.services.layers import LayerService
from subphora.services.legal import LegalService
from subphora.services.national import NationalBuilder, resolve_region
from subphora.services.parcel import ParcelMapService
from subphora.services.parcel_compute import compute_parcel
from subphora.sources import CatalogueClient
from subphora.store import FileCache
from tests.national_support import FakeSpain
from tests.parcel_support import point_area, write_levels

from .replay import load, require


async def disc(root: Path, settings, spec, *, national, levels):
    case = spec["disc"]
    area = point_area(*case["centre"])

    def clock():
        return datetime.fromisoformat(spec["as_of"])

    cache = FileCache(root / "parcel-cache", clock)
    with ThreadPoolExecutor(max_workers=2) as pool:
        if national:
            spain = FakeSpain(wells=case["spacing_m"])
            async with CatalogueClient(settings.sources, __version__, spain.transport()) as client:
                builder = NationalBuilder(
                    client,
                    settings,
                    FileCache(root / "national-cache", clock),
                    root,
                    clock,
                    spain.read_band,
                )
                built = await builder.build(resolve_region(settings, case["national_box"]), pool, 2)
                require(len(built.built) == 1)
        if levels:
            write_levels(settings, root)
        spain = FakeSpain(whole_body=True)
        async with CatalogueClient(settings.sources, __version__, spain.transport()) as client:
            areas = AreaService(client, settings, cache, clock)
            layers = LayerService(client, settings, cache, areas, clock)
            legal = LegalService(layers, settings, clock)
            service = ParcelMapService(
                client, settings, cache, root, pool, legal, clock, spain.read_band
            )
            job = await service._prepare(service.plan(area))
            analysis = await asyncio.to_thread(compute_parcel, job)
            await service._assessed(analysis, area.region_code)
    (root / "area.json").write_text(area.model_dump_json())
    return await asyncio.to_thread(load, root, settings, national=national, levels=levels)
