# Roadmap

## What runs next

| Session | Prompt | Model and effort | Status |
|---|---|---|---|
| 00 | `docs/sessions/done/00-plan.md` | Opus 5.5 | done |
| 01 | `docs/sessions/done/01-verify-sources.md` | Opus 5.5, high | done |
| 02 | `docs/sessions/done/02-first-slice.md` | Opus 5.5, high | done |
| 03 | `docs/sessions/done/03-official-layers.md` | Opus 5.5, high | done |
| 03b | `docs/sessions/done/03b-regional-detail.md` | Opus 5.5, high | done |
| 03ba | `docs/sessions/done/03ba-regional-evidence.md` | Opus 5.5, high | done |
| 04 | `docs/sessions/done/04-search.md` | Opus 5.5, medium | done |
| 05 | `docs/sessions/done/05-national-map.md` | Opus 5.5, high | done |
| 06 | `docs/sessions/done/06-parcel-detail.md` | Opus 5.5, high | done |
| 07 | `docs/sessions/done/07-validation-depth-cost.md` | Opus 5.5, high | done |
| 08 | `docs/sessions/done/08-cross-section.md` | Opus 5.5, high | done |
| 09 | `docs/sessions/done/09-legal-filter.md` | Opus 5.5, high | done |
| 09a | `docs/sessions/done/09a-legal-all-districts.md` | Opus 5.5, high | done |
| 10 | `docs/sessions/done/10-field-mode.md` | Opus 5.5, high | done |
| 11 | `docs/sessions/done/11-offline-packs.md` | Opus 5.5, high | done |
| 12 | `docs/sessions/done/12-report.md` | Opus 5.5, medium | done |
| 13 | `docs/sessions/done/13-deployment.md` | Opus 5.5, high | done — version 1 |
| 14 | `docs/sessions/done/14-well-registry-learning.md` | Opus 5.5, high | done |
| 15 | `docs/sessions/done/15-satellite-climate.md` | Opus 5.5, high | done |
| 15a | `docs/sessions/done/15a-recent-rainfall-and-detailed-vegetation.md` | Opus 5.5, high | done |
| 16 | `docs/sessions/done/16-hardware-planning.md` | Opus 5.5, high | done (decision 0042: no instrument) |
| 17 | `docs/sessions/done/17-water-levels-in-the-field.md` | Opus 5.5, high | done |
| 18 | `docs/sessions/done/18-soil-water-and-3d-view.md` | Opus 5.5, high | done |
| 19 | `docs/sessions/done/19-evidence-of-past-water.md` | Opus 5.5, high | done |
| 20 | to write from the entry below | Opus 5.5, high | next, after VERIFY-LIVE(egms-*) |
| 21 | `docs/sessions/done/21-trends-not-forecasts.md` | Opus 5.5, high | done |
| 22 | `docs/sessions/done/22-subsurface-block.md` | Opus 5.5, high | done |
| maintenance | `docs/sessions/maintenance.md` | Opus 5.5, medium | when needed |

The build path of `MASTER_PLAN.md` §6 is done; sessions 18–21 were added at the owner's
request (2026-12-08). Each next session writes its own prompt from its entry below, in the
format of `docs/sessions/TEMPLATE.md`, then runs it.

**20 — Ground motion as evidence.** EGMS seasonal vertical motion and long-term
subsidence, as a validation trial per aquifer domain in the manner of decision 0041. Runs
only after VERIFY-LIVE(egms-terms) and VERIFY-LIVE(egms-format) are done.

**21 — Trends, not forecasts.** Per piezometer with a long level series (MITECO's national
database and the basin series already catalogued): the trend and seasonality of the water
table with a bootstrap interval, after removing readings flagged as pumping. Per candidate
spot: the depth to water in 10 and 20 years "if the last N years' trend continues", shown
as a scenario with its range and the series' length, never as a prediction; "not enough
years" (threshold in `config/`) is an explicit state. Context only, beside the depth
estimate; the EGMS vertical trend is shown alongside once VERIFY-LIVE(egms-*) is done.
DO NOT BUILD: extrapolation beyond 20 years, climate projections, any trend for geology or
materials.

## Live verification queue

<!-- VERIFY-LIVE(<what>) items: the check, the session that queued it, the condition that
     unblocks it. Removed when verified. -->

- VERIFY-LIVE(block-phone): on a real phone, the block turns with one finger, pinches, cuts
  and a tap explains a cell; a Pixel 7 emulation on live data passed on 2026-12-09 (tap,
  cut, scenario). Queued by 22.

- VERIFY-LIVE(relief-phone): on a real phone, "Ver en 3D" tilts the detailed map with its
  layers draped, a tap stands the soil column, and pinch-tilt works. A Pixel 7 emulation
  with touch passed on 2026-12-08 (tap, column, tilt, back to 2D); pinch and a real GPU
  remain. Queued by 18.

- VERIFY-LIVE(section-map-visible): on a phone and a desktop browser, draw a cross-section
  and check the map stays visible above the open sheet (headless Chrome showed it blank
  while its WebGL buffer held the imagery). Queued by maintenance 0.22.2.

- VERIFY-LIVE(owner-wells): on the mini PC, the owner logs real wells (or imports the
  spreadsheet of their records: its columns, delimiter and date format are not known) and
  checks that "Índice actualizado con tus pozos" moves the map around them by a believable
  amount; `half_weight_m` and `range_m` in `wells.yaml` are starting judgements the owner's
  validation can later measure. Queued by 14. Then, on the phone at a well with no
  coverage, types a reading and sees it reach the registry once back in coverage, and a
  tap at the well show its depth; `levels.rest.min_stopped_minutes` (120) is a starting
  judgement of how long a pumped well takes to recover, and time alone is labelled
  unchecked (decision 0044). Added by 17.

- VERIFY-LIVE(home-deploy): the owner follows `deploy/GUIA.md` on the mini PC: Let's Encrypt
  certificate for the DuckDNS name (ports 80/443 forwarded, no CGNAT), sign-in from a phone
  on mobile data, install to the home screen on Android Chrome and iPhone Safari, the first
  nightly backup on the external disk and one `subphora backup restore`. ARM64 was built and
  started under emulation only. Queued by 13.

- VERIFY-LIVE(offline-pack-phone): on a phone over HTTPS (session 13), download a pack of the
  owner's parcel, switch to airplane mode, close and reopen the app: the parcel, its
  candidates and the PNOA must show; check Safari's storage (persistence granted or not, and
  whether iOS clears the pack after days unused). Queued by 11.

- VERIFY-LIVE(field-phone): on a phone (after session 13 serves HTTPS), check the
  Geolocation API's accuracy and heading while walking, the camera through the photo input,
  MediaRecorder's voice memo on Android Chrome and iPhone Safari (its type must be in
  `field.yaml` `media.types`), and a sync after a real loss of coverage. Queued by 10.

- VERIFY-LIVE(magna-section): draw a section in `make dev` on the owner's test area and check
  that MAGNA layer 11 answers `DLO` per unit and that a contact's projected dip matches the
  dip symbols on the MAGNA WMS (`DIRECCION` read as dip direction). Queued by 08; IGME
  answers 403 from the cloud, so it needs the owner's machine.

- VERIFY-LIVE(dependabot-merge): the first green minor or patch Dependabot PR merges by
  itself, including a github-actions one (it changes `.github/workflows/`, which the
  default token may not be allowed to merge). If that one fails, the maintenance session
  merges it by hand and this line records the outcome. Queued by the template.
- VERIFY-LIVE(chg-ide): every path on `idechg.chguadalquivir.es` redirected to an error page
  from the cloud session; find the CHG's OGC endpoints (MITECO's national services cover
  the bodies meanwhile). Queued by 01; unblocked by a browser look at the CHG geoportal.
- VERIFY-LIVE(dry-wells): a public record of dry or failed boreholes (IGME BDAguas, basin
  registers). Until one exists, validation is presence-background and no domain is
  calibrated into a probability (decision 0030). Queued by 07; IGME. The owner's dry wells
  now grade the index apart (decision 0040), but are far too few to calibrate it.
- VERIFY-LIVE(piezometer-body-codes): that `MAS_CONTROL` in the national piezometry database
  (and CH Júcar's 2022-plan codes) match MITECO's groundwater-bodies layer, on a real build
  with levels; the files disagree with each other in places (`water-authorities.md`).
  Queued by 07; the owner's next `national build` and detailed map show it.
- VERIFY-LIVE(drilling-prices): the €/m and fixed costs in `config/defaults/drilling.yaml`
  come from three consumer price pages (2023-2026), not quotes; a local driller's quote
  overrides them in `config/owner.yaml`. Queued by 07; the owner.
- VERIFY-LIVE(basin-terms): the licence of the basin spreadsheets and downloads (Guadiana,
  Ebro, Júcar) and of the Balearic service, not stated on their pages. Queued by 01; the
  owner allows them for private testing (07); a paid product asks first.
- VERIFY-LIVE(water-authorities-unreached): CH Guadalquivir, Segura, Tajo, Miño-Sil, Augas de
  Galicia and the Canary island councils published no reachable data service from the cloud;
  find their endpoints from a browser. Queued by 01; session 07 (levels) and 09 (rules).
- VERIFY-LIVE(igme-water-levels): levels per IGME water point exist only in the BDAguas web
  app, with no documented API; ask IGME or find a download. Queued by 01; still open after 07.
- VERIFY-LIVE(igme-geode-download): the GEODE vector download route and size. Queued by 01;
  the national model (05) needed none; session 06 or 08 if it reads GEODE in bulk.
- VERIFY-LIVE(cnig-mdt02-coverage): MDT02 coverage and download route (the CNIG download
  centre is a JavaScript app). Queued by 01; session 06 reads MDT05 from the WCS meanwhile
  (`parcel.yaml` terrain `model`); unblocked by a browser look at the download centre, then
  a session that reads MDT02 where it covers the area.
- VERIFY-LIVE(egms-terms): the Copernicus Land data-policy page did not answer from the
  cloud; read it before the owner imports EGMS files. Queued by 01.
- VERIFY-LIVE(egms-format): the owner downloads the EGMS Ortho vertical tiles of their area
  (EU Login) into `data/egms/`, rebuilds, and checks that "Movimiento vertical del suelo"
  shows mm per year where expected; the file name pattern and the GeoTIFF layout come from
  ESA's product description, not a real file. Queued by 15.
- VERIFY-LIVE(regional-hosts-unreached): the spatial data services of Aragón, Asturias,
  Castilla y León, Castilla-La Mancha, Extremadura, Galicia, Murcia, La Rioja and Ceuta, the
  ACA and five basin authorities did not answer from the cloud (resets, TLS failures, a
  Cloudflare challenge); find their geology, soil and water endpoints from a browser in
  Spain and survey them under decision 0023 (`docs/knowledge/regional-layers.md`); the
  Catalan rivers wait on the ACA's. Queued by 03b; still open after 03ba; the owner.
- VERIFY-LIVE(national-network-editions): the editions of MITECO's springs and piezometer
  networks (their records sit on `catalogo.datosabiertos.miteco.gob.es`, whose certificate
  chain the cloud cannot verify) and of the IGME water points (its record gives only a 1970
  creation date). Until known, no regional springs, water-point or piezometer layer
  qualifies: Navarra, Catalonia, the Balearics, the Basque Country, Andalusia, CH Guadiana
  and CH Duero wait on it. Queued by 03ba; the owner (a browser) or IGME and MITECO.
- VERIFY-LIVE(regional-editions): the Cantabrian river network and CH Guadiana's
  high-density network state no edition; ask their publishers. Queued by 03ba.
- VERIFY-LIVE(cantabria-geology-editions): the date of each of the 57 sheets of Cantabria's
  1:25,000 geological map (sheet 58-III: December 2009) against GEODE's zones there
  (2007-2010); its tap answers only a pixel colour, so a qualifying version needs the
  sheet layer's links too. Queued by 03ba.
- VERIFY-LIVE(national-all): the owner runs `uv run subphora national build --all` on a
  machine with ~5 GB free (estimate: ~2 GB of grids, 2-3 GB of cached terrain windows) and
  records the time, the size and any region that failed. Two provinces were built live (05).
  Since 15 the cache also holds Earth Search pages (~16 MB per 3,000 km²: some 3 GB for
  Spain) and the Sentinel-2 composites; SIGPAC tiles are kept only as burnt rasters.
- VERIFY-LIVE(national-editions): which MDT25 coverage the IGN WCS serves (the IDEE
  catalogue holds the first, 2009-2015, and the second, 2015-2021; the WCS names neither)
  and the groundwater bodies' scale; their confidence uses the "unknown" value until a
  record states them (IGN, MITECO). Queued by 05; unblocked by the IGN's answer or the
  WCS's metadata naming its coverage.

## Follow-ups

<!-- Out-of-scope findings: one line each, with the session that found it. -->

- The section and the block do not flag karst where the units are carbonate rock; the depth
  does. (outside review)
- The terrain's channels depend on the window downloaded: a stream fed from outside it can
  be missed, so the distance to a channel is a warning, not a measurement. (outside review)
- The validation's wells come from the inventory the map also uses as an input (distance to
  water points): part of its skill may be circular. Test it leaving out each well's own
  point and its neighbours. (outside review)
- With one neighbour the depth's range holds the level less often (about 65 %); more
  levels (basin sheets, the owner's wells) are the way to narrow it. (outside review)

- The report and the offline pack do not carry a candidate's trend scenario yet, and a
  tapped point's depth has none; both could reuse `depth_scenario`. (21)
- A scenario's horizon counts from the depth estimate, the median of the last 5 years;
  shifting it by the years since that median would make "in 10 years" exact. (21)
- The EGMS vertical trend beside the scenario waits on session 20. (21)
- The report and the offline pack do not carry the past-water points yet; the pack could
  hold them once the owner wants them in the field. (19)
- A hired survey's results (a sounding's layers, a tomography section) have no place in the
  app yet; a session could import them as evidence once the owner has one. (16)
- `subphora sources check` still marks AEMET "not checked" (it sends no key); it could send
  the key from the environment, as the rainfall command does. (15a)
- The offline packs do not carry the rainfall points beyond the app's own copy of the
  layer; a pack could hold them if the owner wants rainfall in the field. (15a)

- Field mode's panel has no well readings: the owner leaves field mode to type one (the
  outbox sends it either way). A new well still needs a connection; only readings go
  offline. (17)
- The owner's levels reach a tap's depth, not the candidates' depth and cost, the export
  pack's depth grid or the section's water table, which keep the public piezometry; and
  only wells inside the area's grid count (a neighbour's well 2 km away does not). (17)
- A level is "at rest by time only": nothing checks that the water stopped rising. A
  stabilisation check (successive readings after one stop that stopped moving) would add
  its own `RestCheck` and its thresholds under `wells.levels.rest` (decision 0044). (maintenance)
- Only the detailed map has the layer updated with the owner's wells; the national map's
  tiles and taps do not. A well weighs across a groundwater body's edge as within it. (14)
- Only 2,707 of IGME's 139,699 water points record a yield, nearly all in Asturias, Almería
  and León: the validation that admits the vegetation (and measures skill) cannot run in
  most of Spain until the owner's wells or another source label more wells. (15)
- The Earth Search pages could be trimmed with the STAC `fields` and `query` extensions
  (both offered) to shrink the cache: about a sixth smaller per page. (15)

- The report's maps have no base map (no network while printing); a PNOA image under them
  would need its terms read for reproduction in a document. The report is Spanish only. (12)

- A pack holds one area; a trip to several parcels takes one pack each. Official water and
  geology layers stay out until their terms are read for offline use (`offline:
  not_evaluated` in `sources.yaml`). (11)
- The service worker's app cache keeps every build's hashed files; a later session can drop
  those no page names after an update. Each pack keeps its own `/api/map` copy. (11)
- Editing a field record (a new version naming the one it replaces, §4.7) has no screen
  yet; records are only added. A record the server refuses stays on the device, counted
  and exportable, with no "retry refused" button. (10)
- An export file is not read back by the server yet: `subphora field import` would close
  the loop for data that never synced. (10)

- The section's answer is about 170 KB per kilometre of line (every cell spelled out); a
  compact encoding would help phones on mobile data. (08)
- IGME's IRYDA boreholes hold a water level and transmissivity per borehole: the section
  could show them beside the water-point depths once their fields are verified live. (08)

- CH Ebro's per-piezometer sheets end in 2021 and add 30 piezometers; worth importing only
  if the CHE publishes newer series. Other basins (Segura, Tajo, Miño-Sil) still publish no
  reachable series. (07b)
- Probability tiles: no domain is calibrated today (no dry wells); when one is, the national
  map can draw a probability layer beside the index for it. (07)
- The `piezometric_depth` criterion of the national model still has no grid: the imported
  levels could build one per body where piezometers are dense enough. (07)
- Karst is flagged from the permeability map's "CARBONATADAS" classes; IGME's karst map
  would be more precise. (07)
- The validation's background cells and wells use the 100 m national grid: the detailed
  map's candidates inherit their domain's result, not one measured at 5 m. (07)
- Every external endpoint, licence, price and legal rule in the plan was written from memory:
  session 01 verifies them before code depends on them. (00)
- Node 27's stable release is due in April 2027 (only alphas exist): move `.nvmrc` to 27
  then, in the maintenance session or the session running then (0011, 0016). (00, 02)
- Commercial use: no sale before the owner has tested the finished project on his land
  (decision 0015); whom to contact then is kept in `docs/commercial-use.md`. (01)
- Legal: four plans could not be read from the cloud (Galicia-Costa: the Xunta's hosts
  reset the connection; Fuerteventura, La Palma, La Gomera: download service, scanned image,
  decree only); read them from the owner's computer or a later session. Lanzarote and El
  Hierro were searched, not read in full. Distances to monitoring networks, the Tajo's
  appendix 11 sub-basins, the Catalan art. 43 safeguard and the Canary protection spaces
  have no official layer and stay open questions. (09a)
- Legal: the district of a point outside every mapped groundwater body is unknown ("rules
  not loaded"); a point query on `demarhidro_2027` would name it. Red Natura 2000 and the
  urban/rural land class are not read: the stricter distance applies, flagged. (09)
- The old SIGPAC hosts (`sigpac.mapa.gob.es`, `wms.mapa.gob.es/sigpac`) did not answer
  from the cloud; the catalogue uses `sigpac-hubcloud.es`. (01)
- Google Maps dropped by the owner (decision 0020): no card, no key; PNOA and the IGN maps
  are the base maps. (02)
- Starlette 1.10 deprecates its TestClient over `httpx` in favour of `httpx2` (pydantic's
  fork); API tests use httpx's ASGI transport instead. The maintenance session decides
  whether the client moves to `httpx2`. (02)
- TypeScript 7.1 (late, due 2026-11-24): the first session that starts after it is stable
  moves the compiler and ESLint's parser to it and drops `typescript` 6.0 (decision 0019,
  owner ruling). (02)
- A parcel larger than the view at zoom 15 (big rustic ones) shows no cadastral layer until
  the owner zooms in; the hint says so. (02)
- The lithostratigraphic legend is a 3,648×4,423 image (800 KB) shown scaled in the panel
  with a link to full size; a better legend (by unit, from the tap) is still open: the
  detailed map (06) did not need one. (03, 06)
- The file cache never deletes an expired entry; with the tile proxy it grows with every
  view. It needs a size cap or a sweep; deferred by 13 (the mini PC's disk holds it for now,
  and backups leave the cache out). (03, 13)
- SoilGrids gives no value on a tap; the detailed map (06) reads its clay from the WCS over
  the area and explains it per cell; sand is not a criterion of the model. (03, 06)
- Regional layers: eight qualify and are drawn (03b, 03ba); every surveyed cell has a
  verdict; the open ones wait on the VERIFY-LIVE items above. (03, 03b, 03ba)
- CH Duero zones its groundwater bodies in two horizons; only the general one (52 bodies,
  the whole district) is drawn. The upper horizon (12 bodies) needs its own layer and a tap
  that says which horizon answered. (03ba)
- Catalonia's 1:25,000 soil map and the Valencian GeoCV25 cover part of their regions:
  elsewhere a tap says the regional map has nothing there (soils) or GEODE answers
  (geology). (03ba)
- The Balearic, Basque and Catalan water-point inventories name private owners or their
  businesses: if a later session adds one, its tap must never show those fields. (03ba)
- The Navarra soil map covers only the municipalities surveyed so far (IDENA's index
  layer): elsewhere in Navarra the regional layer draws nothing, SoilGrids shows beneath,
  and a tap says the regional map has nothing there. (03b)
- A regional layer is drawn over the national one at the theme's opacity, so where the
  regional is partly transparent both show; a later session may hide the national layer
  inside the area once it is sure the regional one covers it. (03b)
- The file cache keeps each area's rounded boundary (up to ~1 MB) for 30 days: the size cap
  of the deferred cache cap covers it too. (03b)
- Ceuta and Melilla have no SIGPAC: a typed or drawn point there is placed by the
  territory's box alone (which holds a strip of Morocco beside Ceuta) and the card says it
  was not checked on land. A finer check needs an official boundary per click. (04)
- CartoCiudad candidate types not yet observed (place names, roads, kilometre points) are
  dropped until a session records their answers and maps them in `search.yaml`. (04)
- A drawn polygon is one ring without holes, at most 200 vertices; the detailed map takes
  areas up to its window limit (`parcel.yaml` `max_cells`). (04, 06)
- The session's areas are kept in sessionStorage; several large municipalities (up to
  ~150 KB each) can fill it, and then the list lives only until the tab reloads. (04)
- National model: structure and piezometric depth have no nationwide grid, so confidence
  never reaches "high"; a nationwide lineament or fault-density grid (IGME QAFI or MAGNA
  faults) could fill structure in a later session. (05)
- Wetness and drainage are computed per province with a 10 km buffer: a large river's
  catchment beyond it is not counted, so its floodplain's wetness index is lower than a
  whole-basin computation would give. (05)
- `data/cache` grows with every build's terrain windows (476 MB for two provinces): the size
  cap the cache still needs covers it. (05)
- No elevation or relief layer is drawn: the IGN publishes its MDT as a map (WMS
  `EL.ElevationGridCoverage`, `servicios.idee.es/wms-inspire/mdt`); a hillshade layer could
  join the terrain layers in a later session. (05, owner)
- The detailed map reuses the 100 m wetness classes at 5 m, though the index depends on the
  DEM's cell (Sørensen and Seibert 2007); session 07's calibration should test them. (06)
- The detailed map's flow sees 2 km beyond the area: a channel fed from farther upstream may
  be missed near its edge, as on the national map (05). (06)
- Areas larger than the window limit (`parcel.yaml` `max_cells`, about 4 km across with the
  buffer) are refused: a municipality has only the national map. (06)
- MAGNA lithology (free text per sheet) could refine permeability at 1:50,000 once a
  classification of its legends exists; the detailed map uses the 1:200,000 classes. (06)
- `data/parcels` keeps every area's result and images (and is backed up nightly): it needs
  the same cap or sweep as the cache.
  The jobs' state lives in the server's memory: a restart forgets a failed or running job
  (a finished one is read from disk), and the page asks again. (06)

## Session log

<!-- Newest first. At most 15 lines per entry: landed, deferred, live findings, VERIFY-LIVE.
     When this section passes ~300 lines, move the oldest entries to docs/archive/. -->

### Owner request — Outside review checked and applied (2026-12-24, version 0.28.0)

- The owner asked to challenge ChatGPT Astra's proposals (PR 51), decide and implement.
- Landed (decisions 0052-0055): the depth's range set by held-out piezometers and `subphora
  piezometry check`; only usable dips as the section's evidence, "unresolved" contacts;
  report and pack by the outline; candidates that tie say so; the trend scenario moves the
  water table before clipping; the terrain never clears a legal rule alone; wells counted
  once; tiles and taps from the same region; a renamed farm keeps its map; the soil read
  inside the area; AEMET's server errors asked again; warnings on a field target.
- Browser fixtures fully regenerated; their tests follow the loaded legal rules.
- Live: the range held 46 % of 3,180 real levels before, 80 % now.
- Not taken: the 13-session plan, kriging, the research harness (0052).
- VERIFY-LIVE closed: rainfall-all (926 stations: 90 compared, 429 without a normal, 407
  incomplete), vegetation-detail (Andarax lists it, Níjar does not), past-water-map.

### 22 — The ground under the parcel in 3D (2026-12-09, version 0.27.0)

- Owner's request (2026-12-09): the ground under the parcel as a block to turn and cut.
- Landed (decision 0051): `GET /api/parcel/{id}/block`, §4.4's section on west-to-east
  lines across the area (one download for the box), each column's rows with their unit and
  confidence or "unknown", the water table and its trend, boreholes, inside/outside the
  outline, the centre's soil; "Ver el subsuelo en 3D" (three.js, on demand) with cuts,
  depth, exaggeration, colour by unit or confidence, water now or in 10/20 years as a
  scenario, a tap that explains a cell; full screen, the controls under it on a phone.
- Live (cloud, 2026-12-09, Antequera 37.045,-4.650, owner's piezometry): the block answers
  in about 4 s once the map exists: 20 x 20 columns, five MAGNA units, the water table and a
  trend in all 400 columns, the evidence reaching 40 m (below: unknown). Fixed from it: the
  outline cut with the block, sources listed once, the scenario's interval wording.
- Deferred: soil per column, faults in depth, the block in the report and pack.
- VERIFY-LIVE: block-phone (real GPU and pinch).

### Owner request — Farms from adjacent parcels (2026-12-09, version 0.26.0)

- Landed (decision 0050): farms (name + references) in `data/farms/`; `GET/PUT/DELETE
  /api/farms`, `GET /api/farms/{id}/area` (one area of origin `farm`), `POST
  /api/farms/group` (adjacency within `adjacency_gap_m`, owner "not evaluated"); the
  *Tus fincas* panel with "add the selected parcel" and the proposal from a pasted list.
- Live: grouping 35029A03200314, 35029A03200313 and 7279701NH3477G against Catastro gave
  two farms (Tinajo pair, Santiago); the farm opened on the map with its legal panel.
- Live finding: `GetNeighbourParcel` works (knowledge/catastro.md); not used.
- Not built: grouping by owner (protected data, TRLCI art. 53; commercial-use row).
- Follow-up: the 3D model of one parcel's subsurface the owner asked for the same day is a
  separate thread.

### Maintenance — Map credits folded (2026-12-09, version 0.25.3)

- The owner's iPhone: with many layers on, the map's attribution (`compact: false`) grew
  until it covered the whole map. Now compact, folded from the start behind MapLibre's "i"
  button, and capped at a third of the screen when open; every source is still listed.
  e2e test on a 390×844 viewport. VERIFY-LIVE: owner's real iPhone.

### Maintenance — REDIAM preventive control back (2026-12-09, version 0.25.2)

- Live finding: REDIAM's `REDIAM_masas_subt_intracomunitarias_control_prevent` answers
  GetMap and GetFeatureInfo again (2026-12-08's `msLoadMap` error was an outage on their
  side); taps in ES060, ES063 and ES064 return their bodies and the app's GML parser reads
  them. No code change; `docs/knowledge/regional-layers.md` updated.

### Maintenance — Cloud walkthrough of sessions 18-21 (2026-12-08, version 0.25.1)

- Fixed: in 3D the relief note was shifted half its width left (the map hint's centring
  transform), over the side panel on a desktop and cut off on a phone; the 3D button was
  transparent over the imagery. A browser test now keeps the note inside the map.
- Verified live in a headless browser (dev server, owner's piezometry files re-imported:
  4,484 piezometers, 3,364 trends): Daimiel candidates show "Si la tendencia sigue"
  (-1.10 m/yr, 10 y ~29 m, 20 y ~40 m); `piezometry trend 04.04.002` -1.06 m/yr. Antequera
  tap: six layers, 255 mm (33-529), MAGNA unit; 3D on desktop and an emulated phone with
  touch; "Agua útil del suelo" layer draws. Fuente de Piedra: MTN50 first edition,
  drafts and the 1956-57 flight draw at zoom 11+.
- Live findings: IGN NGBE timed out (HTTP 524) on every BBOX query; REDIAM's
  preventive-control map file is missing on their server (`msLoadMap(): Unable to access
  file`), so Andalusian legal checks read "could not be read".
- VERIFY-LIVE: trend-scenario and soil-tap closed; past-water-map and relief-phone narrowed.

### 21 — Trends, not forecasts (2026-12-08, version 0.25.0)

- Landed (decision 0049): per piezometer, the trend and annual cycle of the last 15 years
  with a block-bootstrap 95 % interval, or why not (not enough years, too few months, too
  old); `subphora piezometry trend <code>`. Per candidate, beside the depth: its depth in
  10 and 20 years "if the trend continues", with its range, the series' length and how
  many piezometers have a trend.
- Landed: readings marked as pumping, doubtful or wrong leave the levels and the trend:
  Júcar's dynamic and affected rows, Guadiana's yellow and red cells (read from the
  sheet's legend), and the national copy of each (1,560 dropped).
- Live findings (owner's files): 3,364 of 4,484 piezometers have a trend; 1,348 fall and
  588 rise beyond their interval; cycles peak in March–April. The national database flags
  no pumping reading. The prompt was written in this session from the entry above.
- Deferred: the scenario in the report, the pack and a tap; the EGMS trend (Follow-ups).
- VERIFY-LIVE: trend-scenario new.

### 19 — Evidence of past water (2026-12-08, version 0.24.0)

- Landed (decision 0048): the places of IGN's Nomenclátor named for water (fuente, pozo,
  noria, charca, laguna, aljibe, manantial, nacimiento as whole words; no towns, roads or
  administrative units), read in GML tiles of 0.5° checked against their hits count. On the
  detailed map: the layer "Huellas de agua pasada" with word counts and a tap view.
- Landed: the distance to the nearest place as criterion `past_water`, `admission:
  validated`, tried per domain like the vegetation. A "Mapas antiguos" group: first-edition
  MTN50, cartographic drafts, the 1956–57 American flight (WMS, from zoom 11).
- Live findings: NGBE counts rows, not places (paging loses places, GeoJSON repeats them);
  CC BY 4.0, no CORS. The three WMS offer 3857 and CORS; the drafts state only "© IGN".
  Almería cold build 36 min (59 NGBE tiles): `past_water` improves 1 of 4 validated
  domains (Cuenca del Río Nacimiento, AUC +0.009, 95 % 0.004–0.015); no gain in Campo de
  Níjar, Medio-Bajo Andarax, Campo de Dalías.
- Deferred: past-water points in the report and the pack (Follow-ups).
- VERIFY-LIVE: past-water-map new.

### 18 — Soil profile, soil water and the 3D view (2026-12-08, version 0.23.0)

- Landed (decision 0047): the detailed map reads SoilGrids' 108 coverages on its own 250 m
  grid and keeps them per area; `GET /api/parcel/{id}/soil` and the "Perfil del suelo"
  panel give six layers to 2 m with their 5–95 % ranges, the available water per layer and
  in total (Saxton & Rawls 2006, range over the quantiles), and the MAGNA unit below.
- Landed: layers "Agua útil del suelo (0-2 m)" and "Agua superficial (JRC)"; both are
  context and never fail the map. The report and the pack carry the profile and the COG.
- Landed: the 3D view: Terrarium tiles of the area's MDT05 window, "Ver en 3D", a pitch
  slider, the soil column at the tap; 2D with a note without WebGL2.
- Live findings: all 108 coverages answer; a 4326 output is resampled, the native grid is
  not; ISRIC's REST query answers again. JRC GSW tiles are CC BY 4.0, read by range. A live
  Antequera map took 120 s; its tap: complete, 255 mm (33–529), MAGNA "Arcillas arenosas
  con cantos (cono aluvial)"; its elevation tile answered.
- Added sessions 19–21 to "What runs next" at the owner's request.
- VERIFY-LIVE: soil-tap and relief-phone new.

### Maintenance — Candidate spots off the area's edge (2026-12-08, version 0.22.2)

- Landed (decision 0046): candidates need every input present in at least half the area,
  and equal indices go to the cell whose 50 m neighbourhood scores best. Live check on a
  250 m disc in the Antequera plain: before, five candidates on the rim (one lacking
  permeability, index 0.76); after, five inside, 148-184 m from the centre.
- Landed: a partial input's share is rounded down ("99 %", never "100 %").
- Checked, not a bug: the map looked blank behind the open cross-section in headless
  Chrome, but its WebGL buffer held the imagery (a capture artefact). VERIFY-LIVE(section-
  map-visible): confirm on a phone that the map shows above the open section.

### Maintenance — Two findings of a browser walkthrough (2026-12-08, version 0.22.1)

- Landed: an unvalidated domain's note no longer shows the server's English reason (it
  named a CLI command); the page says in Spanish that no national map covers the area yet,
  and names the "none" domain in Spanish (`domainLabel`, used by the wells panel too).
- Landed: the search's readings scroll into view when offered, so a phone's short panel
  shows them (e2e at 412×915; it fails without the fix).
- Fixed: `main` was red since early December: the rainfall cache test aged its entries by
  the real clock, and the report test expected a retrieval day starting with "2".
- Found by a walkthrough against the live services at desktop and phone sizes: search,
  cadastral parcel, legal status and the detailed map all worked, with no console errors.

### 15a — Recent rainfall and the vegetation anomaly on the detailed map (2026-11-28, version 0.22.0)

- Landed (decision 0045): `subphora national rainfall [--box]` reads, with the owner's key,
  every AEMET station's monthly totals of the last hydrological year and its normal, into
  `data/national/rainfall.json`; `GET /api/national/rainfall`; the map's "Lluvia reciente"
  points by percent of normal, grey rings where months or the normal are missing, and a tap
  on a station with its months. Context only, never interpolated.
- Landed: the detailed map reads the Sentinel-2 composite at 10 m over its window, with a
  7.5 m irrigation mask, only where the national validation admitted the vegetation near
  the area; elsewhere it reads nothing and lists it as "not admitted".
- Live findings (docs/knowledge/aemet.md): two steps, ISO-8859-15, about 24 requests a
  minute with both steps counted, HTTP 429 after; `datos` links expire; few secondary
  stations have a 30-year normal (Almería: 1 of 19 compared). A 10 m window of a band
  reads in about a second (copernicus.md).
- VERIFY-LIVE: keyed-services done (the key works); rainfall-all and vegetation-detail new.

### Maintenance — Rest time of the owner's readings (2026-11-28, version 0.21.1)

- Landed: the minutes with the pump stopped before a reading counts are
  `wells.levels.rest.min_stopped_minutes` (120), changeable in `config/owner.yaml`; time
  alone is never shown as a stable level: each own level says "at rest by time only", and
  `trust_time_alone: false` keeps such readings out. A stopped pump with no time stated no
  longer counts (decision 0044, amending 0043).
- Landed: uv 0.13.10 locally and in the API image (replaces Dependabot #30); Python 3.15
  and Node 26 are current; no dated config value is older than a week.
- Archived the session-log entries of sessions 00 to 03.
- VERIFY-LIVE: owner-wells now also checks the rest labels.

### 17 — Water levels in the field (2026-11-27, version 0.21.0)

- Landed (decision 0043): a reading states its reference (ground or casing top and height),
  who read it and the pump (stopped, running, unknown) with its minutes; the wells panel
  keeps it in IndexedDB first and the outbox sends it to `POST /api/wells/readings`
  (created, duplicate, conflict, unknown_well); the device's copy of the registry lists the
  wells offline; the device export holds unsent readings; the CSV import reads the same
  columns. A tap on a detailed map gives the depth public and with the owner's readings at
  rest, with the readings left out and why (`wells.levels` in `wells.yaml`).
- Tested: offline entry, reload offline, a sync cut by a reload, retry without duplicates
  (browser); a reading at rest moves the depth at its well to its own, a pumping, unknown or
  recovering one never does; another body's level never counts; nothing in logs, the PDF
  or an unticked pack.
- Fixed in passing: `scripts/e2e_fixtures.py` builds again (the band reader of session 15).
- VERIFY-LIVE: owner-wells (now also the real readings and `min_rest_minutes`).

### 16 — Hardware planning (2026-11-27, version 0.20.0)

- Landed: the live survey of field instruments (`docs/knowledge/field-instruments.md`):
  water-level meters, OhmPi v2024 (BOM, 50 V/48 mA with the DPH5005, CERN-OHL-S and GPL),
  HVSR (Raspberry Shake 3D), VLF, contracted studies and drilling prices in Spain, RTK and
  IGN's free correction service, level loggers, and the fit per Spanish setting.
- Recommended: a 100 m water-level meter, then a 4-electrode OhmPi meter for vertical
  soundings, about €1,700-2,000. Owner's ruling (decision 0042, supersedes 0008): nothing is
  bought or built; surveys are hired when a spot needs one.
- Prompt 17 written (water levels typed at the well with no coverage, from any source);
  MASTER_PLAN §2, §4.8, §6 and hard rule 3 updated.
- Not found live: TEM and magnetic-resonance prices in Spain; which VLF transmitters are on
  air; a priced generic dipper from a Spanish shop besides one Amazon listing.

### 15 — Satellite and climate layers (2026-11-27, version 0.19.0)

- Landed (decision 0041): Sentinel-2 through Earth Search and its AWS COGs (80 m overview),
  the five-summer composite per tile, the anomaly against the dry land within 2 km with
  SIGPAC's irrigated enclosures masked; the criterion tried per domain (paired bootstrap
  AUC gain) and used only where admitted (the detailed map lists it as missing until 15a);
  trials in the validation, "not admitted" in the explanation; context layers: EGMS
  ground motion (owner's files in `data/egms`), SIMPA recharge and rainfall (MITECO).
- Live, Almería (ES-AL, 32 min cold): 4 domains validated; the vegetation entered Medio-Bajo
  Andarax (AUC 0.846 → 0.856, gain 0.010 [0.003, 0.016]) and stayed out of Nacimiento,
  Níjar and Campo de Dalías (gain intervals reach 0). A La Mancha box had 4,491 water points
  and none with a yield: nothing measured, so nothing entered.
- Fixed on live data: SIGPAC tiles holding points among the enclosures; 404 tiles at z12.
- Deferred to 15a: AEMET recent rainfall (needs the key), the 10 m vegetation detail.
- VERIFY-LIVE: egms-format (new); egms-terms, keyed-services moved to the owner and 15a.

### 14 — Well registry and learning from the field (2026-11-27, version 0.18.0)

- Landed (decision 0040): the private registry (`store/wells.py`, `data/wells/`) with
  readings, the CSV import (Spanish spreadsheets: `;`, decimal commas, UTM with its EPSG),
  `/api/wells…`, `subphora wells import|summary|validate`; the Beta update with a halving
  weight and a range (`model/learning.py`, `wells.yaml`); the detailed map's layer
  "Índice actualizado con tus pozos", drawn when asked, and the update at a tap with the
  wells that moved it; the index graded against the owner's wells per body, apart from
  IGME's; the wells in an export pack only when ticked; the web panel "Tus pozos".
- Tested: one productive and one dry synthetic well move the nearby cells and nothing
  beyond the range; nothing of the registry in logs, the PDF or an unticked pack.
- Deferred: offline well entries, the national map's update, the owner's levels for depth.
- VERIFY-LIVE: owner-wells (new).

### 13 — Deployment: version 1 on the phone (2026-11-27, version 0.17.0)

- Owner's choice (decision 0039): a mini PC at home, over Oracle Always Free (halved in June
  2026) and Hetzner CAX11 (~€7/month); DuckDNS names it.
- Landed: `deploy/` (compose: API, Caddy with HTTPS and the PWA, nightly backup, optional
  DuckDNS updater; runs as the owner's uid), `deploy/GUIA.md` in Spanish; login (`api/auth.py`,
  `services/auth.py`, `store/auth.py`, `subphora users`); backups (`store/backup.py`,
  `subphora backup create|list|verify|restore|nightly`); sign-in page, manifest and icons;
  Docker ecosystems in Dependabot. The outbox waits (not refuses) on 401.
- Live here: the stack built and run in Docker with `SUBPHORA_DOMAIN=localhost`: 401 without
  a session, login cookie flags, `/sw.js` `no-cache`, a backup made, verified and restored in
  the containers, the phone-sized page signed in and drew PNOA; Chrome found the manifest
  installable. Found and fixed on the way: numba's and fontconfig's caches need /tmp.
- Deferred: the cache and `data/parcels` size cap (follow-ups); off-site backup copies.
- VERIFY-LIVE: home-deploy (new).

### 12 — Per-area report and professional pack (2026-11-26, version 0.16.0)

- Landed: `report/` (decision 0038): `GET /api/parcel/{id}/report.pdf`, a PDF (WeasyPrint)
  with the area, mean index and confidence, index and confidence maps with outline and
  numbered candidates, every candidate's score, explanation, depth, cost and legal status,
  the measured skill, field records, every source with date, attribution and licence, the
  limitations and the disclaimer; `GET …/pack.zip?media=` adds `layers.gpkg`, COGs (index,
  confidence, depth), CSV tables and a manifest of what is missing. Buttons in the panel.
- The Spanish catalogue is now `web/src/i18n/es.json`, shared by the app and the report.
- The detailed map also writes its outline and a depth grid (`model.depth_grid`, the same
  rules as `depth_at`); maps computed by 0.15 are computed again.
- Tests: sections and attributions in the PDF text, missing depth, cost and observations
  written as missing, the GeoPackage and COGs opened with their CRS, media only when asked,
  refusals; Playwright checks the download links.
- Prompt edits: 13 (ship `web/src/i18n/es.json` and Pango/HarfBuzz in the API image).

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

Entries for sessions 00 to 03 are in `docs/archive/roadmap-session-log-00-03.md`.

Copyright (c) 2026 Almoon-D. All rights reserved.
