# 0045 — Recent rainfall at AEMET's stations; the vegetation anomaly at 10 m where admitted

- Date: 2026-11-28 · Status: accepted · MASTER_PLAN §4.3 (Criteria); 0003, 0041
- Decision: `subphora national rainfall` reads, with the owner's key, each AEMET station's
  monthly totals of the last hydrological year (October-September) and its normal (row 13
  and its years), drawn as points by percent of normal. A month not published leaves the
  year uncomputed; a normal under `min_normal_years` is not used. Context only.
- The detailed map reads the national composite again over its window at the bands' 10 m,
  with a finer irrigation mask, only where the national validation admitted the criterion
  near the area; elsewhere nothing is read and it says "not admitted".
- Rejected: a rainfall grid between stations (interpolation); summing daily values
  ourselves; reading the 10 m vegetation where it does not count.

Copyright (c) 2026 Almoon-D. All rights reserved.
