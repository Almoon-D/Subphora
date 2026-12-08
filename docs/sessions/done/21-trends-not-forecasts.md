# Session 21 — Trends, not forecasts

Model and effort: Opus 5.5, high.

## Goal

Each piezometer with a long enough level series carries the trend and seasonality of its
water table, with a bootstrap interval, computed after removing the readings its source
marks as taken while pumping (or doubtful). Each candidate spot shows, beside its depth
estimate, the depth to water in 10 and 20 years "if the last N years' trend continues": a
scenario with its range, the series' length and how many of its piezometers have a trend,
never a prediction. "Not enough years" (a threshold in `config/`) is an explicit state.

## Read

- `docs/MASTER_PLAN.md` §4.3 (Depth and cost).
- Decisions 0031, 0043, 0044.
- `docs/knowledge/water-authorities.md` (National level series).

## Build

1. Find how each imported source marks readings taken while pumping (columns, notes or
   cell colours) and record it in `docs/knowledge/water-authorities.md`.
2. Leave those readings out of the level summary and the trend, and the same piezometer's
   national reading of the day (or month) a basin file marks; count what was left out.
3. Per piezometer, on monthly means over the last `window_years`: a linear trend with an
   annual harmonic, its interval from a moving-block bootstrap of the residuals (block,
   samples, seed and level in `config/`); "not enough years", "too few months" or "too
   old" otherwise. Stored with the imported levels.
4. Per candidate: the scenario at the horizons in `config/` (at most 20 years), from the
   trends of the piezometers its depth uses, weighted as the depth weights them.
5. The candidate panel shows it beside the depth; `subphora piezometry trend <code>`
   prints one piezometer's trend.

## DO NOT BUILD

- Extrapolation beyond 20 years, climate projections, any trend for geology or materials.
- The EGMS vertical trend (it waits on VERIFY-LIVE(egms-*), session 20).
- A forecast model of any kind (no rainfall or pumping drivers).

## Done when

- `make check` is green, `subphora piezometry import` reports how many piezometers have a
  trend, `subphora piezometry trend <code>` prints one, and a candidate spot shows its
  10- and 20-year scenario or why there is none.

Copyright (c) 2026 Almoon-D. All rights reserved.
