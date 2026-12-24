# 0053 — The depth's range is set by piezometers held out, not by judgement

- Date: 2026-12-24 · Status: accepted · MASTER_PLAN §4.3; amends 0031
- Decision: each imported piezometer is estimated from the others of its body and compared
  with its own level (`subphora piezometry check`). 0031's range (seasonal + 2 m/km) held
  the real level 46 % of the time (3,180 piezometers). The half-range is now seasonal + the
  neighbours' weighted standard deviation + 3 m + 7 m/km to the nearest: 80 %, at the price
  of a median half-range of 19 m instead of 5. Those at one spot are averaged alike.
- Rejected: 90 % (too wide to use); kriging (levels jump between aquifers of one body, which
  no variogram of it describes); hiding the depth where neighbours conflict.

Copyright (c) 2026 Almoon-D. All rights reserved.
