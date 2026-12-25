# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Which rain a piezometer's level follows (decision 0071).

The rain that soaks down to the aquifer each month (the recharge of the national water-resources
model) fills a reservoir that empties a little every month: one that empties in a few months
remembers only the last rains, one that takes years remembers them all. The level is set against
reservoirs of several speeds, beside a straight trend. It follows the rain when the best
of them explains enough of it and, fitted on the first years alone, still goes with the level in
the later ones; its speed then says whether the water is of the recent rains or a
reserve of years.
"""

import numpy as np
from numpy.typing import NDArray

from subphora.config.rain_memory import RainMemorySettings
from subphora.domain.drought import RainMemory

type _Floats = NDArray[np.float64]


def reservoir(recharge: _Floats, months: int, warm_up: int) -> _Floats:
    """The water left each month in a reservoir filled by ``recharge`` that empties to 37 % in
    ``months``; it starts at the balance of its first ``warm_up`` months."""
    kept = float(np.exp(-1 / months))
    level = float(recharge[:warm_up].mean()) / (1 - kept)
    levels = np.empty(len(recharge), dtype=np.float64)
    for index, filled in enumerate(recharge):
        level = level * kept + float(filled)
        levels[index] = level
    return levels


def _fit(design: _Floats, values: _Floats) -> tuple[_Floats, float]:
    """The least-squares coefficients and the sum of the squares left."""
    solution = np.linalg.lstsq(design, values, rcond=None)[0]
    return np.asarray(solution), float(((values - design @ solution) ** 2).sum())


def rain_memory(
    months: NDArray[np.int64],
    values: _Floats,
    recharge: _Floats,
    first_month: int,
    settings: RainMemorySettings,
) -> RainMemory | None:
    """What a series of monthly levels follows; ``recharge`` is that of its place, month by
    month from ``first_month`` (months counted from year 0, as ``months``). None when too
    few months have both, or the place has no recharge."""
    if np.isnan(recharge).any() or recharge.sum() <= 0:
        return None
    index = months - first_month
    both = (index >= settings.warm_up_months) & (index < len(recharge))
    index, levels = index[both], values[both]
    if len(index) < settings.min_months or np.ptp(levels) == 0:
        return None
    ones = np.ones(len(index))
    time = (index - index.mean()) / len(index)
    learned = index < index[int(len(index) * settings.learned_share)]
    _, unexplained = _fit(np.column_stack((ones, time)), levels)
    explained, speed = 0.0, None
    least, later = np.inf, 0.0
    for candidate in settings.reservoirs_months:
        water = reservoir(recharge, candidate, settings.warm_up_months)[index]
        if np.ptp(water) == 0:
            continue
        water = (water - water.mean()) / water.std()
        solution, left = _fit(np.column_stack((ones, time, water)), levels)
        if solution[2] > 0 and 1 - left / unexplained > explained:
            explained, speed = 1 - left / unexplained, candidate
        alone = np.column_stack((ones, water))
        solution, left = _fit(alone[learned], levels[learned])
        if solution[1] > 0 and left < least and np.ptp(levels[~learned]) > 0:
            least = left
            later = float(np.corrcoef(alone[~learned] @ solution, levels[~learned])[0, 1])
    if speed is None or explained <= settings.follows.explained or later <= settings.follows.later:
        return RainMemory.NOT_RAIN
    return RainMemory.RECENT if speed <= settings.recent_months else RainMemory.YEARS
