# Decisions

One file per decision: `NNNN-short-slug.md`, at most 12 lines (an owner ruling that
redirects the plan may run longer). A decision is never edited to say something else: a
later one supersedes it and both say so. This index lists every decision, newest first.

| # | Decision | Status |
|---|---|---|
| [0079](0079-smaller-columns-cut-along-the-outline.md) | The 3D block has smaller columns, cut along the outline | accepted |
| [0078](0078-the-lines-are-sheets-in-the-ground.md) | The lines of the 3D block are sheets that cross the ground | accepted |
| [0077](0077-doubtful-ground-is-hatched.md) | In the 3D block, lines say how well the estimate holds | accepted; amended by 0078 |
| [0076](0076-how-much-rain-refills-the-aquifer.md) | How much rain refills the aquifer under a land | accepted |
| [0075](0075-the-block-shows-one-thing-at-a-time.md) | The 3D block shows one thing at a time, without how sure it is | accepted; amended by 0077 |
| [0074](0074-wells-on-the-photo-are-looked-for-by-farm.md) | Wells on the aerial photo are looked for farm by farm, not marked by the app | accepted |
| [0073](0073-wells-with-a-right-around.md) | The wells with a water right around the land, from the public registers | accepted |
| [0072](0072-which-rain-the-water-remembers.md) | Which rain the water remembers | accepted |
| [0071](0071-whether-the-water-lasts-through-a-drought.md) | Whether the water lasts through a drought | accepted |
| [0070](0070-one-scale-for-every-farm.md) | Views on one scale for every farm, and a farm's own scale apart | accepted |
| [0069](0069-the-order-of-the-grounds-is-not-proven.md) | The order of the grounds stays, and says that it is not proven | accepted |
| [0068](0068-the-land-reform-institute-s-boreholes.md) | The land-reform institute's boreholes: logs in the composition, tests as facts | accepted |
| [0067](0067-a-shade-inside-each-ground.md) | Zones are shaded by height inside each ground, and change colour between grounds | accepted |
| [0066](0066-a-missing-input-costs-its-weight.md) | A missing input costs a candidate spot its weight, not its place | accepted |
| [0065](0065-the-region-s-logs-in-the-composition.md) | The composition also rests on what the region's logs crossed | accepted |
| [0064](0064-old-wells-where-no-piezometer-is-near.md) | Old wells give the depth where no piezometer is near | accepted |
| [0063](0063-the-water-follows-the-land-in-part.md) | Between piezometers the water follows the land in part, and its range fits its depth | accepted |
| [0062](0062-map-first-screen.md) | One map, one sheet that answers, and a tap that chooses the whole parcel | accepted |
| [0061](0061-most-probable-composition.md) | The most probable composition: near borehole logs and the map, checked on boreholes held out | accepted; amended by 0065 and 0075, more logs by 0068 |
| [0060](0060-compare-the-spots-of-an-area.md) | Inside a farm, compare its spots with each other and rank zones, or say nothing differs | accepted; drawn as 0067 says, tested by 0069 |
| [0059](0059-materials-from-one-table.md) | The materials a geological text names come from one table | accepted |
| [0058](0058-good-ideas-wait.md) | A good idea without a test waits in `docs/IDEAS.md`; it is not discarded | accepted |
| [0057](0057-next-step-under-the-map.md) | One bar under the map always says the next step | superseded by 0062 |
| [0056](0056-eslint-reads-typescript-7-1.md) | ESLint reads its types from TypeScript 7.1; the 6.0 package stays as its dependency | accepted |
| [0055](0055-records-belong-by-outline.md) | A field record belongs to an area by its outline, not its box | accepted |
| [0054](0054-only-usable-dips-are-evidence.md) | In the section, only a usable dip is evidence of what lies below | accepted; amended by 0061 |
| [0053](0053-depth-range-from-held-out-piezometers.md) | The depth's range is set by piezometers held out, not by judgement | accepted; amended by 0063 |
| [0052](0052-outside-review-verdict.md) | An outside review (PR 51): fix the faults it proved, not its 13-session plan | accepted; ideas kept by 0058 |
| [0051](0051-subsurface-block.md) | The block under an area: the cross-section repeated, never interpolated | accepted; evidence amended by 0054; amended by 0061, 0075 and 0079 |
| [0050](0050-farms-from-adjacent-parcels.md) | Farms: named groups of parcels, proposed by adjacency, never by owner | accepted |
| [0049](0049-trends-not-forecasts.md) | Water-table trends as scenarios, never forecasts | accepted |
| [0048](0048-evidence-of-past-water.md) | Evidence of past water: names as a tried criterion, old maps to look at | accepted |
| [0047](0047-soil-profile-water-and-3d-view.md) | Soil profile, available water and the 3D view, as context | accepted |
| [0046](0046-candidates-complete-and-inside-their-zone.md) | A candidate holds the area's inputs and sits inside its zone | accepted; amended by 0066 |
| [0045](0045-recent-rainfall-and-detailed-vegetation.md) | Recent rainfall at AEMET's stations; the vegetation anomaly at 10 m where admitted | accepted |
| [0044](0044-rest-time-is-not-stability.md) | The rest time is a setting; time alone is labelled, never taken as stability | accepted |
| [0043](0043-owner-levels-offline-and-private.md) | The owner's water levels: typed offline, kept at rest, private beside the public | accepted; rest rule amended by 0044 |
| [0042](0042-field-instrument-path.md) | No field instrument: contracted surveys when a spot needs one | accepted |
| [0041](0041-vegetation-anomaly-and-context-layers.md) | The late-summer vegetation anomaly enters only where validation admits it | accepted |
| [0040](0040-well-registry-and-beta-update.md) | The owner's wells: a private registry and a Beta update shown as its own layer | accepted |
| [0039](0039-home-mini-pc-and-login.md) | A home mini PC behind Caddy; sessions in SQLite; backups read back every night | accepted |
| [0038](0038-report-and-export-pack.md) | The report: one shared catalogue, WeasyPrint with no fetching, GDAL for the pack | accepted; records amended by 0055 |
| [0037](0037-offline-packs-and-service-worker.md) | Offline packs: planned in the browser, stored in Cache Storage, served by a service worker | accepted |
| [0036](0036-field-records-and-outbox.md) | Field records: append-only on the device, an idempotent outbox, SQLite on the server | accepted |
| [0035](0035-legal-rules-per-body-and-volume.md) | Rules narrowed to listed bodies and volume ranges; drilling needs the mining authority | accepted |
| [0034](0034-legal-rules-as-data.md) | Legal rules as data, evaluated from the official layers at each spot | accepted |
| [0033](0033-interpretive-cross-section.md) | The cross-section: a straight line, MAGNA units and dips, unknown below the evidence | accepted; evidence amended by 0054; amended by 0061 and 0075 |
| [0032](0032-basin-piezometry-sheets.md) | Basin piezometry spreadsheets join the national database by code | accepted |
| [0031](0031-depth-and-drilling-cost.md) | Depth to water from the national piezometry database; cost as a Decimal range | accepted; range amended by 0053 and 0063; amended by 0064 |
| [0030](0030-validation-against-wells.md) | Validation against public wells: presence-background AUC per body, no probability yet | accepted |
| [0029](0029-detailed-map-per-area.md) | The detailed map of an area: a cached job at 5 m, structure from MAGNA | accepted |
| [0028](0028-national-build-and-tiles.md) | The national build: per-province grids in a process pool, PMTiles served by the API | accepted |
| [0027](0027-national-model-v0.md) | The national model v0: nine criteria, seven with nationwide data, confidence that says so | accepted |
| [0026](0026-search-and-area-of-interest.md) | One area of interest from every search, checked on land by SIGPAC | accepted |
| [0025](0025-national-editions-per-part.md) | A national layer published in parts is compared by its parts over the area | accepted |
| [0024](0024-regional-layers-clipped-in-the-browser.md) | Regional layers: the rule as data, official boundaries on one grid, clipped in the browser | accepted; extended by 0025 |
| [0023](0023-regional-detail-national-baseline.md) | Regional detail first, the national service as baseline and fallback | accepted |
| [0022](0022-same-product-everywhere.md) | The same product everywhere: national layers, every basin's rules, no region in prompts | accepted; regional layers amended by 0023 |
| [0021](0021-layer-catalogue-proxy-and-taps.md) | Official layers: one catalogue, a tile proxy only where needed, taps through the API | accepted; REDIAM layers removed by 0022 |
| [0020](0020-no-google-maps.md) | No Google Maps: PNOA and the IGN maps are the base maps | accepted |
| [0019](0019-typescript-7-1-for-eslint.md) | TypeScript 7.1 for ESLint as soon as it is stable; no TypeScript 6 | accepted; carried out by 0056 |
| [0018](0018-parcel-lookup-route.md) | Parcel lookup: WFS in EPSG:4326, places from the non-protected data service | accepted |
| [0017](0017-web-checks-in-ci.md) | The front end's checks run in CI (~75 min a month) | accepted |
| [0016](0016-node-26-and-typescript-7.md) | Node 26 until Node 27 is stable; TypeScript 7 checks, 6 parses for ESLint | accepted; parser part superseded by 0056 |
| [0015](0015-finish-test-then-permissions.md) | Finish the project, test on the owner's land, then seek permissions | accepted |
| [0014](0014-spain-wide-country-modules.md) | A Spain-wide product built for more countries; no test area in the repository | accepted |
| [0013](0013-soilgrids-soil-source.md) | SoilGrids 2.0 as the soil source | accepted; REDIAM layer superseded by 0022 |
| [0012](0012-google-map-tiles-api.md) | Google base maps through the Map Tiles API in MapLibre | superseded by 0020 |
| [0011](0011-owner-ruling-follow-up.md) | Owner ruling after the plan: versions, spending, copyright, subsurface | accepted |
| [0010](0010-foral-cadastres-not-supported.md) | Foral cadastres: "not supported yet" | accepted |
| [0009](0009-proprietary-licence.md) | Proprietary licence | accepted |
| [0008](0008-hardware-deferred.md) | Hardware deferred to session 16 | superseded by 0042 |
| [0007](0007-host-agnostic-deployment.md) | Host-agnostic deployment, host chosen in session 13 | accepted |
| [0006](0006-transparent-two-scale-model.md) | A transparent water-potential model at two scales, without an LLM | accepted |
| [0005](0005-google-base-map.md) | Google base maps: optional, capped, never offline | superseded by 0020 |
| [0004](0004-pwa-maplibre-fastapi.md) | One PWA (React, MapLibre) and a FastAPI backend | accepted |
| [0003](0003-owner-ruling-on-the-brief.md) | Owner ruling on the session-00 proposals | accepted |
| [0002](0002-template-review.md) | Changes from the external review of the template | accepted |
| [0001](0001-repository-from-template.md) | Repository conventions from the template | accepted |

Copyright (c) 2026 Almoon-D. All rights reserved.
