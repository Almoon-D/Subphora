# Session 18 — Soil profile, soil water and the 3D view

Model and effort: Opus 5.5, high.

## Goal

For any area the app shows: the soil profile to 2 m at SoilGrids' six depths (clay, sand,
silt, organic carbon, bulk density, coarse fragments), each value with its Q0.05–Q0.95
range; the plant-available water per layer and for the whole profile in mm (Saxton &
Rawls 2006), with a range carried from the quantiles; where surface water gathers (the
existing wetness and drainage layers, plus JRC Global Surface Water occurrence if its
terms allow); and a 3D view: MDT05 terrain with vertical exaggeration, the layers draped
on it and, at a tapped point, the soil profile as a block with the geological unit below
2 m drawn as in the cross-section (interpretation; unknown below the evidence). All of it
is context: the index does not change.

## Read

- `docs/MASTER_PLAN.md` §§ 1–4.4.
- Decisions 0006, 0029, 0041.
- `docs/knowledge/soil.md` (ISRIC) and `docs/knowledge/ign.md`.

## Build

1. Verify live first: SoilGrids' WCS for every property, depth and quantile, and JRC GSW's
   files and terms. Record what you find in `docs/knowledge/`.
2. Add the services to `config/defaults/sources.yaml` with their terms.
3. Read SoilGrids on its own 250 m grid, never resampled.
4. Coefficients in `config/` with their source; tests reproduce the paper's values.
5. API and a "Perfil del suelo" panel: bars, the water in mm with its range, the source.
   The per-area report and the professional pack include it.
6. A layer "Agua útil del suelo (0-2 m)" with its legend.
7. 3D: a MapLibre raster-dem the server encodes from the cached MDT05 window; a pitch
   control; the exaggeration in `config/`; works on a phone; falls back to 2D without
   WebGL2.
8. All of it is context: the index does not change.

## DO NOT BUILD

- Anything generative.
- A 3D geological model below the evidence.
- "Underground streams".
- Mineral prediction.
- Soil data from an uncatalogued source.

## Done when

- `make check` is green and, on the dev server, a tap on the Antequera plain
  (37.045, -4.650) shows six layers to 2 m with the water in mm and its range, and the 3D
  control tilts the detailed map with its layers draped.

Copyright (c) 2026 Almoon-D. All rights reserved.
