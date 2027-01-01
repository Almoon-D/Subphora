# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The rain that soaks down under a land (decision 0076): read from the files kept in
``config/defaults/recharge/``, and ``subphora recharge build``, which writes one of them again
from the monthly grids of the national water-resources model."""

from collections.abc import Callable
from datetime import UTC, datetime, time
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from subphora.config import Settings
from subphora.config.recharge import RechargeSettings
from subphora.domain.potential import InputSource
from subphora.domain.recharge import AreaRecharge, RechargeUnknown
from subphora.geo.grid import GridWindow
from subphora.geo.raster import (
    Resampling,
    empty,
    read_bands,
    warp_into,
    write_counts,
)
from subphora.model.recharge import area_recharge, yearly_figures
from subphora.services.rain_memory import monthly_files

_MONTHS = 12


def recharge_source(settings: Settings) -> InputSource:
    recharge = settings.recharge
    service = settings.sources.service(recharge.service)
    return InputSource(
        service_id=service.id,
        publisher=service.publisher,
        attribution=service.attribution,
        retrieved_at=datetime.combine(recharge.read_on, time(), UTC),
        detail=recharge.detail,
        resolution_m=recharge.detail.cell_m,
    )


def recharge_of(
    window: GridWindow,
    inside: NDArray[np.bool_],
    area_m2: float,
    settings: RechargeSettings,
    source: InputSource,
    config_dir: Path,
) -> AreaRecharge:
    """The recharge of the land that fills the cells ``inside`` of the window, from the first
    file with a value there."""
    for grid in settings.files:
        figures = []
        for band in read_bands(settings.path(config_dir, grid)):
            target = empty(window)
            warp_into(
                target,
                window,
                band.data,
                band.transform,
                band.crs,
                band.nodata,
                Resampling.nearest,
            )
            figures.append(target[inside])
        mean, dry, good = figures
        found = area_recharge(mean, dry, good, area_m2, settings, source)
        if found.reason is not RechargeUnknown.NO_DATA:
            return found
    return AreaRecharge(state="unknown", reason=RechargeUnknown.NO_DATA)


def build(
    folder: Path, grid: str, settings: Settings, config_dir: Path, say: Callable[[str], None]
) -> Path:
    """Write a grid's file from the monthly grids unpacked in ``folder``; raises ValueError
    when they miss a month of the years counted."""
    recharge = settings.recharge
    files = monthly_files(folder, settings)
    starts = settings.piezometry.drought.year_starts
    years = []
    transform = None
    for year in range(recharge.first_year, recharge.last_year):
        first = year * _MONTHS + starts - 1
        total: NDArray[np.float32] | None = None
        for month in range(first, first + _MONTHS):
            if month not in files:
                raise ValueError(f"{month // _MONTHS}-{month % _MONTHS + 1} is not in {folder}")
            band = read_bands(files[month], recharge.files[grid].crs)[0]
            transform = band.transform
            values = np.where(band.data == band.nodata, np.nan, band.data).astype(np.float32)
            total = values if total is None else total + values
        if total is not None:
            years.append(total)
        say(f"{year}-{year + 1}")
    if transform is None:
        raise ValueError("no year is asked for")
    mean, dry, good = yearly_figures(np.array(years), recharge.dry_share)
    # Whole millimetres, which is more than the model can tell; a little is never none.
    mean = np.where(mean > 0, np.maximum(np.round(mean), 1), mean)
    path = recharge.path(config_dir, grid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        write_counts(
            [mean, np.minimum(np.round(dry), mean), good], transform, recharge.files[grid].crs
        )
    )
    return path
