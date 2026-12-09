# Session 22 — The ground under the parcel in 3D

Model and effort: Opus 5.5, high.

## Goal

The owner asked (2026-12-09) for a 3D picture of what we believe lies under a parcel, to
turn and cut on a phone, even if approximate. Session 18's 3D view tilts the relief; this
one builds the block of ground under a finished detailed map: the interpretive
cross-section of §4.4 repeated on parallel lines across the area, with each cell's unit
and confidence, "unknown" below the evidence, session 07's water table and session 21's
trend as a scenario, and the soil at the centre. It says throughout that it is an
interpretation.

## Read

- `docs/MASTER_PLAN.md` §§ 4.1, 4.3, 4.4.
- Decisions 0033, 0047, 0049.

## Build

1. `GET /api/parcel/{id}/block`: west-to-east sections across the area's outline box
   (widened to a least side, refused past a largest side, columns capped; all in
   `config/defaults/section.yaml` → `block`), one download for the whole box, each column
   with its rows, its confidence, the water table, its trend and whether it lies inside
   the outline; the public boreholes in the box; what the block lacks.
2. "Ver el subsuelo en 3D" on the detailed map opens it over the whole screen: three.js,
   loaded on demand; turn, pinch, cut from the north and the east, depth, vertical
   exaggeration, colour by unit or confidence, the water table now or in 10 and 20 years
   "if the trend continues", a tap explains a cell; without WebGL2 it says so.
3. Unit, API and browser tests (phone included).

## DO NOT BUILD

- Interpolation between lines or a geostatistical model; a surface the evidence does not
  reach; faults drawn in depth (their dip is not mapped).
- Soil per column (SoilGrids is 250 m; the centre's profile is shown), the block in the
  report or the export pack, grouping parcels into a farm (another thread).

## Done when

- `make check` is green and a finished detailed map opens its block, which turns and cuts
  in the browser and on a phone.

Copyright (c) 2026 Almoon-D. All rights reserved.
