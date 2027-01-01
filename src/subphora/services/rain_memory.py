# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``subphora piezometry rain-memory``: which rain each piezometer's level follows (decision
0072), from the monthly recharge grids of the national water-resources model unpacked in a
folder. It gives the measured part of ``config/defaults/rain_memory.yaml``; the grids (some
2 GB) are only needed to measure it again.
"""

import re
import textwrap
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from subphora.config import Settings
from subphora.domain.drought import RainMemory
from subphora.geo.grid import transform_points
from subphora.geo.raster import sample_file
from subphora.model.drought import monthly_levels
from subphora.model.rain_memory import rain_memory
from subphora.services.piezometry import read_series

_LON_LAT = "EPSG:4326"
_MONTHS = 12
_WIDTH = 96


def monthly_files(folder: Path, settings: Settings) -> dict[int, Path]:
    """The unpacked monthly grids by month (counted from year 0); raises ValueError when the
    folder holds none or misses a month between its first and its last."""
    grids = settings.rain_memory.grids
    named = re.compile(grids.name)
    found = {
        int(match["year"]) * _MONTHS + int(match["month"]) - 1: path
        for path in folder.rglob("*")
        if (match := named.fullmatch(path.name)) is not None
    }
    if not found:
        raise ValueError(f"no monthly grid in {folder} is named like {grids.name}")
    first, last = min(found), max(found)
    if len(found) != last - first + 1:
        raise ValueError(f"{last - first + 1 - len(found)} months are missing in {folder}")
    return found


def read_recharge(
    folder: Path, points: list[tuple[float, float]], settings: Settings
) -> tuple[int, NDArray[np.float64]]:
    """The first month (counted from year 0) and the recharge of every month at each point
    (lon, lat); raises ValueError when the folder's grids are none or miss a month."""
    found = monthly_files(folder, settings)
    first, last = min(found), max(found)
    placed = transform_points(points, _LON_LAT, settings.rain_memory.grids.crs)
    return first, np.array([sample_file(found[month], placed) for month in range(first, last + 1)])


def measure(
    folder: Path, settings: Settings, root: Path, say: Callable[[str], None]
) -> dict[RainMemory, list[str]]:
    """The codes of the piezometers of each kind. A code that two stations share, or that
    holds a space (``as_config`` writes them apart by spaces), names none of them: left out."""
    read = read_series(settings, root)
    times = Counter(station.code for station in read)
    series = [s for s in read if times[s.code] == 1 and " " not in s.code]
    say(f"{len(series)} piezometers; reading the monthly grids")
    first, recharge = read_recharge(folder, [(s.longitude, s.latitude) for s in series], settings)
    say(f"{len(recharge)} months of recharge")
    kinds: dict[RainMemory, list[str]] = defaultdict(list)
    for index, station in enumerate(series):
        months, values = monthly_levels(station.levels, settings.piezometry.drought)
        kind = rain_memory(months, values, recharge[:, index], first, settings.rain_memory)
        if kind is not None:
            kinds[kind].append(station.code)
    return kinds


def as_config(kinds: dict[RainMemory, list[str]]) -> str:
    """``rain_memory.piezometers``, to paste there."""
    lines = ["piezometers:"]
    for kind in RainMemory:
        lines.append(f"  {kind.value}: >-")
        codes = " ".join(sorted(kinds.get(kind, [])))
        lines += textwrap.wrap(
            codes,
            _WIDTH,
            initial_indent="    ",
            subsequent_indent="    ",
            break_on_hyphens=False,
            break_long_words=False,
        )
    return "\n".join(lines)
