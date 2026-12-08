# Session 19 — Evidence of past water

Model and effort: Opus 5.5, high.

## Goal

For any area the app shows where people once named or drew water: the places in IGN's
Nomenclátor (NGBE) whose names hold fuente, pozo, noria, charca, laguna, aljibe, manantial
or nacimiento, as points with their name, kind, source and date; IGN's historical maps
(first edition of the MTN50, 1875–1968, and the cartographic drafts, 1870–1950), on which
springs and wells are drawn; and the 1956–57 American flight, to compare with today's
orthophoto. All of it is context first. Then the distance to the nearest named water is
tried as a criterion per hydrogeological domain in the manner of decision 0041: it enters
a domain only where the paired bootstrap gain in AUC has its lower bound above 0.

## Read

- `docs/MASTER_PLAN.md` §§ 1–4.3.
- Decisions 0021, 0041, 0047.
- `docs/knowledge/ign-cnig.md`, `docs/knowledge/nationwide-inputs.md`.

## Build

1. Verify live first: the NGBE WFS (a name filter with a box, paging, its output formats
   and coordinates), the historical WMS services (layers, EPSG:3857, CORS, GetFeatureInfo)
   and each one's terms. Record them in `docs/knowledge/ign-cnig.md`.
2. Catalogue the services in `config/defaults/sources.yaml` with their terms; offline only
   where the terms allow storing.
3. The words, the kinds of place left out (a town or road named after a spring is not one)
   and the page size in `config/`.
4. Context layers in a new panel group: the three historical rasters (a tap gives the
   sheet's or flight's year), and the area's named-water points on the detailed map (a tap
   gives name, kind, source and date).
5. A gated criterion (`admission: validated`) on the distance to the nearest named water,
   on the national and detailed grids; the validation of the national build tries it per
   domain beside the vegetation.
6. Run the trial live on one province and record per domain whether it entered.

## DO NOT BUILD

- Recognition of symbols or text on scanned maps (no vectorising of historical maps).
- Anything generative.
- Any weight for the names outside the trial: no domain admits the criterion by default.
- Names from an uncatalogued source.

## Done when

- `make check` is green, the detailed map of an area shows its named-water points and the
  three historical layers, and `subphora national build --region <province>` reports per
  domain whether the past-water criterion entered.

Copyright (c) 2026 Almoon-D. All rights reserved.
