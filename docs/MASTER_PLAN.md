# Master plan

The design. Sessions build it; they do not relitigate it. A change of design is an owner
decision, recorded in `docs/decisions/` and then reflected here. The owner's original request
is `docs/BRIEF.md`; where this plan differs from it, an owner ruling in `docs/decisions/`
says why (0003).

## 1. Goal

Subphora estimates where groundwater is most likely to be found, anywhere in Spain, from
public data and field evidence, and says how sure it is. It is a product for landowners,
farmers and the people who advise them, anywhere in Spain, and is built so that other
countries can be added later (decision 0014). Its first users are the owner and a few
non-technical people of a family farming company (dry farmland, olive groves and almond
orchards); their land is the test area, which lives in private configuration and never in
the repository. Nothing in the code or the design favours one area of Spain. Nothing is
sold before the owner has tested the finished project on his land; the permissions a sale
would need are tracked in `docs/commercial-use.md` (decision 0015).

For a location (a cadastral reference, a SIGPAC reference, an address, a municipality,
coordinates, or a point or polygon drawn on the map) the app shows:

1. **Where:** a water-potential map of all of Spain at a coarse scale, refined to a detailed
   map around a selected parcel, with ranked candidate spots.
2. **How deep:** the estimated depth to water where piezometric data allows it, with its
   uncertainty and a drilling-cost range.
3. **How sure:** a confidence layer next to every score, the contribution of every input,
   the inputs that are missing, and how well the model performs against known wells in that
   area, including an explicit "no better than chance here" when that is the case.
4. **Whether drilling is allowed:** the competent water authority, the groundwater body and
   its legal status, and the main rules that apply, as plain-language guidance with the
   official source and its date. It is never legal advice.
5. **What lies below:** terrain layers (slope, drainage, wetness), the dip of the rock
   layers where the geological map records it, the soil map, and an interpretive geological
   cross-section along a line the user draws, always marked as interpretation.
6. **In the field:** the user's live GPS position on a detailed map, guidance to a candidate
   spot, and observations (notes, photos, voice memos, track) recorded without coverage and
   synced later.

"Done" for version 1 (after session 13): the owner types a cadastral reference, sees the
parcel with the official layers and our water-potential map, opens the per-parcel report,
walks to the best candidate spot with a phone, and logs a field observation there.
After version 1: a well registry whose results update the map (14), satellite and climate
layers (15), and the hardware plan (16).

The product never claims to see water. It estimates a likelihood and shows what would
reduce the uncertainty.

## 2. Non-goals

- No dowsing, no "water detector" claims, and no method without a physical basis (phone
  magnetometer apps, commercial "natural electric field" water detectors). The app never
  presents an estimate as a certainty.
- No cadastral owner (titular) data: only the non-protected cadastral data is fetched or shown.
- No legal advice: legal output is guidance with its source, date and a disclaimer.
- No LLM or other generative AI in the product. The model is a transparent weighted overlay,
  later calibrated statistically (decision 0006). Field data is never sent to an LLM.
- No native mobile apps: one progressive web app for PC, Android and iPhone (0004).
- No scraping and no use of a service against its terms. No Google Maps (decision 0020).
  Data whose terms forbid storing it is never cached or used offline.
- No paid service, paid API or recurring cost without the owner's approval in a decision.
- No unprompted recommendations to hire a hydrogeologist or other professional. The
  professional export pack (session 12) exists for when the owner chooses to use one.
- No field instrument is bought or built (decision 0042): subsurface measurements come from
  surveys the owner hires when a spot needs one (§4.8).

## 3. Constraints

**Budget.** Public open data first, free tiers, zero recurring spend by default. Any paid service or API, however cheap, needs the owner's approval in a decision first
(0011).

**Data sources** (each verified live in session 01, recorded in `docs/knowledge/`):
Catastro (WMS; INSPIRE WFS for parcel geometry), SIGPAC (FEGA), IGN/CNIG (PNOA orthophoto,
MDT02/MDT05/MDT25, CartoCiudad geocoder), IGME (MAGNA 1:50,000 and the continuous GEODE, 1:200,000 lithostratigraphic
and permeability map, hydrogeological map, water-point database and its borehole logs), MITECO and the basin
authorities (groundwater bodies and status, piezometric network, rivers, public water domain,
zona de policía, basin plans), the regional water agencies of the intra-community basins,
Copernicus (Sentinel-2, EGMS), AEMET; the structural data of the geological maps
(bedding dip and strike), and a soil map (SoilGrids 2.0,
decision 0013). The catalogue of every host, its terms and limits is
`config/defaults/sources.yaml`. Foral cadastres (País Vasco, Navarra) are not
supported yet (decision 0010), they will be implemented once subphora is finished.

**Jurisdiction.** All of Spain for maps, search, the model and the legal filter, with the
same code and the same quality everywhere (decision 0022): every map theme has a national
baseline, replaced where a region, province or basin authority publishes a more detailed
official service that qualifies under one rule for every region (decision 0023); and the legal rules are loaded for every river-basin district and every regional
water law. Where field tests happen does not shape the product; no session prompt names a
region. A district whose rules could not be read says "rules not loaded", with the reason.

**Areas and countries** (decision 0014). An area is an ISO 3166 code: country (ES) > region,
the autonomous community (ES-CT) > province (ES-B). Water management is a parallel
hierarchy, because basins cross regions: river-basin district (ES050) > groundwater body.
Every catalogued service records its coverage in these codes. Everything specific to Spain
(reference formats, cadastre and SIGPAC rules, CRS choice, territories not supported, legal
rules) lives in a country module, so another country is a new module and new data, not a
change to the model, the API or the front end.

**Coordinates.** ETRS89 / UTM zones 29, 30 and 31 (EPSG:25829, 25830, 25831) on the mainland
and Balearics, chosen by the parcel's location; REGCAN95 / UTM 28N (EPSG:4083) in the
Canaries; Web Mercator (EPSG:3857) only for display tiles; the national grid in ETRS89-LAEA
(EPSG:3035), with a separate Canaries grid. `pyproj` does every transformation; no
hand-written coordinate maths.

**Licences and politeness.** Every layer and report carries the attribution its licence
requires (Catastro, IGN/CNIG, IGME, MITECO, Copernicus). Every external host has a
rate limit and cache lifetime in `config/`; the HTTP client sends a generic `subphora/<version>`
User-Agent and no personal contact data.

**Privacy.** The owner's test area, parcels, farms, wells, field notes, photos, voice memos and
tracks are private: stored only on the owner's devices and server, never committed (`data/`
is git-ignored), never in fixtures (tests use public or synthetic parcels spread across
Spain), never sent to an LLM.

**Runtime.** Each part in the language best suited to it: Python for the backend and data
processing (its geospatial and geophysics libraries have no equal), TypeScript for the front
end. Every toolchain and dependency at its newest release, even before the ecosystem has
fully caught up (0011): Python 3.15 and the newest stable Node (26 until Node 27's stable
release in April 2027, decision 0016), each pinned in one file (`.python-version`, `.nvmrc`)
and covered by Dependabot. Network I/O is
asyncio (`httpx`); CPU-bound raster work runs in a process pool, never in the event loop.
Money is `Decimal`; datetimes are timezone-aware UTC, shown in `Europe/Madrid` (or
`Atlantic/Canary`) through `zoneinfo`.

**Copyright.** Every file that can hold a comment carries the notice
`Copyright (c) 2026 Almoon-D. All rights reserved.` as its first or last line; files that
cannot (JSON, lock files, `.python-version`, binaries, empty markers) and third-party data
(fixtures) are exempt by an explicit list. A test enforces it (0011).

**Interface.** Spanish, every string translatable from day one. Field mode has large controls,
high contrast for sunlight, and works with gloves.

**Hosting.** A mini PC in the owner's home (decision 0039), chosen in session 13 over a free
cloud tier and a cheap paid server; the package runs on any Linux machine, x86-64 or ARM64
(decision 0007), so moving is a restore of a backup. A free DuckDNS name follows the home
connection's address. For development it runs locally (`make dev`).

## 4. Architecture

```
 browser / phone (PWA)                       server (owner's host)                 public services
 ┌──────────────────────────┐   HTTPS   ┌──────────────────────────────┐  HTTPS  ┌───────────────┐
 │ web/  React + TypeScript │ ────────► │ api/  FastAPI                │ ──────► │ Catastro, IGN │
 │ MapLibre GL JS map       │ ◄──────── │ services/ orchestration      │ ◄────── │ IGME, MITECO  │
 │ IndexedDB: field data,   │           │ model/  legal/  geo/         │         │ basins, FEGA  │
 │   offline packs, outbox  │           │ sources/ polite cached client│         │ Copernicus    │
 │ service worker (offline) │           │ store/  SQLite + file cache  │         │ AEMET         │
 └──────────────────────────┘           └──────────────────────────────┘         └───────────────┘
 batch: `subphora national build` → national potential grid → raster tiles (PMTiles) served by api
```

### 4.1 Front end (`web/`)

A progressive web app (Vite, React, TypeScript, MapLibre GL JS), installable on Android and
iPhone (decision 0004). The map fills the screen, under a search box; one sheet says the next
step and then the answer, and one menu holds everything that is not about the land chosen
(decision 0062). A tap chooses the whole parcel under it. Two modes:

- **Research mode:** search (cadastral, SIGPAC, address, municipality, coordinates, drawn
  point or polygon); switchable layers with opacity and legend; the national and parcel
  potential maps; terrain, dip and soil layers; tap-to-explain; ranked candidate spots;
  parcel comparison; what lies below a tapped point or a drawn line (§4.4); report export; the owner's well
  registry and the detailed map's layer updated with it (§4.3 Learning); the owner's farms,
  named groups of cadastral parcels opened as one area, and farms proposed from a list of
  references by which parcels lie next to each other, never by owner (decision 0050).
- **Field mode:** live position with accuracy circle and heading; distance and direction to
  a chosen spot; observations (note, photo, voice memo) and track; downloaded offline packs.
  IndexedDB is the device's source of truth: every observation is written there before the
  UI confirms it, and an outbox syncs it later with an idempotency key (§4.7).

Base maps: PNOA orthophoto (default) and IGN maps; no Google maps (decision 0020). Official layers come from their WMS/WMTS services directly,
or through the server's caching proxy where a service lacks CORS or EPSG:3857 (session 01
records which); a tap on the map asks the server what the switched-on layers hold there,
and it shows only the fields the layer catalogue allows (decision 0021). A regional layer
is drawn only inside its official boundary, clipped by the browser over the national layer,
and a tap there asks it first (decision 0024).

### 4.2 Server (`src/subphora/`)

A FastAPI application (`subphora serve`) and a CLI (`subphora …`), in layers:

| Package | Role | May import |
|---|---|---|
| `domain/` | frozen models: references, estimates, explanations, legal status, observations | nothing of ours |
| `config/` | settings schema and loader | `domain` |
| `sources/` | one async client per external service; catalogue, rate limits, cache, attribution | `domain`, `config` |
| `countries/` | one module per country (`es/` first): area codes, reference formats, CRS rules, territories not supported | `domain`, `config` |
| `geo/` | CRS choice, reprojection, clipping, raster and vector operations, terrain derivatives | `domain`, `config` |
| `model/` | criteria, scoring, confidence, explanation, candidates, validation, calibration, depth, cost | `domain`, `config`, `geo` |
| `legal/` | authority lookup and rule evaluation from rules held as data | `domain`, `config` |
| `store/` | SQLite for private data and job state; file cache for rasters and tiles | `domain`, `config` |
| `services/` | use cases: fetch inputs, run the model, assemble a parcel analysis | all of the above |
| `report/` | per-parcel PDF and professional export pack | `domain`, `config`, `services` |
| `api/`, `__main__` | HTTP and CLI boundaries | everything |

Each boundary is an import-linter contract added by the session that creates the package.
`model/` and `legal/` never import `sources/`: they receive data, so they are testable
without network.

### 4.3 The water-potential model (decision 0006)

**Two scales.**
1. **National:** a grid of all of Spain (default 100 m, in `config/`) from nationwide inputs.
   It is precomputed by `subphora national build [--region …]`, published as raster tiles,
   and is what the user sees when the app opens.
2. **Parcel:** computed on demand around a selected parcel (parcel plus buffer, default 5 m,
   with MDT02 where available), from detailed inputs, and cached per parcel.

**Criteria.** Each input becomes a 0–1 suitability through a lookup table or function in
`config/`, with the source of every weight and class recorded:
lithology and permeability, structure (faults, lineament density, and the dip of permeable
layers where it is recorded), terrain (slope, topographic wetness index, drainage proximity),
soil infiltration capacity, groundwater-body status, distance to and yield of known
water points, piezometric depth, the late-summer vegetation anomaly (decision 0041) and the
distance to places named for water in IGN's Nomenclátor (decision 0048); these last two
enter only the domains where validation shows they add skill.

**Score.** A weighted linear combination over the inputs available at that cell, with the
weights renormalised over what is present. Until it is calibrated (session 07) the score is a
**relative potential index**, labelled as such, never a probability.

**Confidence (0–1, with labels low/medium/high at thresholds in `config/`).** Combines the
share of total weight whose inputs are present, how well each input's resolution fits the
cell, the age of each input, the distance to the nearest validation evidence, and the
model's measured skill in that hydrogeological domain. Missing data lowers confidence; it is
never interpolated silently.

**Explanation.** For any cell: the score, each input's value and contribution, each input's
source, date and resolution, the missing inputs, and the confidence breakdown.

**Inside an area.** The index is too coarse to tell the spots of one farm apart, so the
detailed map also compares them with each other: up to five zones, the first to look at
first, by the ground of the 1:50,000 geological map (decision 0059) and then by the height
above its lowest part, where the water lies deeper. It is an order with its reasons and how
far each was tested, never a score. Where neither differs there are no zones, and the app
says so and which ground measurement would tell (decision 0060). The map gives each ground its
colour, shaded by height without a jump, and a thin line between zones (decision 0067). The
order of the grounds comes with how it did on old boreholes: it tells which of two near each
other found water, and does not prove which gave more (`subphora comparison check`, decisions 0069
and 0070). Beside the zones, the nearest old public boreholes are listed
with what they gave, as facts of their places and never as an estimate for the farm (0068).
So are the wells with a water right within 3 km, where the basin's register is public: how many,
how deep they go with how often that range held, and the nearest (0073).

**Views of an area.** The zones' colours mean something only inside their farm, so they are the
third of three views (decision 0070). The first two keep one scale for every farm, with the part
this one holds marked on it: the depth to the water in metres, and the chance of water, which is
how many of 100 old State boreholes on ground of the same kind found it, with its interval. That
share is a count of past boreholes, not the index turned into a probability. Over any view, dots
mark the places around where water was seen or a borehole failed; each speaks of its own place.

**Candidates.** The top cells of a parcel, by zone and then by score, among those above a
minimum confidence, separated by a minimum distance (both in `config/`), saying when the first
ones tie, each with its zone, score, confidence, estimated depth and legal status. For their
order alone, an input a cell lacks counts at the worst its lookup gives, so a missing input
never moves a spot up and moves it down by its share of the weight at most (decision 0066).

**Validation and calibration (07).** Against public water points (productive where yield is
recorded; dry where a source says so) with spatial block cross-validation: AUC with a
bootstrap interval per hydrogeological domain. Where the interval's lower bound is not above
0.5 the app says "no better than chance here". Where enough labelled wells exist (threshold
in `config/`), a calibration turns the index into a probability with an interval; elsewhere it
stays an index.

**Depth and cost (07).** Water-table elevation is interpolated only within one groundwater
body from piezometric levels, following the land in part as the levels around do, with
uncertainty growing with distance, with the depth and with the piezometers' disagreement. The
range is set by estimating each piezometer from its neighbours alone (`subphora piezometry
check`, decisions 0053 and 0063). Beyond a maximum distance (in `config/`) the depth comes from
the dated levels of the inventory's old wells around, said to be old, with a range set the same
way (`subphora piezometry check-old-wells`, decision 0064), and is "unknown" where those are
too few. The owner's wells read with the pump at rest join them as
private levels of their own body, computed when asked beside the public depth, never
written into the public data, and never from a reading taken while pumping (decision
0043); time since the pump stopped is labelled as the only evidence of rest, never as a
stable level (decision 0044). Depth = ground elevation (LiDAR) − water-table elevation,
with propagated uncertainty, flagged as unreliable in karst. Drilling cost = depth range ×
cost per metre plus fixed costs (`Decimal`, in `config/` with source and date).

**Trends (21).** Each piezometer with a long enough series carries the trend and annual
cycle of its level with a bootstrap interval, without the readings its sources mark as
taken while pumping; too few years is an explicit state. A candidate shows, beside its
depth, the depth in 10 and 20 years "if the trend continues": a scenario with its range,
never a forecast and never past 20 years (decision 0049): tested on the past, the trend told the
future worse than assuming no change (decision 0071).

**Droughts.** Beside the depth, a spot says whether its water lasts (decision 0071): how far it
falls below its usual level in the worst month since 2004, the depth at which a well stays in the
water and whether the level has been falling for years, from the piezometers of its body around
it; and which rain it follows, that of the last months, that of several years or none (decision
0072). Every figure carries how often it held on piezometers left out; "unknown" says why.
It never says what a pump would draw down, nor how much water there is.

**Recharge.** A land's answer says how much rain soaks down under it in a year, in a dry year, and
how many years are good (decision 0076), from the national water-resources model on 500 m cells:
of the area, not of a spot. It comes with the range two versions of the model agree on and how
often, and as a reference, not a permit. Where the model counts none, "unknown".

**Learning (14).** The owner's well results (depth, flow, dry or productive) and field
observations update the probabilities locally: a Bayesian update of the calibrated prior with
a spatially decaying likelihood whose range is in `config/`. A machine-learning model is
considered only once the labelled wells pass a threshold in `config/`, and only if it beats the
transparent model under the same validation.

### 4.4 Geological cross-section and most probable composition (session 08)

Along a line the user draws, the app draws an interpretive section of the ground: surface
elevation from LiDAR, the geological units cut by the line, their dips projected downward,
public borehole logs near the line, and the water-table estimate of §4.3 where it exists.
It is labelled "interpretation" throughout, with confidence falling with depth and with the
distance to the nearest measured dip; a borehole is drawn but is no evidence of the mapped
unit (decision 0054); below the deepest evidence the section is drawn as
unknown, never extrapolated without a mark. No national 3D model of the subsurface exists,
so this view never pretends to be one.

Beside it, and shown first, the same section gives the **most probable composition** (decision
0061): for every 10 m down to 300 m, the group of materials the evidence favours and the
second one. The evidence is what near public boreholes crossed at that depth (the logs of
IGME's inventory and of the former land-reform institute, decision 0068), weighted by distance, and what logs usually cross: those of the region, the nearer the more
(decision 0065), and Spain's under the material the geological map names at the surface. It is
labelled "estimate", never a probability: each row carries how often such an estimate was
right on boreholes left out of it, and one right less than half the time is drawn as not
clear. It is a sum of weights, no generative AI (§2). A line through a tapped point needs no
drawing and no detailed map. The water table is drawn with the level of a drought under it, and
the material at its depth says how water usually lies in it, as usual and not as measured.

The same section, repeated on parallel west-to-east lines across a finished detailed map,
makes the block of ground under the area (decision 0051): drawn in 3D to turn and cut, each
column its own section column, nothing interpolated between them, with the water table and
its trend as a scenario, or in a drought. It opens on the most probable composition, with the interpretation
one choice away, each under its label. One chooses what to look at (decision 0075): the water, which
is the part under its level of the ground that gives it, or one material, and the rest turns faint;
wells and the constructions of the IGN's map stay whole. Thin sheets one way, a net of
thicker ones or whole ground say how well the estimate holds there (decisions 0077 and 0078), and what is doubtful can be set aside.

### 4.5 Legal filter (session 09)

From the location: the river-basin district and competent authority (a Confederación
Hidrográfica, or the regional water agency of an intra-community basin), the groundwater
body and its legal status, and the rules that apply: the article 54.2 regime of the Water
Law (up to 7,000 m³/year) and when it needs authorisation, regional water laws, distances to
existing wells and to the public water domain, the basin plan's limits on new abstractions,
and the drilling permits. Rules are data in `config/legal/`, each with the official source
(BOE, the regional official gazette, the basin plan), its date and the date it was checked;
the engine evaluates them and returns "probably not allowed", "conditions apply", "no blocking
rule found" or "rules not loaded for this basin". Every output carries the disclaimer.

### 4.6 Reports (session 12)

`report/` renders a per-parcel PDF (WeasyPrint) that a hydrogeologist or water authority can
read: maps, candidates, scores with confidence, explanations, validation skill, depth and
cost ranges, legal guidance, every source with its date and attribution, and the
limitations. Field records belong to the area by its outline (decision 0055). The
professional export pack adds a ZIP with the layers (GeoPackage, COG) and
tables (CSV).

### 4.7 Field mode and offline

- **Positioning:** the browser Geolocation API with its reported accuracy circle. A position
  only counts as "at the spot" within a distance in `config/`, and never if the accuracy is
  worse than that distance.
- **Observations:** append-only records (UUIDv7 ids, UTC time, position with accuracy,
  kind, payload and media as IndexedDB blobs). An edit is a new version, never an overwrite.
  The server accepts the same id twice as one record, so a retried sync never duplicates or
  loses data.
- **Offline packs (11):** for the selected parcels and a buffer, the PNOA tiles, our
  potential and confidence layers, and the parcel geometry (Catastro's terms forbid tiled
  requests and massive downloads, so no cadastral tiles), at zooms in `config/`,
   stored by the service worker with persistent storage requested.
- **Well readings (17):** a water level typed at the well (its reference, who read it, the
  pump's state) is kept on the device and sent by the same outbox to the well registry;
  the device keeps the registry as last read, to pick the well with no coverage.
- **Data safety:** a manual export of all unsynced data to a file, and a visible count of
  unsynced records.

### 4.8 Room for hardware

Decision 0042: no instrument is bought or built; the owner hires a survey when a candidate
spot justifies it, and the options and prices are in `docs/knowledge/field-instruments.md`.
The design keeps two things open: observations have a `kind`, so an instrument reading or a
survey line would be a new kind rather than a new store; and a measurement that injects
current is gated by the safety checklist of hard rule 3, which the session that first
controls or imports instrument data would enforce in code.

### 4.9 Deployment (session 13)

Docker Compose (`deploy/`) with the API, a Caddy reverse proxy (HTTPS with automatic
certificates, the static PWA, `/sw.js` never cached) and a nightly backup, on any Linux host
(x86-64 or ARM64); the owner's step-by-step guide is `deploy/GUIA.md`. A login for the few
users (`subphora users`, scrypt hashes, a session cookie that is HttpOnly, Secure and
SameSite=Lax, a lockout after repeated failures); every API route but the login and the
health check needs a session. Nightly backups of `data/` (the cache left out) to a folder
the owner chooses, each read back in full (the restore test) before old ones are pruned;
`subphora backup restore` keeps what it replaces. Secrets only from the environment
(`deploy/.env`), nothing private in an image (decisions 0007, 0039).

## 5. Layout

```
src/subphora/
  domain/     frozen models, imports nothing else of ours
  config/     settings schema and loader
  sources/    external-service clients and the source catalogue          (01)
  countries/  country modules: es/ (references, areas, CRS rules)        (02)
  geo/        CRS, reprojection, clipping, terrain derivatives           (02, 05)
  model/      water-potential model, validation, depth, cost, section    (05, 07, 08)
  legal/      legal filter                                               (09)
  store/      SQLite for private data, file cache                        (02)
  services/   use cases                                                  (02)
  report/     PDF and export pack                                        (12)
  api/        FastAPI app                                                (02)
web/          the PWA: Vite, React, TypeScript, MapLibre GL JS           (02)
config/       defaults/, owner.yaml, legal/ (rules as data)              (09)
data/         private data and caches, git-ignored                       (02)
deploy/       Docker Compose, Caddy and the owner's guide                (13)
```

The number is the session that creates each package.

## 6. Build path

Each session ends in something the owner can see or run. The table with status is in
`docs/ROADMAP.md`; each prompt is in `docs/sessions/`.

| # | Session | The owner sees |
|---|---|---|
| 01 | Verify data sources, terms and legal rules | `subphora sources check` prints the status of every service; a knowledge file per source |
| 02 | First end-to-end slice | `make dev`: type a cadastral reference, see the parcel on PNOA with the cadastral layer |
| 03 | Official layers | Water, geology (with dip symbols) and soil layers, IGN base maps, opacity and legend |
| 04 | More ways to search | SIGPAC, coordinates, municipality, address, drawn point or polygon |
| 05 | National potential map v0 | All of Spain coloured by potential index, with its confidence layer and the slope, drainage and wetness layers |
| 06 | Parcel detail | High-resolution parcel map, tap-to-explain, ranked candidates, parcel comparison |
| 07 | Validation, depth and cost | Model skill against known wells per area; estimated depth and drilling-cost range |
| 08 | Geological cross-section | Draw a line, see an interpretive section of the ground below it, marked as interpretation |
| 09 | Legal filter | Authority, groundwater-body status, key rules and the "probably cannot drill" flag |
| 10 | Field mode | GPS position, guidance to a spot, observations and track without coverage, then sync |
| 11 | Offline map packs | Parcels downloaded for use with no coverage |
| 12 | Report and professional pack | The per-parcel PDF and the ZIP |
| 13 | Deployment | The app on the owner's chosen host with login, installed on a phone: version 1 |
| 14 | Well registry and learning | Logged wells and outcomes update the map |
| 15 | Satellite and climate layers | Late-summer vegetation anomaly (irrigation masked), ground motion, rainfall |
| 16 | Hardware planning | Options compared with prices; the owner decides |
| 17 | Water levels in the field | A level typed at the well with no coverage reaches the registry and the depth to water |
| 18 | Soil profile, soil water and 3D view | A tap shows the soil to 2 m with its available water in mm; the detailed map tilts in 3D (context, not the index) |
| 19 | Evidence of past water | Places named for water, the historical maps and the 1956-57 flight on the map; the names tried per domain before they count |

Copyright (c) 2026 Almoon-D. All rights reserved.
