# 0048 — Evidence of past water: names as a tried criterion, old maps to look at

- Date: 2026-12-08 · Status: accepted · MASTER_PLAN §4.3; 0021, 0041, 0047
- Decision: the places of IGN's Nomenclátor whose names hold fuente, pozo, noria, charca,
  laguna, aljibe, manantial or nacimiento as a whole word, without towns, roads and
  administrative units named after them, read by a name filter in GML tiles of 0.5° each
  checked against its hits count (the WFS counts rows, not places). They are points on the
  detailed map and the distance to the nearest is a criterion with `admission: validated`,
  tried per domain like the vegetation. The first-edition MTN50, the drafts and the 1956-57
  American flight are WMS layers to look at; springs drawn on them are not extracted.
- Rejected: GeoJSON and paging (rows repeat, pages are lost); every name with the word
  inside it; vectorising symbols on scanned sheets; a weight for the names everywhere.
- Almería (2026-12-08): it entered 1 of 4 validated domains (AUC +0.009).

Copyright (c) 2026 Almoon-D. All rights reserved.
