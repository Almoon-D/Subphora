# Roadmap session log: sessions 00 to 03

Moved from `docs/ROADMAP.md` → Session log, newest first.

### 03 — Owner ruling: regional detail, national baseline (2026-11-24, version 0.3.2)

- Landed: decision 0023 (a regional service is used where it qualifies, the national one
  stays as baseline and fallback); prompt `03b-regional-detail.md`, next before 04;
  MASTER_PLAN §3 reworded.

### 03 — Owner ruling: the same product everywhere (2026-11-24, version 0.3.1)

- Landed: decision 0022 (no regional layers, every basin's rules, no region in prompts);
  the two REDIAM layers out of the map, GEODE in; the proxy draws only ArcGIS exports and
  the MapServer GML parser is gone with REDIAM; MASTER_PLAN §3 and §4.5 reworded.
- Live: a tap at 17 points, one per region, Canaries, Balearics and Melilla included: every
  national layer answers everywhere, except MAGNA lithology in parts of Tenerife (GEODE
  covers it) and groundwater bodies where no body is mapped (correct).
- Prompt edits: 09 (rules for every district and regional water law; no region named).

### 03 — Official water and geology layers (2026-11-24, version 0.3.0)

- Landed: the layer catalogue in `map.yaml` (3 base maps, the cadastre, 17 water, geology
  and soil layers) served by `/api/map`; `/api/layers/{id}/tiles` (proxy for REDIAM and the
  lithostratigraphic map, via its ArcGIS export) and `/api/layers/{id}/info` (GetFeatureInfo
  in GeoJSON, ArcGIS XML or MapServer GML, field allowlist); the panel with toggles,
  opacity, legends, zoom and coverage notes, sources; the base-map switch; tap results;
  5 catalogue entries (MITECO status WMS, rivers, springs; IGME water points; SoilGrids
  WMS); decision 0021.
- Live (`make dev`): every layer drawn and tapped over real services; MAGNA dip read by tap.
  `DPH_Estimado` draws "Zona de Policía" polygons where the SNCZI has studied the river (the
  prompt said no service draws it); SoilGrids' GetFeatureInfo answers no value; MAGNA's
  legends are symbol codes.
- Prompt edits: 04 (a map click already belongs to the tap; drawing must take it).
- VERIFY-LIVE: none new.

### 02 — Owner rulings: TypeScript 7.1, no Google Maps (2026-11-24, version 0.2.1)

- Landed: decisions 0019 (TypeScript 7.1 for ESLint once stable, no TypeScript 6) and 0020
  (no Google Maps; supersedes 0005 and 0012); `google-map-tiles` removed from the catalogue;
  MASTER_PLAN, AGENTS.md hard rule 4, the PR template and prompts 03 and 11 reworded.
- Prompt edits: 03 (an IGN base-map switch instead of Google), 11 (no Google exclusion).

### 02 — First end-to-end slice: a cadastral reference on the map (2026-11-24, version 0.2.0)

- Landed: `subphora serve` (FastAPI) with `GET /api/parcels/{reference}` and `GET /api/map`;
  `countries/es/` (reference format, control letters checked on 7 real references, provinces
  to ISO 3166-2, CRS by location), `geo/`, `store/` (file cache), `services/`, `api/` under
  one layers contract; `web/` (Vite 8, React 19.3, MapLibre 6.19, TypeScript 7) with PNOA,
  Catastro as one image per view, the outline, Spanish catalogue; `make dev`; web checks in
  `make check` and CI; decisions 0016 (Node 26, TypeScript 7/6), 0017 (CI minutes), 0018.
- Live: Mérida, Santiago, Atocha and Tinajo (16 holes, EPSG:4083) found and drawn from
  `make dev`; Navarra refused before any call; Node 27 is alpha only; MapLibre 6 needs its
  worker URL set under Vite; its image sources take no attribution.
- Prompt edit: 03 (extend `map.yaml` and `/api/map`). AGENTS.md and MASTER_PLAN §3: Node 26.

### 01 — All basin authorities and regional water agencies (2026-11-24, version 0.1.2)

- Landed: `docs/knowledge/water-authorities.md` (all 25 districts, who manages each, what it
  publishes); 9 catalogue entries (Guadiana, Duero, Ebro, Júcar, URA, ICGC, Balearics,
  IDENA soils); probes send capabilities and samples without `Origin` and check CORS apart.
- Live: `sources check` 111 ok, 0 failed, 2 not checked. Level series exist: a national
  MITECO database (hand download, human-only form) and basin spreadsheets (Guadiana, Ebro,
  Júcar); CH Júcar's firewall rejects any request carrying `Origin`; Navarra has a 1:25,000
  soil map. Not reached: CHG, Segura, Tajo, Miño-Sil, Augas de Galicia, Canary councils.
- Prompt edit: 07 (where the levels come from). Commercial-use rows added.
- VERIFY-LIVE: piezometric-levels (rewritten), basin-terms, water-authorities-unreached.

### 01 — Owner ruling: Spain-wide product, country modules (2026-11-24, version 0.1.1)

- Landed: decision 0014; catalogue `coverage`/`coverage_excludes` in ISO 3166 codes, shown
  by `sources list`; probe samples and fixtures moved to public places across Spain; test
  area removed from MASTER_PLAN, knowledge files and prompts; `countries/es/` planned for
  session 02 (prompts 02, 04, 05, 09, 11, 16 edited for it).
- Live: `sources check` 89 ok, 0 failed, 2 not checked; Catastro has no reference in Navarra
  or the Basque Country (error 16); its WFS answers EPSG:4083 requests in EPSG:4326.
- Then (0015): no sale before the owner tests the finished project on his land; organisations
  to contact afterwards in `docs/commercial-use.md`; the brief reworded without places.

### 01 — Verify data sources, terms and legal rules (2026-11-24, version 0.1.0)

- Landed: `config/defaults/sources.yaml` (32 services, 15 hosts) with its schema;
  `src/subphora/sources/` (catalogue-only async client, per-host limits, retries, probes);
  `subphora sources check|list`; 12 knowledge files incl. `legal-groundwater.md`;
  decisions 0012 (Google Map Tiles API) and 0013 (SoilGrids).
- Live: `sources check` 89 ok, 0 failed, 2 not checked (keys) from the cloud. Catastro
  forbids tiled WMS requests, rejects curl's User-Agent and resets ~1 in 3 connections;
  REDIAM lacks CORS; IGME's 1:200,000 lithostratigraphic WMS lacks EPSG:3857; MAGNA dip is
  digital (251,654 measurements); IGN WCS serves MDT05/MDT25, not MDT02; in the Andalusian
  Mediterranean plan, 54.2 wells in bodies under preventive control need authorisation.
- Prompt edits (facts only): 02 (no tile proxy; Catastro as one untiled image), 03 (proxy
  for REDIAM and the lithostratigraphic map, soil per 0013, no zona de policía service),
  06 (MDT02 fallback), 07 (piezometric levels first), 11 (no cadastral tiles in packs);
  MASTER_PLAN §3 and §4.7 likewise.
- VERIFY-LIVE: chg-ide, piezometric-levels, basin-terms, water-authorities-unreached,
  igme-water-levels, igme-geode-download,
  cnig-mdt02-coverage, egms-terms, keyed-services.

### 00 — Owner ruling after the plan (2026-11-24, version 0.0.0)

- Landed: decision 0011 (languages kept, newest versions with Node 27, any spending needs
  approval, copyright notice in every file with a test, subsurface layers); new session 08
  (interpretive cross-section), sessions 08–15 renumbered 09–16; terrain, dip and soil layers
  added to sessions 01, 03, 05 and 06; the project description sharpened.
- Live findings: Python 3.15 binary wheels exist for rasterio, pyproj, shapely, geopandas,
  numpy, scipy, pyGIMLi and WeasyPrint `(uv pip compile --only-binary, 2026-11-24)`.

### 00 — Plan the project (2026-11-24, version 0.0.0)

- Landed: the template renamed to `subphora`; the owner's brief saved as `docs/BRIEF.md`;
  `MASTER_PLAN.md` filled; six project hard rules in AGENTS.md; decisions 0003–0010; prompts
  for sessions 01–15; proprietary licence (0009).
- Owner rulings (0003): model before legal filter; all of Spain at a coarse scale plus parcel
  detail; any cheap host; no LLM; hardware deferred to session 16; deployment after the report.
- Live findings: none recorded as knowledge; Google's Map Tiles policy appears to allow
  third-party renderers and forbids offline use, and OhmPi is GPL-3.0 — both for session 01
  (or 15) to confirm.
- VERIFY-LIVE: none new.

Copyright (c) 2026 Almoon-D. All rights reserved.
