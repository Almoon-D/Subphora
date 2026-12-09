# 0050 — Farms: named groups of parcels, proposed by adjacency, never by owner

- Date: 2026-12-09 · Status: accepted · MASTER_PLAN §2, §3 Privacy, §4.1; 0010, 0040
- Decision: a farm is a name and its 14-character references, kept in `data/farms/`
  (SQLite, like the wells). Opened, its parcels' outlines make one area of interest
  (origin `farm`), so the detailed map, legal status and report need no change. A pasted
  list is grouped by which parcels lie within `adjacency_gap_m` (12 m) of each other, a
  chain counting: in rural cadastre tracks and streams are parcels of their own (9xxx).
- Owner (titular) data is protected (TRLCI arts. 51-53): no public service returns it, so
  a grouping states `owner: not_evaluated`. The owner lists their own parcels in the Sede
  Electrónica; pre-grouping other people's land by owner needs their written consent.
- Rejected: WFS `GetNeighbourParcel` per parcel (more requests, and it cannot bridge a
  track); grouping by shared track parcel (a road links unrelated farms); shapely.

Copyright (c) 2026 Almoon-D. All rights reserved.
