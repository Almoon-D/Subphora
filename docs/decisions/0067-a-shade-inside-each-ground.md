# 0067 — Zones are shaded by height inside each ground, and change colour between grounds

- Date: 2026-12-25 · Status: accepted · owner request, amends how 0060 is drawn
- Context: a flat colour per zone hid up to 27 m of height inside one zone of a real farm, and
  drew a jump between two zones of one ground, where 0060 only cuts a height that rises evenly.
- Decision: each ground has its own colour ramp (`comparison.layer.ramps`), shaded by height with
  no jump: dark is the lowest, where the water is usually shallower. Another ground is another
  colour. A thin line parts the zones, so they are told apart without telling colours. The key
  says that a darker shade is not more water. Order, zones and candidates do not change.
- Rejected: one ramp over the whole farm (a blend between two grounds that nobody measured, and
  heights compared across them, which 0060 does not); a shade inside each zone alone (an edge
  where the ground has none); shading by the index (it does not tell a farm's spots apart).

Copyright (c) 2026 Almoon-D. All rights reserved.
