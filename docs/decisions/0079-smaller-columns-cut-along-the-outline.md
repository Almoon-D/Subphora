# 0079 — The 3D block has smaller columns, cut along the outline

- Date: 2027-01-01 · Status: accepted · owner request; amends 0051 (40 columns a side, whole at the edge)
- Decision: up to 80 columns a side, each still at least as wide as the section's (25 m); with "only
  inside" ticked, a column the outline crosses is cut along it, in four strips.
- Measured on a farm of 3.1 km: 39 m columns instead of 78; the block takes 8 s instead of 3 to
  compute and 1.0 MB instead of 0.3 to send; 120 a side would take 18 s and 2.1 MB.
- Turning it weighs about the same (software drawing; the water a seventh more): cells of a column
  that look alike are one box, and the nearest boxes are drawn first.
- Smaller columns follow the 5 m relief and the maps better; there are no more boreholes behind
  them, nothing is interpolated between them, and the block says so.

Copyright (c) 2026 Almoon-D. All rights reserved.
