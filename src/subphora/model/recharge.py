# Copyright (c) 2026 Almoon-D. All rights reserved.
"""How much rain soaks down under a land (decision 0076).

- ``yearly_figures`` turns a cell's years into what the files keep: their mean, a dry year and
  how many reach the mean. Few do where a handful of wet years bring most of the water.
- ``area_recharge`` adds the cells of a land. Averaging neighbouring cells' dry years and good
  years instead of adding the cells year by year changes little: over 3,967 squares of up to
  2.5 km, the dry year by 0.1 % of the mean (2 % at most in 95 of 100 squares) and the good
  years by 0.1 of every 10 (0.4).
"""

from typing import Any

import numpy as np
from numpy.typing import NDArray

from subphora.config.recharge import RechargeSettings
from subphora.domain.potential import InputSource
from subphora.domain.recharge import AreaRecharge, RechargeMarginOf, RechargeUnknown

type _Floats = NDArray[np.floating[Any]]

_MM_PER_M = 1000


def yearly_figures(years: _Floats, dry_share: float) -> tuple[_Floats, _Floats, _Floats]:
    """The mean, the dry year and the number of years that reach the mean, over the first
    axis; NaN where a year is missing."""
    mean = years.mean(axis=0)
    dry = np.quantile(years, dry_share, axis=0)
    good = np.where(np.isnan(mean), np.nan, (years >= mean).sum(axis=0))
    return mean, dry, good


def area_recharge(
    mean_mm: _Floats,
    dry_mm: _Floats,
    good_years: _Floats,
    area_m2: float,
    settings: RechargeSettings,
    source: InputSource,
) -> AreaRecharge:
    """The recharge of a land of ``area_m2`` from the figures at its cells (all of one size),
    NaN where the model has none."""
    if not len(mean_mm) or np.isnan(mean_mm).all():
        return AreaRecharge(state="unknown", reason=RechargeUnknown.NO_DATA)
    counted = mean_mm > 0
    share = float(counted.mean())
    if share == 0:
        return AreaRecharge(state="unknown", reason=RechargeUnknown.OUTSIDE_AQUIFERS)
    mean = float(mean_mm[counted].mean())
    cubic_metres = area_m2 * share / _MM_PER_M
    margin = settings.margin
    return AreaRecharge(
        state="estimated",
        mean_m3=mean * cubic_metres,
        dry_m3=float(dry_mm[counted].mean()) * cubic_metres,
        dry_share=settings.dry_share,
        good_share=float(good_years[counted].mean()) / settings.years,
        mean_mm=mean,
        counted_share=share,
        from_year=settings.first_year,
        to_year=settings.last_year,
        margin=RechargeMarginOf(factor=margin.factor, holds=margin.holds),
        source=source,
    )
