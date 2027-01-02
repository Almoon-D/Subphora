<!-- Copyright (c) 2026 Almoon-D. All rights reserved. -->

# Changelog

Every version that reaches `main` has a section here; the release workflow publishes it as
the release notes. At most 8 bullets per section, in plain English: what changed for a user,
not a file list.
A new project starts at 0.0.0 with no section; its first session adds `## [0.1.0] - <date>`.

## [0.43.0] - 2027-01-01

- The 3D block of a large farm is made of columns half as wide, so it follows the relief better. They
  are no more certain than before: there are as many boreholes behind them.
- "Solo dentro de la parcela" cuts the block along the farm's boundary, no longer in steps.
- It opens some seconds later on a large farm; turning it weighs about the same.
- Maps already computed must be computed again.

## [0.42.0] - 2027-01-01

- In the 3D block the lines on what is doubtful are now solid: thin sheets that cross the ground from
  side to side, with a gap between them, and turn with it. Where the estimate is so-so, thicker ones
  cross in a net; where it is good the ground is whole, as before.

## [0.41.0] - 2027-01-01

- The 3D block shows how far each part can be trusted, in the same colours: thin lines one way where
  the estimate is right less than half the time, a net of thicker ones up to 75 %, none above that.
- "Ocultar lo dudoso" leaves in sight only what is right at least half the time.
- Checked on 2,735 real boreholes the estimate had not seen: the three are right 47 %, 66 % and 82 %
  of the time, and much the same at every depth.
- Maps already computed must be computed again.

## [0.40.0] - 2027-01-01

- The answer for a land, and its PDF report, say how much rain soaks down to the water under it: the
  cubic metres of a mean year and of a dry one (one year in five is as dry or drier), and how many
  years in ten are good, those that reach the mean. Where they are few, a handful of wet years bring
  most of the water.
- It is the official model's figure for the area, from October 1994 to September 2024, with the range
  it can be trusted to: half to double, which held at 6 of 10 places between two versions of it.
- It says that it is a reference, not a permit nor a promise of what can be taken. It is not a map:
  it cannot tell one spot of the land from another.
- Where the model counts no aquifer it says "unknown", never zero.
- Maps already computed must be computed again.

## [0.39.0] - 2027-01-01

- In the 3D block you choose what to see: everything, the water or one of its materials. What you
  choose stays in sight and the rest of the ground turns almost transparent.
- "Water" marks the ground that gives it (gravel, sand, cracked rock) below the water's level, now,
  in a drought or if the trend goes on; paler where such ground gives it only sometimes. Clay is wet
  there too but hardly gives any, so it is not marked.
- Wells, boreholes and constructions are always whole, seen through the ground. The block now has
  your own wells, control wells, wells with a water right and old ones, not only public boreholes;
  and the buildings, tanks and ponds of the IGN's map.
- The block no longer shows how often the estimate is right: the section still does. It keeps saying
  that it is an estimate.
- Maps already computed must be computed again.

## [0.38.0] - 2026-12-25

- In the Guadiana and Duero basins, the detailed map and the PDF report say how many wells with a
  water right lie within 3 km of the land, how deep they go and what the nearest ones may take a
  year. Elsewhere they say that no public register can be read.
- The depth comes with how often it was right: in a test on some 2,750 wells left out, 8 of 10 fell
  within the range shown.
- The map marks up to 200 of them with a white dot with a pink edge, apart from the pink dots where
  water was measured: a right says that taking water was allowed, not that there is any left.
- A program that looks for wells on the aerial photo was built and tested. It was right 43 % of the
  time, so the app does not show what it finds.
- Maps already computed must be computed again to get the new parts.

## [0.37.0] - 2026-12-25

- The answer for a land, and for any spot tapped in it, says whether its water lasts through a
  drought: how deep a well must go to stay in the water, and how far the level falls. On 1,919 real
  control wells kept apart, that depth was enough in 9 of every 10.
- It also says what the water is: a reserve of years, of the recent rains, or not following the
  rain. Right in 65 to 80 % of the control wells kept apart; where they do not agree, "not known".
- And whether the level has been falling for years, as a fact of the past.
- The section draws, dotted, how low the water would go in a drought, and says how water usually
  lies in the material found there; the 3D block can show it too. The PDF report says the same.
- "If the trend continues" was tested on the past: it was wrong by more than assuming that nothing
  changes. The app now says so beside it.
- `subphora piezometry check-drought` repeats the test; `piezometry rain-memory` measures again
  which rain each control well follows.
- The levels must be imported again (`subphora piezometry import`) and the maps computed again.

## [0.36.0] - 2026-12-25

- A switch on the map of a farm chooses what its colours show: how deep the water is, whether there
  will be any, or the spots of this farm compared with each other.
- The first two use the same scale on every farm, with this farm's part marked on it: a farm with
  water at 200 m no longer looks as blue as one with water at 10 m.
- "¿Habrá agua?" says how many of every 100 old State boreholes on ground like this found water,
  with its margin. It is similar almost everywhere, and the app says so.
- The colours of this farm alone stay as the third view, labelled as not comparable with others.
- Pink dots mark places nearby where water was measured or pumped, and white ones with a dark edge
  where a borehole failed. A tap tells what was seen there.
- The list of old boreholes says which found water and which did not.
- The order of the types of ground is now backed for finding water (right in 80 of 100 pairs), but
  still not for how much it gives.
- Maps already computed must be computed again to get the new views.

## [0.35.0] - 2026-12-25

- The "Debajo" tab also counts some 2,100 old State boreholes that the app did not read before.
  Tested on 122 of them spread over Spain, it was right 61 % of the time instead of 51 %; around
  the boreholes it already used, nothing changes. Those whose position the archive lost (292) are
  left out.
- The accuracy the app shows for that tab goes from 70 to 64 %: it is not worse, it is now measured
  on 2,735 boreholes instead of 612, many in places where little was known.
- The detailed map and the PDF report list the old boreholes nearest to the land: how deep they
  are, how far from the land's edge, what they gave when pumped and what the drillers wrote down.
- They are facts of those places. The app does not turn them into an expected flow for the land:
  tested, that figure could be wrong several times over.
- The order of the types of ground was tested on 909 of those boreholes and is not proven: the
  ground the app puts first gave more water in 63 of 100 pairs, where a coin gives 50 and the
  margin goes from 31 to 69. The order stays, and the app now says so.
- `subphora comparison check` repeats that test.
- Maps already computed must be computed again to get the new parts.

## [0.34.1] - 2026-12-25

- The suggested spots no longer jump to worse ground because a minor figure is missing. In a
  flat valley, where the dip of the layers is seldom measured, the whole valley floor could
  be left out as soon as half of the land had that figure.
- A missing figure now counts against a spot by its weight, as if it were the worst it could
  be: it never moves a spot up, and a minor one hardly moves it down.
- The index, the zones and their colours are the same. Maps already computed must be computed
  again to get the new spots.

## [0.34.0] - 2026-12-25

- The zones of a farm are shaded: inside each type of ground the colour follows the height with
  no jump, darker where it is lower and the water is usually shallower.
- Another type of ground is another colour, and a thin white line parts each zone from the next.
- The key under the answer, among the data and in the PDF report has a bar per ground with how
  many metres it rises, and says that darker does not mean more water.
- A tapped spot shows its own colour of the map. The order of the zones does not change.

## [0.33.0] - 2026-12-25

- The depth to water comes nearer to the real one: between piezometers it now follows the land
  as the levels around do. On 3,001 piezometers left out, the usual miss goes from 5.0 to 4.4 m.
- Its range fits the depth: narrower where the water is shallow (about 6 m each way instead of
  11), wider where it is deep, and it still holds the real level 8 times in 10.
- Where there is no piezometer within 5 km, the depth comes from old wells of the IGME's
  inventory instead of being unknown. The app says how many, how near and how old they are.
- The "Debajo" tab also counts what the boreholes of the region crossed: where none is near, it
  is right 54 % of the time instead of 49 %.
- `subphora piezometry check-old-wells` measures how near old wells come to real levels.
- Maps already computed must be computed again to get the new figures.

## [0.32.0] - 2026-12-25

- A new screen: the map fills it, with one search box above and one sheet below that always
  says what to do next. The long panel of sections is gone.
- Tap your land and the whole parcel is chosen, with its outline, polygon and size. No
  cadastral reference to look up; where there is no parcel, the point itself can be studied.
- The answer comes first and in plain words: where to start, how deep the water may lie with
  a drawing of the well, what it may cost, whether a permit is likely, and how sure it is.
- The rest of a land is in four tabs: where, below, permits and data.
- One menu holds field mode, drawing, your lands, farms, wells, offline packs and map layers.
- "Go to where I am" brings the map to your position in one tap.
- Numbered spots no longer cover each other: zoom in and the hidden ones appear.
- New colours, larger buttons and texts, and a desktop layout with the sheet at the side.

## [0.31.0] - 2026-12-24

- "Qué hay debajo", in the bar under the map: tap your land and see the most probable
  material every 10 metres down to 300, with whether it usually gives water. No line to draw
  and no detailed map to wait for; the section can be turned and lengthened.
- Every stretch says how often such an estimate is right, measured on 612 real boreholes left
  out of it (69 % overall, 49 % where only the geological map speaks). Where it is right less
  than half the time it says "No está claro".
- It rests on what near public boreholes crossed (IGME's logs), which are drawn in colour with
  their own words a tap away.
- The 3D block opens on the same estimate, and has its button under the map: "Debajo en 3D".
- "Solo lo conocido" keeps the earlier view: only what the map and the measured dips tell.

## [0.30.0] - 2026-12-24

- Inside a farm the map now says where to look first. It compares the farm's spots with each
  other and draws up to five zones, instead of one blue over everything.
- The order rests on the ground of the 1:50,000 geological map and on height: in one
  groundwater body the water lies deeper under higher ground. Each says how far it was tested.
- Where public data cannot tell the spots apart, the app says so plainly, and which ground
  measurement would.
- A tap answers with its zone, how much higher it is and how much deeper the water; the
  candidates start in zone 1. The PDF report, the export pack and the offline pack carry it.
- On a phone the farm fills the map and no notice covers it.
- `subphora piezometry relief` shows the evidence from the imported piezometers.
- Farms already computed must be computed again to get their zones.

## [0.29.0] - 2026-12-24

- A bar under the map always says what to do next. Tap the land, press "Estudiar el agua
  aquí", wait, and the water map appears with its index, its confidence and what the colours
  mean, without scrolling the panel.
- Tapping the coloured map answers in the same bar: the index there and the depth to water.
  "Ver detalles" opens the full explanation.
- What a search finds comes into view by itself on a phone.
- The good ideas of the outside review are kept for later in `docs/IDEAS.md`.

## [0.28.1] - 2026-12-24

- Security: cross-spawn, a tool used only to develop the web app, moves to 7.1.2, which
  closes a critical flaw on Windows. The app itself never contained it.
- Python and web libraries at their newest releases that are at least a week old; the map
  library among them. The server image builds with uv 0.14.
- The web app's code is checked with TypeScript 7.1 throughout.
- A test that could fail by chance, because of a warning inside a library, no longer does.

## [0.28.0] - 2026-12-24

- The depth to water now has an honest range. Tested on 3,180 real piezometers, the old one
  held the true level 46 % of the time; the new one, 80 %. Ranges and drilling costs are
  wider for it. `subphora piezometry check` repeats the test.
- Candidate spots with practically the same index say they tie, over how many hectares.
- The cross-section and the 3D block no longer treat a borehole without its rock log as
  proof of what lies below, and say "unknown" where the map cannot tell which layer it is.
- The report and the pack leave out notes and wells on land between or beside your parcels,
  and say so; the GIS layer gives each parcel its own area.
- Legal guidance: if the official river-zone layer cannot be read, the terrain alone no
  longer says "clear". Field mode warns when the spot you walk to is blocked or is another
  area's.
- Fixed: 10 and 20-year scenarios where the water is at the surface; a renamed farm keeping
  its old name; a map tile and a tap disagreeing where two regions overlap.
- The AEMET rainfall download waits and asks again after a server error instead of stopping.

## [0.27.0] - 2026-12-09

- A finished detailed map has "Ver el subsuelo en 3D": a block of the ground under the
  area, to turn, zoom and cut from the north, the east and by depth, on a computer or a
  phone.
- Each cell shows the geological unit we interpret there and how sure we are (colour by
  unit or by confidence); below what the data reach it is grey and says "unknown".
- The water table is drawn under each column, now or in 10 and 20 years if its trend
  continues (labelled a scenario); public boreholes show how deep they went.
- A tap on a cell gives its unit, depth, confidence, nearest evidence and the water
  there; the soil profile at the centre comes with it. It always says it is an
  interpretation, not a measured model.

## [0.26.0] - 2026-12-09

- New *Tus fincas* section: give a name to the cadastral parcels that make up a farm and
  open it on the map as one area; the detailed map, legal status and report then cover all
  its parcels at once. The parcel selected on the map can be added to a farm in one tap.
- Paste all your cadastral references and Subphora proposes your farms, joining parcels
  that touch or lie within 12 m of each other (a track or a stream between them).
- Proposals are by location only: Catastro does not give a parcel's owner in its public
  services, so Subphora never says two parcels share one. Farms are private to your server.

## [0.25.3] - 2026-12-09

- The map's data sources no longer pile up over the map: they sit folded behind an "i"
  button in the corner, and when opened the list takes at most a third of the screen.

## [0.25.2] - 2026-12-09

- The Junta de Andalucía's preventive-control map answers again: Andalusian legal checks
  read it instead of saying it could not be read. Nothing changed in Subphora; their
  server had a temporary outage.

## [0.25.1] - 2026-12-08

- In the 3D view the note about the relief stays on the map instead of covering the side
  panel (desktop) or running off the screen (phone), and the 3D button is readable over
  the imagery.

## [0.25.0] - 2026-12-08

- Each candidate spot now shows, beside its depth to water, what that depth would be in
  10 and 20 years if the water table kept the trend of the last 15 years, with its range.
  It is labelled a scenario, not a forecast, and never reaches past 20 years.
- Where the nearby piezometers have too few years of readings, the spot says so instead.
- `subphora piezometry trend <code>` prints a piezometer's trend in metres a year, its
  seasonal swing and the month the water is highest, each with its 95 % interval.
- Readings the basin authorities mark as taken while a well pumps (or doubtful, or wrong)
  no longer count, in the depth or the trend, nor does the national copy of the same
  reading. Run `subphora piezometry import` again after updating.

## [0.24.0] - 2026-12-08

- The detailed map can show the places whose names speak of water (fuente, pozo, noria,
  charca, laguna, aljibe, manantial, nacimiento) from IGN's Nomenclátor; a tap on one gives
  its name, kind, where the name comes from and its date.
- Towns, roads and municipalities named after a spring are left out, and so are words
  inside other words ("Pozoblanco").
- A new layer group, "Huellas de agua pasada": the first edition of the 1:50,000 map
  (1875-1968), the cartographic drafts (1870-1950) and the American flight of 1956-57, to
  compare with today's orthophoto. A tap gives the sheet and its year, or the flight.
- The distance to those places is tried against known wells in each aquifer area, like
  the summer vegetation: it counts only where it measurably improves the results, and
  nowhere by default.

## [0.23.0] - 2026-12-08

- A tap on the detailed map now shows the soil to 2 m ("Perfil del suelo"): clay, sand,
  silt, organic carbon, density and stones at six depths, each with its range, from
  SoilGrids' own 250 m cells.
- It also gives the water the soil can hold for plants, per layer and in total in mm, with
  a range, and the geological unit under the soil as the cross-section draws it.
- New detailed-map layers: "Agua útil del suelo (0-2 m)" and "Agua superficial (JRC)",
  where water was ever seen. Both are context: the potential index does not change.
- "Ver en 3D" tilts the detailed map over the terrain with its layers draped, and stands
  the soil profile as a column at the tapped point. Without WebGL2 the map stays in 2D.
- The report and the professional pack include the soil profile and the soil-water map.
- The first detailed map of a new place takes about two minutes longer while the soil is
  read; later ones reuse it.

## [0.22.2] - 2026-12-08

- The candidate spots of a detailed map no longer line up on the edge of the area: among
  equally good cells, the one in the middle of the good zone comes first.
- A cell where an input is missing (permeability, say) can no longer become a candidate by
  scoring higher for what is not known there.
- "Solo hay dato en el 100 %" no longer appears: a share just short of all reads 99 %.

## [0.22.1] - 2026-12-08

- A detailed map whose groundwater body has no national map yet now says so in Spanish,
  instead of an English message with a server command; the area outside every groundwater
  body is named in Spanish too.
- On a phone, when a search reads several ways, the readings to choose from scroll into
  view instead of staying hidden under the fold of the panel.
- Two tests that had started failing as the calendar moved on (a fixed date in the rainfall
  cache test, a day of the month in the report test) no longer depend on today's date.

## [0.22.0] - 2026-11-28

- The map has a new "Lluvia reciente (AEMET)" layer: each AEMET weather station as a point,
  coloured by how much it rained from October to September against what is normal there.
- A tap on a station gives the year's rain, the station's normal and the percentage, and
  the rain month by month; a station with months missing or no normal of its own says so
  instead of guessing.
- On the server, `subphora national rainfall` downloads the layer with your AEMET key (all
  of Spain takes a few hours the first time).
- Where the national map found that late-summer vegetation helps, a detailed map now reads
  it at 10 m around the area and lists it among its inputs; elsewhere it says it was not
  admitted there.

## [0.21.1] - 2026-11-28

- How long the pump must be stopped before one of your readings counts (120 minutes) is now
  a setting you can change in `config/owner.yaml`.
- Time alone is never shown as a settled level: each of your wells in the depth says it is
  "at rest only by time, not checked stable", and you can choose to leave such readings out.
- A reading with the pump stopped but no time stated no longer counts; the phone form says so.
- The tooling (uv) and the server image move to the newest uv.

## [0.21.0] - 2026-11-27

- A water level can be typed at the well with no coverage: it is saved on the phone first
  and reaches your well registry by itself once there is coverage again, never twice.
- A reading says what it is measured from (the ground, or the top of the casing and its
  height), who measured it (you, the driller or a contractor) and whether the pump was
  stopped or running, and for how long.
- With no coverage, "Tus pozos" lists your wells as the phone last read them, and shows
  the readings still waiting to be sent; the field export includes them.
- A tap on a detailed map now gives the depth to water there twice: from the public
  piezometers, and with your wells' readings taken at rest; readings taken while pumping,
  or right after, never count, and the tap says how many were left out and why.
- The spreadsheet import reads the same columns (reference, height, who, pump, minutes).

## [0.20.0] - 2026-11-27

- A comparison of field instruments with today's prices: water-level meters, home-built
  resistivity meters (OhmPi), passive seismic, VLF, hired surveys, precise GPS and level
  loggers, and what each can find in limestone, in sedimentary basins and in hard rock.
- The decision: no instrument is bought or built for now; a survey is hired when a spot
  needs one, with the prices to expect.
- The next session is written: water levels typed at the well with no coverage.

## [0.19.0] - 2026-11-27

- A new map layer, "Vegetación verde a final de verano": where the land stays greener
  than the dry land around it in late summer (Sentinel-2, five summers), a sign of shallow
  water; irrigated land (SIGPAC) is masked out, never guessed.
- The vegetation counts in the index only in the areas where checking against known wells
  shows it makes the map better; elsewhere it stays out, and a tap says why.
- Each area's validation now says whether the vegetation was tried there, and with what
  result (the score with and without it).
- New context layers in a "Lluvia y recarga" group: mean annual rainfall and aquifer recharge
  (MITECO, 1940-2006, 1 km).
- Ground motion (EGMS, mm per year) appears as a layer once you copy its downloaded files
  into `data/egms`; it never enters the index.

## [0.18.0] - 2026-11-27

- Your wells: a "Tus pozos" panel to log each well where you tapped the map, with its
  depth, flow, drilling date and outcome (productive, dry or not known yet), and its water
  levels over time; correct or delete any of them.
- Existing records come in from a CSV file (a Spanish Excel export works as it is), from the
  panel or with `subphora wells import`; importing the same file again changes nothing.
- The detailed map gains a layer "Índice actualizado con tus pozos": a productive well
  raises the map around it, a dry one lowers it, and nothing changes beyond 600 m. The
  original index stays as it was, so the two can be compared; a tap shows both values and
  the wells that made the difference.
- "¿Acierta el mapa con tus pozos?" grades the map against your productive and dry wells,
  separately from the public IGME wells (it needs many wells to say anything).
- Your wells are private: kept only on your server and in its nightly backup, never in the
  logs or the PDF, and in an export pack only if you tick the box.

## [0.17.0] - 2026-11-27

- Version 1 on the phone: `deploy/` runs Subphora on a home computer with Docker Compose,
  with HTTPS from Caddy (certificates obtained and renewed by themselves), on x86-64 and
  ARM64; `deploy/GUIA.md` walks the owner through it step by step, in Spanish.
- Login: a sign-in page with a name and password per family member (`subphora users add`);
  every part of the app and the API now needs it. Five wrong passwords lock that name for
  15 minutes; a session lasts 90 days.
- With no coverage the app still opens on what the phone holds; if the session ends while
  away, field records wait on the phone and are sent after signing in again.
- Nightly backups of the private data to a folder the owner chooses (an external disk),
  each read back in full before older ones are deleted; `subphora backup restore` brings
  one back and keeps what it replaces.
- The app installs on Android and iPhone home screens, with its own icon.

## [0.16.0] - 2026-11-26

- Report: once an area's detailed map is done, "Descargar el informe (PDF)" gives a report a
  hydrogeologist or the basin authority can read: maps, every candidate with its index and
  confidence, explanation, depth, drilling cost and legal status, the model's measured
  skill, field notes, every source with its date and licence, the limitations and the
  legal disclaimer.
- Professional pack: "Descargar el paquete (ZIP)" adds the layers for a GIS (a GeoPackage
  with the area, candidates and field records, and COG rasters of the index, confidence
  and depth to water) and CSV tables; field photos and voice memos only when ticked.
- Anything missing (no depth without imported levels, no field records) is said, with why.

## [0.15.0] - 2026-11-26

- Offline packs: before going to a site, download a pack of the selected area and the map
  works there with no coverage: PNOA orthophoto around it (zooms 10 to 18), the potential
  index and its confidence, the detailed map's images, the parcel's outline and candidates.
- Before downloading, the panel lists what the pack holds and what it leaves out with the
  reason (the Catastro map never: its terms forbid it), and its estimated size; packs above
  250 MB, or larger than the space left on the device, are refused.
- A download shows its progress, can be paused, and resumes where it stopped after a lost
  signal or a closed page, without downloading anything twice.
- The app now opens and reloads with no coverage at all (a service worker keeps it), so
  field mode and a pack's area keep working on site.
- The packs on the device are listed with their size and date, to open again or delete.

## [0.14.0] - 2026-11-26

- Field mode: a "Modo campo" button turns the panel into large, high-contrast controls with
  your live position, its accuracy circle and heading on the map.
- Pick a candidate spot of the detailed map and the panel shows the distance and direction
  to it; it says "at the spot" only within 10 m and with an accuracy of ±10 m or better.
- Notes, photos, voice memos and the walked track are saved on the device first, with or
  without coverage, and only then confirmed.
- They sync to the server when there is a connection, in batches that can be retried or cut
  by a reload without duplicating or losing anything; the panel counts what is unsent.
- Everything unsent can be exported to a file; `subphora field summary` counts what arrived.

## [0.13.0] - 2026-11-26

- The legal filter now knows the basin plans of 17 of Spain's 25 river-basin districts
  (Miño-Sil, both Cantábricos, Duero, Tajo, Guadiana, Guadalquivir, the three Andalusian
  ones, Segura, Júcar, Ebro, Catalonia, Balearics, Ceuta and Melilla) and part of four
  Canary island plans, all read at their official sources on 2026-11-26.
- Every region's water law has been read: the Canary Water Law adds an island council's
  authorisation; the others add nothing to drilling a well, and the filter says so.
- New conditions shown with their article: distances that grow with the volume (Tajo) or
  the pump's flow (Balearics, Miño-Sil), bodies closed to new concessions (Guadiana, Ebro,
  Segura), authorisations in listed bodies (Catalonia, Tajo) and the Júcar's for any well.
- Every status now lists the regional mining authority's approval of the drilling project.
- Where a plan could not be read (Galicia-Costa, Fuerteventura, La Palma, La Gomera) the
  status still says "rules not loaded", and why.

## [0.12.0] - 2026-11-26

- A legal panel opens first for every selected area: the water authority, the groundwater
  body with its quantitative status and any at-risk declaration, every rule that applies
  with its official source, article and dates, and a verdict with the disclaimer.
- Every candidate spot now carries its own legal verdict ("probably not allowed",
  "conditions apply", "no blocking rule found" or "rules not loaded"), with the distance to
  the nearest inventoried water point and channel checked against each rule's limit.
- Spots inside a zone that forbids the well (an exclusion circle, a Guadiana closed
  perimeter, a Duero "zona no autorizada") are marked on the list and struck on the map.
- Loaded: the national Water Law and its Regulation, the Andalusian Water Law, the
  Guadalquivir and Andalusian Mediterranean plans, and the closed zones of the Guadiana and
  Duero; every other district and region says its rules are not loaded, and why.

## [0.11.0] - 2026-11-26

- "Dibujar un corte": tap the start and end of a line on the map and a geological
  cross-section of the ground under it opens below the map, always labelled
  "interpretation", with its vertical exaggeration and a legend.
- The section shows the ground profile (5 m terrain), the MAGNA 1:50,000 units the line
  crosses with their contacts carried down along the nearest measured dip, the faults, the
  public boreholes nearby with their depth, and the water table where it can be estimated.
- Every cell has a confidence that falls with depth and with distance to a measured dip or
  a borehole; below what the evidence reaches it is drawn hatched as "unknown".
- Tapping any part of the section explains it: the unit and why, the contact and its dip,
  the fault, the borehole or the water table and where each comes from.

## [0.10.0] - 2026-11-26

- `subphora piezometry import` also reads the Júcar and Guadiana basin authorities' level
  spreadsheets when they are in `data/piezometry/basins/`, bringing the levels in those
  basins up to 2026 and adding 140 piezometers only the Júcar file holds.
- Each depth on a candidate spot lists the sources of the levels it used, with their dates.

## [0.9.0] - 2026-11-26

- The model is checked against public wells: every national build measures, per
  groundwater body, how well the index separates productive wells from random places (AUC
  with its interval), and says "validated", "no better than chance" or "not enough wells".
- That measured skill now counts in the confidence, and a new layer maps it.
- The index stays an index: no public record of dry wells exists yet, so it is not turned
  into a probability anywhere, and the app says why.
- `subphora piezometry import` reads the national piezometry database downloaded by hand
  (needs mdbtools).
- Each candidate spot shows the estimated depth to water with its range, from the
  piezometers of its own groundwater body, or "unknown" and why; karst rock is flagged.
- Each candidate with a depth shows a drilling cost range in euros, with the sources and
  date of the prices (overridable in `config/owner.yaml`).
- The detailed map's summary lists the validation of each groundwater body it touches.

## [0.8.0] - 2026-11-25

- A detailed map of any selected area: "Calcular el mapa detallado" computes the potential
  index at 5 m over the parcel, enclosure, drawn polygon or a 250 m disc around a point,
  shows the job while it runs, and keeps the result for the next time.
- The detailed map adds the faults and the dip of the layers mapped on MAGNA 1:50,000, and
  reads slope, drainage and wetness from the 5 m terrain model; it says which inputs are
  missing there and what the area's mean index and confidence rest on.
- Its index, confidence, slope, drainage and wetness layers are drawn over the area, with
  their legends; a tap inside the area explains that cell.
- Ranked candidate spots: the best cells with at least medium confidence, kept apart,
  numbered on the map, each with its explanation, "legal status: not evaluated" and the
  "guidance, not legal advice" note.
- Two or more analysed areas are compared side by side: size, mean index and confidence,
  and their best candidates.

## [0.7.0] - 2026-11-25

- A national map of groundwater potential: when the app opens, every province built is
  coloured by a relative potential index (0 to 1), labelled an index and never a
  probability, with a confidence layer beside it.
- `subphora national build --region ES-Z` (a province), `--region ES-AR` (every province of
  a region), a box in degrees, or `--all`, downloads the nationwide public inputs politely
  and computes the 100 m grids; the Canaries have their own grid.
- The index weighs permeability and lithology (IGME), slope, wetness and drainage (IGN
  terrain), topsoil clay (SoilGrids), the groundwater body's status (MITECO) and nearby
  water points (IGME); criteria without nationwide data yet are listed as missing.
- A tap on the map explains the index there: each input's value, suitability, weight,
  contribution, source and date, the inputs missing, and what the confidence depends on.
- Slope, distance to the drainage network and the topographic wetness index are map layers
  too, each with its legend.

## [0.6.0] - 2026-11-25

- One search box for every way to name a place: a cadastral or SIGPAC reference (parcel or
  enclosure), an address, a town or municipality, or coordinates in decimal degrees,
  degrees-minutes-seconds or UTM, with a decimal point or comma.
- When a text reads several ways (UTM without its zone, six bare numbers, a name shared by
  many places) the app asks which one was meant, and offers only readings that fall on
  land in Spain.
- A point or a polygon drawn on the map becomes the selected area; while drawing, a click
  on the map adds to the drawing instead of asking the layers.
- Every found or drawn place becomes the same "area of interest": its outline or point,
  province, area, centre in the local CRS, and the official source and date that named it,
  which the map's attribution also credits.
- Coordinates outside Spain, at sea, or in the wrong UTM zone or band are refused with a
  plain message; Ceuta and Melilla, which SIGPAC does not cover, say so on the card.
- The areas selected in a browser tab are listed to switch between them; they stay in that
  tab only, never on the server.

## [0.5.0] - 2026-11-24

- Five more regional layers on the map, each inside its official boundary: Catalonia's
  1:25,000 soil map, the 1:25,000 geological maps of Navarra and of the Valencian
  Community, the Guadiana basin's perimeters where no new groundwater abstraction is
  allowed, and the Duero basin's zoning of where groundwater may be abstracted.
- A tap on them names the source, its scale and its date; where they map nothing, the
  national layer answers and says so.
- Every regional service the survey had left open now has a verdict; the ones that wait on
  a fact only a publisher or a browser can give say which, in
  `docs/knowledge/regional-layers.md`.
- The permeability and lithostratigraphic maps now show their edition (2009).
- A tap no longer lists the same unit twice where two of its polygons meet.

## [0.4.0] - 2026-11-24

- Regional detail on the map: inside Navarra its 1:25,000 soil map, inside Catalonia the
  ICGC's 1:25,000 hydrogeological units, and in the three Andalusian intra-community basins
  the groundwater bodies the Junta keeps under preventive control, each drawn over the
  national layer and only inside its official boundary.
- A tap asks the regional service first and the national one when the regional has
  nothing, fails or is too slow, and says which answered, with its scale and its date.
- Every layer in the panel names its national source and any regional ones, each with its
  scale and edition, or says when the publisher states neither.
- Every autonomous community, Ceuta, Melilla and every basin authority surveyed under the
  same rule; the verdicts per theme are in `docs/knowledge/regional-layers.md`.

## [0.3.2] - 2026-11-24

- Planned: the map will use each region's own, more detailed official services where they
  qualify, with the national services as the baseline everywhere and the fallback when a
  regional one has nothing or fails. Every region is surveyed first, under the same rule.

## [0.3.1] - 2026-11-24

- The map is the same everywhere in Spain: every layer now covers the whole country. The two
  Andalusia-only layers are gone; the national groundwater bodies and SoilGrids already
  covered Andalusia too.
- New layer: GEODE, IGME's continuous geological map, which also covers the parts of the
  Canaries where MAGNA has no geology.
- The legal filter is now planned for every river basin and every regional water law, not
  two basins first.

## [0.3.0] - 2026-11-24

- A layer panel beside the map: groundwater bodies, their status and those declared at
  risk, public water domain, rivers, springs, piezometers and IGME water points; MAGNA
  geology, faults and the dip of the rock layers, the 1:200,000 lithostratigraphic,
  permeability and hydrogeological maps; SoilGrids clay and the Andalusian soil map.
- Each layer switches on and off, has its own opacity, its legend (or a note where the
  service has none), its source, and says from which zoom it is drawn.
- The base map switches between the PNOA orthophoto, the IGN map and the IGN map in grey.
- Tapping the map lists what the switched-on layers hold at that point (a groundwater
  body's status, a well's depth, a rock unit, a bed's dip), with source and date; only
  the fields each layer's list allows are ever shown.
- Layers whose services a browser cannot use directly are fetched and cached by
  Subphora's server, politely.

## [0.2.1] - 2026-11-24

- Google Maps is out of the plan: the base maps are the PNOA orthophoto and the IGN maps,
  free and without any card or key. Subphora no longer lists Google among its services.
- TypeScript 7.1 will replace the TypeScript 6 parser of the code checks as soon as it is
  released.

## [0.2.0] - 2026-11-24

- `make dev` starts Subphora in the browser: type a cadastral reference and the parcel
  appears outlined on the PNOA orthophoto, with Catastro's parcel map on top when zoomed in.
- The parcel card shows the municipality, province, cadastral area and the reference point
  in the parcel's own UTM zone (or REGCAN95 in the Canaries), with its source and date.
- References are checked before anything is asked of Catastro, including the two control
  letters of a 20-character reference; Navarra and the Basque Country get a clear "not
  supported yet".
- Every failure has its own message in Spanish: malformed, not found, territory not
  supported, Catastro slow or failing, server unreachable.
- Catastro's answers are kept for a week in `data/cache/`, so a parcel opens again at once.
- `make check` and CI now also check the front end, including browser tests.

## [0.1.2] - 2026-11-24

- Every water authority in Spain is now surveyed: the river-basin confederations and the
  regional water agencies, with what each publishes and where its well-level data can be had.
- `subphora sources check` now also checks the Guadiana, Duero, Ebro and Júcar basins, the
  Basque and Catalan services, the Balearic groundwater census and Navarra's detailed soil
  map.
- The checks call services the way the app's server will, and test browser access apart:
  one basin's firewall turns away any browser request.

## [0.1.1] - 2026-11-24

- Subphora is now planned as a product for all of Spain, ready for more countries later:
  places are identified by standard country, region and province codes.
- `subphora sources list` shows which part of Spain each service covers; the national
  cadastre is marked as not covering Navarra and the Basque Country.
- The live checks and test data now use public places all over Spain instead of one area.

## [0.1.0] - 2026-11-24

- `uv run subphora sources check` checks every public data service live (Catastro, SIGPAC,
  IGN, IGME, MITECO, the Junta de Andalucía, SoilGrids, Copernicus) and prints one row per
  check: ok, failed with its reason, or not checked when a key is needed.
- `uv run subphora sources list` prints the catalogue: what each service offers, its
  licence and attribution, and the limits Subphora keeps towards it.
- The app can only call the services in that catalogue, with a generic User-Agent and
  polite limits per host; any other address is refused.
- What each service really does, its terms and its quirks are written down in
  `docs/knowledge/`, one file per service, every finding dated.
- The groundwater rules that apply to a new well (the 7,000 m³/year regime, distances,
  bodies at risk) are collected with their official sources for the Guadalquivir and the
  Andalusian Mediterranean basins.
- Google base maps will come through Google's Map Tiles API inside the app's own map, never
  cached; the soil source is SoilGrids.
