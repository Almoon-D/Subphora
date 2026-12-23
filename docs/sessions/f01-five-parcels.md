# Session f01 — One holding, five traceable parcels

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Verify the existing five-reference journey and correct the proven gaps in footprint, context, analysis identity and parcel-specific reporting. Keep the existing farm, group suggestion and lookup flow.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require reviewed m01 and p01 results plus approval of the targeted changes to 0050 and the treatment of out-of-footprint context, including unknowns. Keep unsupported legal findings unresolved until the relevant decision in d01. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§3, 4.1–4.7. Decisions 0010, 0026, 0029, 0034, 0038, 0046, 0050, 0051. Probes 3 and 6.
- `config/defaults/farms.yaml`, `config/defaults/parcel.yaml`, `src/subphora/domain/farms.py`, `src/subphora/services/farms.py`, `src/subphora/geo/adjacency.py`, `src/subphora/services/parcel.py`, `src/subphora/services/parcel_compute.py`, `src/subphora/services/legal.py`, `src/subphora/services/export.py`.
- `web/src/farms/FarmsPanel.tsx`, `web/src/legal/LegalPanel.tsx`, `web/src/block/block.ts`, `tests/unit/test_farms.py`, `tests/unit/test_parcel_jobs.py`, `tests/unit/test_report.py`, `web/e2e/parcel.spec.ts`.

## Build

1. First extend coverage, using five stable synthetic references. Recheck suggestion at, below and above 12 m including transitive adjacency, an intervening track or stream, one detached member, holes, duplicates, partial overlap, fragments and one unresolved or unsupported lookup. Save the manual override, reload, edit 5→4→5 and rename. Test whole and individual analysis from Spanish desktop and mobile. Add a direct member action only if it removes a demonstrated obstacle.
2. Preserve parcel keys and boundaries. Use a union for eligible area, never a hull, box or filled road. Distinguish cadastral sum, measured union and centre-sampled grid area. Reconcile GeoPackage parts, PDF references, COG masks, candidate membership and explicit partial/refusal states. Retain the five original membership links through a rename and cache hit. Separate display metadata from evidence identity. Check unambiguous consent for all private export fields per p01.
3. Use world-anchored fixtures and m01 to compare the same interior and edge points alone, combined, split, dissolved, reordered and shifted across a CRS boundary. Freeze datum, dates, source resolution and affine transforms. Require exact categorical, support and missingness parity, declared floating tolerance before rounding, same absolute score and restrictions for identical evidence. Allow documented changes of rank, comparison means, separation and visibility. Diagnose context drift using the fixed valley, matched inputs and buffer expansion. Reuse fixed terrain context or flag sensitivity explicitly. Never disguise changes by rescaling colours.
4. Map rule coverage and candidate region by parcel, flag parcels with no candidates and distinguish a point assessment from whole-property clearance. Mark clipped 2D and 3D context, holes and sticks separately, including centre soil in a gap. Keep gaps out of totals, overlays and targets. Fail clearly on unsupported size, disconnected geometry or unresolved regions. Measure cold and warm cost for the detached case. Keep earlier data restorable and invalidate only changed derived jobs.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No new farm registry, ownership inference, licence change, silent partial farm, invented subsurface detail, statutory reinterpretation or new national build.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- Show a browser regression and machine-readable five-row reconciliation against the prior behaviour with coverage, unresolved states, legal provenance, common-cell deltas and exact union totals. Test holes, stale label, retry, missing reference, export selection and blocked extent. Revert to prior calculation with unsafe outputs withheld if parity fails.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** m03 requires the f01 invariants, m02 and approval. If any fail, retain m01 diagnostics and recommend h01 or g01 when eligible. When entry is blocked, resolve m01 or p01 first. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
