# 0063 — Old wells give the depth where no piezometer is near

- Date: 2026-12-25 · Status: accepted · MASTER_PLAN §4.3; amends 0031
- Decision: with no piezometer of the body within 5 km, the depth is the weighted median of the
  nearest wells of IGME's inventory that have a dated level (at least 3, up to 8 within 5 km, read
  one by one from EPOS), moved to the spot's height. The app says how many, how near and their
  years, and that the water may have dropped since. A piezometer always comes first.
- Evidence (`subphora piezometry check-old-wells`): on 290 piezometers, median error 5.6 m, the
  level held 79 % of the time; on 127 others, not used to set the range, 5.2 m and 82 %.
- Rejected: mixing them with a far piezometer (better on 95 cases, not enough to tell);
  correcting for the years passed (the water lies some 2 m deeper now, but far from evenly).

Copyright (c) 2026 Almoon-D. All rights reserved.
