# Roadmap session log: sessions 03b to 11

Moved from `docs/ROADMAP.md` → Session log, newest first.

### 11 — Offline map packs (2026-11-26, version 0.15.0)

- Landed: "Paquetes sin conexión" (decision 0037): a pack of the selected area holds PNOA
  tiles over its box plus 500 m at zooms 10-18, the national index and confidence tiles, the
  detailed map's two images, `/api/parcel`, `/api/legal` and `/api/map` answers, the outline
  and candidates; estimate, 250 MB limit, free-quota check, persistent storage asked,
  progress, pause, resume from the cache, list, open, delete (`config/defaults/packs.yaml`).
- Hard rule 4: `offline: allowed | forbidden | not_evaluated` per service; Catastro's WMS is
  forbidden and never stored, the parcel's WFS geometry is; the settings refuse the rest.
- Service worker (`src/sw/`, built as `/sw.js`): the app opens and reloads with no network.
- Tests: plan, estimate, limit, exclusions, storage refusals, interrupted and resumed
  downloads, strategy; Playwright offline reload, a reload mid-download, no space, no
  persistence. Live (`make dev`, real IGN and Catastro): Santiago's parcel, 205 files in
  13 s, 3.3 MB stored against 4.6 MB estimated; offline reload drew outline and PNOA.
- VERIFY-LIVE: offline-pack-phone (new). Prompt edits: 13 (serve `/sw.js`, decision 0037).

### 10 — Field mode (2026-11-26, version 0.14.0)

- Landed: "Modo campo" (decision 0036): live position with accuracy circle and heading,
  distance and bearing to a chosen candidate by GeographicLib, "at the spot" by
  `field.at_spot_m`; notes, photos, voice memos and track points written to IndexedDB in one
  transaction before the page confirms; an outbox (batches, then files) to
  `POST /api/field/observations` and `PUT …/media`, stored in SQLite and files under
  `data/field/`; unsynced count, export to JSON, `subphora field summary`.
- Tests: the upsert's duplicates, conflicts, refusals and failing store; Playwright with
  emulated geolocation offline, a reload, a sync cut by a reload, a retried 503.
- Live: walked in `make dev` against the real API (browser offline, then online: synced).
- Deferred: reload with no coverage (service worker, 11), editing records, import of exports.
- VERIFY-LIVE: field-phone (new).

### 09a — Every district's plan and every regional water law (2026-11-26, version 0.13.0)

- Landed: plans of 17 districts in full and 4 Canary ones in part, every regional water law
  (Canarias adds a rule, the rest none) and the mining-safety approval, all re-read or read
  at the BOE, BOJA, BOIB, BOC and ACA on 2026-11-26 (decision 0035). New rule fields:
  `where.bodies`, `applies_above_m3`/`applies_up_to_m3`, `when: always`, `volume_below_m3`,
  `flow_up_to_l_s`. Still not loaded, with the reason: ES014, ES122, ES125, ES126.
- Live: MITECO's status and at-risk layers answer the fields `legal.yaml` reads
  (legal-taps closed); the layer's body codes differ from the plans' (hyphens, splits).
- Deferred: the four unread plans and the unmapped distances (Follow-ups).
- VERIFY-LIVE: legal-sources, legal-taps closed.

### 09 — Legal filter (2026-11-26, version 0.12.0)

- Landed: `subphora.legal` with rules as data in `config/legal/es/` (decision 0034):
  national TRLA/RDPH, Andalusian Water Law, Guadalquivir and Andalusian Mediterranean plans,
  Guadiana closed perimeters and Duero zoning; all 25 districts and 19 regions listed.
  `GET /api/legal`, the area's legal panel first, and every candidate assessed at its spot
  (distances to the IGME inventory and the terrain's channels); blocked spots marked.
- Live: none. The cloud network refused BOE, MITECO, Junta and every official host, and the
  owner's computer was offline; the rules come from the sources read on 2026-11-24.
- Deferred to 09a: the other 21 plans, 18 regional laws and the mining-safety rules.
- VERIFY-LIVE: legal-sources, legal-taps (new).

### 08 — Interpretive geological cross-section (2026-11-26, version 0.11.0)

- Landed: `POST /api/section` and "Dibujar un corte": a straight line's MDT05 profile, the
  MAGNA units it crosses, contacts projected with the nearest bedding's apparent dip (or
  vertical, "not projected"), faults as block edges, public boreholes within 500 m with
  their depth, session 07's water table, and per-cell confidence with an "unknown" zone
  below the evidence (decision 0033); a bottom sheet draws it with the "interpretation"
  label, vertical exaggeration, legend and tap-to-explain.
- Live: none from the cloud (IGME 403); the device bridge was offline.
- Deferred: borehole lithology logs (not public), IRYDA levels, a compact answer.
- VERIFY-LIVE: magna-section (new).

### 07b — Basin piezometry spreadsheets (2026-11-26, version 0.10.0)

- Landed: `subphora piezometry import` also reads CH Júcar's F71 zip and CH Guadiana's
  monthly sheet from `data/piezometry/basins/` (decision 0032): their levels join the
  national piezometers by code, piezometers only they hold are added, body codes are
  normalised, and each piezometer and depth names its sources (openpyxl added).
- Live: the owner's files imported: 4,486 piezometers (142 new), levels to 2026-11;
  basin and national levels agree within decimetres (`water-authorities.md`).
- Deferred: CH Ebro (series end 2021). VERIFY-LIVE(piezometric-levels) closed for the two
  basins; piezometer-body-codes widened.

### 07 — Validation, depth to water and drilling cost (2026-11-26, version 0.9.0)

- Landed: per-body validation in every national build (IGME productive wells vs background
  cells, 10 km block bootstrap AUC, the water-points criterion left out; decision 0030),
  its skill in the confidence and a `model-skill` layer; calibration code, refused today
  (no dry wells); `subphora piezometry import` of the national database with mdbtools; the
  water table per body, depth with its range or "unknown" and why, karst flag, and the
  drilling cost in Decimal (decision 0031); all on candidates, summaries and explanations.
- Live: the owner's national database imported (4,342 of 4,658 piezometers, 1.24 M levels,
  2007-2024; `water-authorities.md`). Basin hosts and IGME answered 403 from the cloud.
- Deferred: basin spreadsheets (VERIFY-LIVE(piezometric-levels)); probability (dry-wells).
- VERIFY-LIVE: dry-wells, piezometer-body-codes, drilling-prices (new); piezometric-levels
  narrowed to the basin sheets; basin-terms (owner: private testing allowed).

### 06 — Parcel-scale detail, explanation and candidate spots (2026-11-25, version 0.8.0)

- Landed: `/api/parcel` jobs (queued, running, done, failed with the reason; cached per
  area; process pool); the 5 m grid in the area's UTM zone from MDT05, MAGNA faults (lineament
  density) and bedding dips, and the national inputs; structure split into `lineaments` and
  `bedding_dip` (decision 0029); the area's mean with its contributions; ranked candidates
  with "not evaluated" legal status (`domain/legal.py`); the panel, layer images, numbered
  markers, tap-to-explain and the comparison table.
- Live: four real areas (Daimiel, Huesca, Tierra de Campos, Santiago) computed in 9-19 s
  each, through `subphora serve` too; findings in `igme.md` and `ign-cnig.md`.
- Deferred: MDT02 (VERIFY-LIVE(cnig-mdt02-coverage)); depth on candidates (07).
- Prompt edits: 07 (reads the detailed map's candidates and decision 0029).

### 05 — National water-potential map v0 (2026-11-25, version 0.7.0)

- Landed: `subphora national build --region <province|region|box> | --all`; the model
  (`model.yaml`, `subphora.model`): nine criteria, renormalised index, five-part confidence;
  the 100 m grids (EPSG:3035, Canaries EPSG:5635), terrain derivatives; PMTiles for index,
  confidence, slope, drainage and wetness; `/api/national`, its tiles and tap-to-explain;
  the panel's legends ("índice", never "probabilidad"); decisions 0027, 0028.
- Live: ES-Z (sedimentary Ebro basin) and ES-GC (volcanic islands, Canaries grid) built
  from the real services; `make dev` shows both with tap-to-explain.
- Live findings: IGME refuses a page now and then under concurrent queries (retried); MDT
  sea is 0 and outside-extent windows answer 400; MITECO refuses unlisted CRSs
  (`docs/knowledge/nationwide-inputs.md`).
- VERIFY-LIVE: national-all (the owner), national-editions.
- Prompt edits: 06 (reads decisions 0027-0028; reuses `subphora.model`, `geo.terrain`).

### 04 — More ways to search (2026-11-25, version 0.6.0)

- Landed: one search box (`GET /api/search`) that reads cadastral and SIGPAC references,
  addresses and municipalities (CartoCiudad), and coordinates in degrees, DMS or UTM, with
  an explicit choice when a text reads several ways; drawn points and polygons; every
  result is one `AreaOfInterest` (`/api/aoi/…`); the session's areas listed in the browser
  to switch between; `/api/parcels` folded into `/api/aoi/cadastral`; decision 0026.
- Live (real services, `make dev`): each search type and a drawn polygon land on the map;
  zone-less UTM keeps only the zone on land; Lisbon is refused by the SIGPAC land check.
- Live findings: SIGPAC's point query covers all of Spain but Ceuta and Melilla;
  CartoCiudad's `find` needs the candidate's id verbatim and answers 204 when unknown; its
  reverse geocoder and the IGN's administrative-units WFS cannot check a point per click.
- Prompt edits: 06 (reads the area of interest).
- No VERIFY-LIVE items: every new behaviour was checked against the live services.

### 03ba — The regional layers still waiting for evidence (2026-11-24, version 0.5.0)

- Landed: a verdict for every E cell (`docs/knowledge/regional-layers.md`); national
  editions from the publishers' records (GEODE per zone 2007-2014, IGME permeability and
  lithostratigraphy 2009); five new regional layers: Catalonia soils 1:25,000 (2025),
  Navarra geology 1:25,000 (2011), Valencian geology 1:25,000 (2024), CH Guadiana's
  perimeters closed to new abstractions and CH Duero's groundwater zoning (plans 2022-2027);
  areas ES-VC, ES020, ES040; decision 0025 (`national_edition`, `max_zoom`).
- Verdicts: Balearic geology, rivers O and DPH K; Navarra rivers and hydrogeological
  aspects O; Basque rivers O; springs, water points and piezometers everywhere V.
- Live (real API): each new layer answers inside its area with its scale and date, and
  where it maps nothing the national layer answers.
- VERIFY-LIVE: national-network-editions, regional-editions, cantabria-geology-editions;
  regional-hosts-unreached stays open.

### 03b — Regional detail over the national layers (2026-11-24, version 0.4.0)

- Landed: the survey of every community, Ceuta, Melilla and basin authority, with a
  verdict per theme (`docs/knowledge/regional-layers.md`); the rule as data and checked when
  the settings load (`regional.yaml`); official boundaries from the IGN and MITECO on one
  grid (`/api/areas/{id}`); regional tiles clipped in the browser; taps regional first with
  the national fallback, naming the source, scale and date; the GetMap proxy and GML parser
  back for REDIAM; decision 0024. Qualify: Navarra soils 1:25,000, Catalonia
  hydrogeology 1:25,000, Andalusian bodies under preventive control.
- Deferred: the services with evidence missing (verdict E) to 03ba.
- Live (`make dev`): one tap per community, Ceuta and Melilla on soils, hydrogeology and
  bodies at risk; the regional layer answers in Navarra, Catalonia and Dalías, the national
  one elsewhere; ICGC clipped at the Aragón border.
- VERIFY-LIVE: regional-hosts-unreached, national-editions.

Copyright (c) 2026 Almoon-D. All rights reserved.
