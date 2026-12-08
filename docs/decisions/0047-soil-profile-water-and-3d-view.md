Copyright (c) 2026 Almoon-D. All rights reserved.
# 0047 — Soil profile, available water and the 3D view, as context

- Date: 2026-12-08 · Status: accepted · MASTER_PLAN §§ 4.1, 4.3; 0006, 0029, 0041
- SoilGrids is read on its own 250 m Homolosine grid (WCS `SUBSET=X/Y`, no output CRS; a
  4326 output is resampled). The detailed map reads all 108 coverages (6 properties × 6
  depths × 3 quantiles) at ISRIC's 1 request/s (about 2 min, cached a year) and keeps the
  stack per area, so a tap is answered at once. 0 in SoilGrids means no soil.
- Available water: Saxton & Rawls (2006) with the density adjustment, less the stones;
  coefficients in `config/defaults/soil.yaml`. Its range is the min/max over every
  quantile corner: a bound, not a probability interval.
- Surface water: JRC GSW occurrence (CC BY 4.0). 3D: Terrarium tiles from the area's MDT05
  window; below 2 m the column shows only the MAGNA unit (interpretation). None of it
  enters the index.
