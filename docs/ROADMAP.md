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

Ideas worth building that are not scheduled are in `docs/IDEAS.md` (decision 0058).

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

- VERIFY-LIVE(farm-zones): on one of the owner's farms, zone 1 is believable to whoever knows
  the land, any well there agrees, the shades (0.34.0) read well on the phone outdoors, and the
  old boreholes listed near it (0.35.0) are ones the neighbours know.
  Queued by 0.30.0; needs the owner's farm.

- VERIFY-LIVE(views-phone): on the owner's iPhone, outdoors: the switch over the map, the three
  views told apart without help, and a tap on a pink dot. An emulated iPhone passed on 2026-12-25.
  Queued by 0.36.0.

- VERIFY-LIVE(old-wells-phone): on the owner's iPhone, a place with no piezometer near gives a
  depth "de pozos antiguos" that agrees with what neighbours say of their wells. Queued by
  0.33.0.

- VERIFY-LIVE(redesign-phone): on the owner's iPhone, without help: find the land, tap it, read
  where to start, and drag the sheet with a finger (the installed app too, with its notch). An
  emulated iPhone with live data passed on 2026-12-24. Queued by 0.32.0.

- VERIFY-LIVE(below-phone): on the owner's iPhone, tap a parcel, the "Debajo" tab, turn and
  lengthen the line, tap the drawing; and "Ver el subsuelo en 3D" once the detailed map is done. An
  emulated iPhone passed on 2026-12-24. Queued by version 0.31.0.

- VERIFY-LIVE(drought-phone): on the owner's iPhone, "¿Aguanta la sequía?" reads well in the
  answer and at a tapped spot, and the dotted level is told apart in the section. Queued by 0.37.0.

- VERIFY-LIVE(recharge-phone): on the owner's iPhone, "¿Cuánta lluvia se filtra?" reads well in
  the answer of a real farm, and is not taken for a permit. IGME's outage of 2027-01-01 kept a
  real farm's whole map from being computed; its figures were checked alone. Queued by 0.40.0.

- VERIFY-LIVE(block-phone): on a real phone, the block turns with one finger, pinches, cuts,
  sets the water or a material apart (0.39.0), the three textures are told apart and it turns smoothly (0.43.0) and a tap explains a cell; a Pixel 7 emulation on live data passed on 2026-12-09 (tap,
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

- VERIFY-LIVE(chg-ide): every path on `idechg.chguadalquivir.es` redirected to an error page
  from the cloud session; find the CHG's OGC endpoints (MITECO's national services cover
  the bodies meanwhile). Queued by 01; unblocked by a browser look at the CHG geoportal.
- VERIFY-LIVE(dry-wells): a public record of dry or failed boreholes (IGME BDAguas, basin
  registers) for the national index. IRYDA's sheets hold about 400 (decision 0070), enough for a share
  per kind of ground and not for one per domain. Until one exists, validation is presence-background and no domain is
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

- BOE notices of groundwater concessions give coordinates and yearly volume in the basins without
  a public register (some 240 candidates a month). They name the applicant: read, never stored. (0073)
- The rain each piezometer follows was measured with levels and recharge up to September 2024:
  measure it again when MITECO publishes more months (`subphora piezometry rain-memory`). (0072)
- IGME's old electrical soundings (its SIGEOF service): 11,849 positions are public, the
  measurements only on request (sigeof@igme.es). Ask before the owner pays for new ones. (0068)
- The order of the grounds is still not proven (0069): the owner's wells, or more pumping tests
  near each other, would settle it.
- Pillow 13.0.0 has an open advisory with no fixed release (CVE-2026-137940: a crash in
  `ImageMath`, which Subphora never calls; it only opens images in `geo/render.py`).
  Dependabot opens the security pull request once a fix exists. (maintenance)
- three 0.188 was three days old on 2026-12-24 and changes how fill lights look:
  check the 3D view and the block when it arrives. (maintenance)
- Drop the `typescript` 6.0 package when typescript-eslint stops requiring it (0056). (maintenance)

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

- The estimated composition ignores the measured dips (level with the ground, layers of a
  tilted series are missed) and the owner's own wells: a log column in the well registry
  would be its best evidence. (0.31.0)
- Old wells and a far piezometer together (beyond 1.25 km) looked 10-20 % better on 95 cases:
  worth measuring on all of them. (0.33.0)
- Within a farm whose nearest piezometer is far, the depth follows the land less than the 0.93 m
  per m measured inside a body (0060): one rule for both would be cleaner. (0.33.0)
- Outside every groundwater body the depth stays unknown although old wells may be near: there
  is no piezometer there to check them against. (0.33.0)
- More logs would improve the composition more than any formula tried: the sample asked 3,420
  of the inventory's boreholes; one asking them all takes some hours. (0.33.0)
- The section's answer is about 280 KB per kilometre of line (every cell spelled out); a
  compact encoding would help phones on mobile data. (08)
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

### Owner request — Smaller columns in the 3D block (2027-01-01, version 0.43.0)

- The owner asked for smaller squares in the block's image, read as the steps at the farm's edge.
- Landed (decision 0079): up to 80 columns a side, the edge cut along the outline, fewer boxes drawn.
- Live (cloud): a real farm's block at 40, 80 and 120 columns a side, in 3, 8 and 18 s.
- VERIFY-LIVE: block-phone.

### Owner request — Lines with volume in the 3D block (2027-01-01, version 0.42.0)

- The owner wanted the lines themselves in 3D.
- Landed (decision 0078): sheets that cross the ground, told apart from every side on an emulated
  phone with a real farm's block. How smoothly it turns on a real phone is not measured.
- VERIFY-LIVE: block-phone.

### Owner request — Lines on what is doubtful in the 3D block (2027-01-01, version 0.41.0)

- The owner asked for lines one way under 50 %, a net to 75 % and no lines above, and whether to
  move the limits.
- Landed (decision 0077): the three textures, their legend over the drawing, "Ocultar lo dudoso".
- Measured (`composition check`'s sample, IGME, cloud): right 47, 66 and 82 %, so both limits stay.
- Seen on a real farm's block, emulated phone: the three are told apart. Of its cells 81 % are
  doubtful, of the water's about half, nearly all of them deep.
- VERIFY-LIVE: block-phone.

### Owner request — How much rain refills the aquifer (2027-01-01, version 0.40.0)

- The owner asked whether the water of the rain can be told apart from the lasting one, how often
  and how much; and agreed to one line in each land's answer, not another map.
- Landed (decision 0076): m³ a year that soak down, in a dry year, and how many years are good; the
  range it can be trusted to; that it is no permit. Report too. Mainland and both archipelagos.
- Measured: two versions of the official model agree within half and double at 59 % of 427 places.
  Cells averaged instead of added year by year: the good years change by 0.4 of 10 at most in 95 %.
- Live (cloud): SIGPAC answered; IGME still HTTP 500, so no real farm's whole map was computed.
- VERIFY-LIVE: recharge-phone.

### Owner request — Choosing what to see in the 3D block (2027-01-01, version 0.39.0)

- The owner asked to choose one material, water among them, and see the rest faint; wells and
  constructions whole; no probabilities there.
- Landed (decision 0075): that choice, the block's other wells (the owner's, control wells, water
  rights, old wells with a level) and the IGN's constructions (new service `ign-base-tiles`).
- Changed from the request, said to the owner: water is not one more layer but the part under its
  level of the ground that gives it.
- Idea kept in `docs/IDEAS.md`: the farmer's own soil samples.
- Live (cloud): the tiles of a 5 km box around Daimiel in 2.4 s (42 tiles; over 1,000 constructions,
  the largest drawn and the block says so), of a farm in 0.5 s. IGME answered HTTP 500 to everything
  that day, so the choice was first seen on the synthetic block.
- Live, later that day, IGME back: a real farm in 35 s, its block in 15 s; the water and
  each material stand apart, wells and constructions in place (emulated phone). Of the water's
  cells, 3 % are "not clear" in the top 30 m, 45 % from 30 to 60 m and about 75 % deeper, and the
  block draws them all alike: whether to say so there is the owner's choice (0075).
- VERIFY-LIVE: block-phone.

### Owner request — Wells and pumps around the farm (2026-12-25, version 0.38.0)

- The owner asked to find neighbouring pumps on the aerial photo, as signs of lasting water.
- Landed (decision 0073): the wells with a water right of the Guadiana's and the Duero's public
  registers: how many within 3 km, how deep they go, the nearest ones, and a mark of their own on
  the map. Report too. Elsewhere it says that there is no register to read.
- Measured: depth from the 20 nearest, median error 16.5 m (Guadiana) and 24.9 m (Duero), half of
  what the basin's median gives; the range held 8 of 10.
- Measured and left out (decision 0074): marks guessed from the photo; right in 43 % of cases.
- Live (cloud): 0.8 s around Daimiel (692 wells), 0.6 s around Medina del Campo (61).
- Deferred: BOE notices for the other basins (Follow-ups). VERIFY-LIVE: none.

### Owner request — Whether the water lasts (2026-12-25, version 0.37.0)

- The owner asked to see the nature of the water: moving or still, of the rain or permanent.
  Turned into what can be measured: does it last through a drought, and which rain feeds it.
- Landed (decision 0071): how far the water falls in a drought, the depth that stays in the water
  and whether the level has been falling, in the answer, the tapped spot, the section, the 3D block
  and the report. Landed (0072): the rain the level follows.
- Measured on piezometers left out: the range of the fall holds in 80 % of 2,231, the safe depth
  in 90 %; learned up to 2019, in 92 % through the drought of 2020-24.
- Measured and left out: the kind of rock and a learned model (no gain); the trend as a forecast
  (worse than no change), which the scenario now says.
- Moving or still cannot be told from public data: the section says what is usual in the material.
- The levels must be imported again and the maps computed again.
- VERIFY-LIVE: drought-phone.

### Owner request — Colours that mean the same on every farm (2026-12-25, version 0.36.0)

- The owner asked for a switch between depth and chance of water, one scale for every farm beside
  each farm's own, and a colour apart for water that is certain.
- Landed (decision 0070): the switch and its scales on the map; the chance as a counted share of old
  boreholes; dots for known water and failed boreholes; outcomes read from IRYDA's sheets.
- Measured: a chance taken from the nearest boreholes looks good (AUC 0.75) and is mostly the same
  drilling campaign (0.57 from other years), so it was left out. The order of the grounds does tell
  where water was found (80 % of 89 pairs).
- Checked live on land with shallow water and on a public square near Villena, at 209 to 303 m: on
  the shared scale they look nothing alike; on their own scales both look mostly dark blue.
- Follow-ups: the depth and chance maps in the PDF report. VERIFY-LIVE: views-phone new.

### Owner request — Old boreholes and their pumping tests (2026-12-25, version 0.35.0)

- The owner asked what else the app could read by itself to make its maps more precise. Measured
  first: of all that is public only one new source helps, IGME's IRYDA archive.
- Landed (decision 0068): its logs in the composition; the nearest boreholes, with their pumping
  tests and remarks, beside the zones and in the report. Landed (0069): the order of the grounds
  tested on them, kept, and said to be not proven.
- Measured: composition 51 to 61 % right on 122 of its boreholes, no change on the inventory's.
  Over all 2,735 held out, 64 % (inventory 69 %, as before; IRYDA 63 %).
- Measured and left out: an expected flow (honest range of 9 times); heights with decimals (no
  better than whole metres); greenness in dry summers (right in 55 % of pairs).
- Found: 292 of its boreholes share their point with four or more others (up to 46), a stand-in
  for a lost position; they are left out. The rest are where they say (altitude off by 5-7 m).
- Live (cloud): 15 sheets around Daimiel in 2.7 s; where there is none, 0.6 s.
- Follow-ups: ask IGME for its old electrical soundings.
- VERIFY-LIVE: farm-zones, now also whether the old boreholes read well.

### Maintenance — Suggested spots and missing inputs (2026-12-25, version 0.34.1)

- Landed (decision 0066): a cell that lacks an input is no longer refused as a candidate; the
  order counts what it lacks at its worst. `min_input_share` is gone. The index is unchanged.
- Found on a real farm, which is not in the repository: the dip reached half of it and ruled
  out its valley floor. Its five spots are back there, on a higher index and shallower water.
- Live (cloud): three public 196 ha squares, near Antequera, Carmona and Daimiel, keep the same
  five spots before and after.
- Deferred: nothing. VERIFY-LIVE: none.

### Owner request — Shaded zones (2026-12-25, version 0.34.0)

- The owner asked for a gradient in the zones' colours, and for a challenge to it.
- Found: the zones of one ground are cuts in a height that rises evenly, so the edge between
  them was the drawing's, not the land's; only another ground is a real edge.
- Landed (decision 0067): a ramp per ground, shaded by height; a line between zones; a key with a
  bar per ground on the screen and in the PDF. No order, zone or candidate changed.
- Live (cloud, a real farm of 254 ha, desktop and emulated iPhone 14): two grounds of two zones,
  54 and 59 m of rise; the first zone alone holds 27 m that one flat blue hid.
- Live: IGME's REST service timed out twice before it answered; the map must be asked again.
- VERIFY-LIVE: farm-zones, now also whether the shades read well in sunlight.

### Owner request — More precise estimates (2026-12-25, version 0.33.0)

- Landed: the depth follows the land between piezometers and its range grows with the depth
  (decision 0063); old wells of IGME's inventory give it where no piezometer is near, in the
  map, the taps, sections, blocks and the report (0064); the composition counts what the
  region's logs crossed (0065).
- Measured on what was left out: piezometers, median error 5.0 to 4.4 m, range 19 to 16 m, 81 %
  held; old wells on 417 piezometers, 5.2-5.6 m, 79-82 % held; composition with no log near, 49
  to 54 % right, overall 69 to 70 %.
- Live (cloud): sections near Villarrobledo, Aranda de Duero, Trujillo and Sos in 2-15 s, and the
  detailed map of a point near Aranda in 20 s, its depth from 8 wells read in 1973-1980.
- Limits: the figures inside one farm still change little; the zones (0060) order its spots.
- Deferred: old wells mixed with far piezometers, one rule for the slope inside a farm, more
  logs, depth outside the groundwater bodies (Follow-ups).
- VERIFY-LIVE: old-wells-phone (the owner's iPhone).

### Owner request — A new screen (2026-12-25, version 0.32.0)

- The owner, on an iPhone: the app is hard to use and to look at. Fourteen blocks in one panel,
  and a bar that studied a point instead of the parcel.
- Landed (decision 0062): the map fills the screen; one sheet with the next step and then the
  answer; tabs Dónde, Debajo, Permisos, Datos; one menu; a tap chooses the whole parcel
  (`GET /api/aoi/parcel`, from SIGPAC). No model, score or threshold changed.
- Live (cloud, emulated iPhone and desktop, real parcels): Úbeda with 2 zones and a probable
  prohibition, Antequera with none and water at 17 m, Daimiel at 35 m, Carmona unknown.
- Live: Catastro stopped answering this cloud address, so a tap does not depend on it.
- VERIFY-LIVE: redesign-phone (closes next-step-phone, whose bar is gone).

### Owner request — What most probably lies below, in 2D and 3D (2026-12-24, version 0.31.0)

- Landed (decision 0061): the most probable composition every 10 m to 300 m, in sections and
  blocks, from IGME's borehole logs (new service `igme-boreholes`) and the map, with how often
  it is right; "Solo lo conocido" keeps the interpretation. `subphora composition check`
  measures it. `materials.yaml` reads the materials a text names.
- Landed: "Qué hay debajo" in the bar under the map (no line to draw, no detailed map to wait
  for; turn, shorter, longer) and "Debajo en 3D"; on a phone the section takes the screen.
- Live: 3,420 boreholes asked over all Spain, 612 with a log; held out, right 69 % of 4,498
  rows, 49 % from the map alone. Sections in Alcalá (16 logs), Antequera (9), Daimiel (2) and
  Villalba (none: it says so); a first one took 12 s at most, a repeated one 0.3 s.
- Limits said on the page: within a farm it often changes little (the logs are far apart).
- Deferred: dips and the owner's wells as evidence, IGME's water levels (Follow-ups).
- VERIFY-LIVE: below-phone (the owner's iPhone). Closed: igme-water-levels (an API exists).

### Owner request — Where to drill inside the farm (2026-12-24, version 0.30.0)

- The owner saw each farm all one blue. Cause: a 1:200,000 geology gives a farm one class,
  and fixed colour steps hide the little that is left.
- Landed: the zones inside an area (decision 0060), first on the map, in the bar, at a tap,
  with each candidate, in the PDF, the pack and the offline pack; the materials table
  (decision 0059); `subphora piezometry relief`; a farm fills the phone's map.
- Live (cloud, real SIGPAC parcels, emulated iPhone 14): Antequera 2 zones by ground,
  Daimiel 5 and Trujillo, Lorca and Llerena 5 by height, Carmona 4 by both.
- Deferred: public electrical soundings (Follow-ups).
- VERIFY-LIVE: farm-zones (the owner's farm).

### Owner request — The next step under the map; ideas kept (2026-12-24, version 0.29.0)

- The owner tried the app on an iPhone and saw no water map. Cause: the interface, not the
  phone (decision 0057); our own instructions ("tap the map") were wrong too.
- Landed: the bar under the map, from the first tap to the result and its details; what a
  search answers scrolls into view; `docs/IDEAS.md` with the outside review's good ideas
  (decision 0058, amends 0052).
- Live (cloud, emulated iPhone 15, real services, Antequera): town, closer, tap, water map,
  tapped depth, all from the bar. A first map in a place took about 2 minutes; one next to it, 9 s.
- Deferred: the parcel under the tap as the area (Follow-ups).
- VERIFY-LIVE: next-step-phone (the owner's iPhone).

### Maintenance — Security alerts and December's updates (2026-12-24, version 0.28.1)

- Landed: cross-spawn 7.1.2 (its critical advisories; ESLint's dependency, Windows only);
  PyYAML 6.0.5 and types-PyYAML (replace Dependabot #38 and #39) with every other library at
  its newest release at least 7 days old; uv 0.14.0 in the API image; TypeScript 7.1 for the
  compiler and ESLint (decision 0056).
- Found: #38 and #39 were red for two tests that depended on the day they ran (a cache on
  the real clock, a date expected to start with "2"), fixed on `main` on 2026-12-08. The suite
  with the clock at November 2027 shows no other. A race in rasterio's warning filter could
  fail a build test by chance: ignored for rasterio only.
- Closed: VERIFY-LIVE(dependabot-merge) — #29 (a github-actions update), #31 and #41 merged by
  themselves; the `httpx2` question (tests keep httpx's ASGI transport; nothing needs it).
- Dated values: BOE's four consolidated laws have no change since our reading of 2026-11-26;
  drilling prices are four weeks old, kept.
- Deferred: Pillow's advisory (no fix published); three 0.188. VERIFY-LIVE: none new.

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

Older entries: `docs/archive/roadmap-session-log-00-03.md` (sessions 00 to 03) and
`docs/archive/roadmap-session-log-03b-11.md` (03b to 11).

Copyright (c) 2026 Almoon-D. All rights reserved.
