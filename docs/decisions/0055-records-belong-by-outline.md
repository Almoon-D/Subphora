# 0055 — A field record belongs to an area by its outline, not its box

- Date: 2026-12-24 · Status: accepted · MASTER_PLAN §4.6, hard rule 6; amends 0038
- Decision: the report and pack take the records and wells inside the outline (each parcel's,
  less its holes) or within 10 m of it (`report.yaml: outline_margin_m`, a phone's usual
  error), and records guided to one of the area's spots. The rest of the box may be a
  neighbour's land: left out, with their number in the report and a line in the pack. The
  GeoPackage's `area` layer gives each part its own area beside the total.
- Rejected: a screen to pick records one by one (the rule covers the case; the owner can
  guide a record to a spot); keeping them with a mark (they would still leave the house).

Copyright (c) 2026 Almoon-D. All rights reserved.
