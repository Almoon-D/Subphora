# Session p01 — Make membership of a report explicit

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Prevent accidental inclusion of observations, media and wells outside the intended property or without a deliberate choice. Keep the existing PDF and professional pack. A gap note appeared in both default outputs in probe 6.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require owner approval for private-by-default field exports and the explicit selection policy, including any departure from 0038. This urgent fix can proceed independently of map research. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§2–3, 4.6–4.7, decisions 0036, 0038, 0040, 0050. Probe 6.
- `src/subphora/services/export.py`, `src/subphora/services/field.py`, `src/subphora/services/wells.py`, `src/subphora/report/document.py`, `src/subphora/report/pack.py`, `src/subphora/geo/shapes.py`, `web/src/parcel/ParcelPanel.tsx`.
- `tests/unit/test_report.py`, `tests/unit/test_wells.py`, `web/e2e/parcel.spec.ts`.

## Build

1. Capture the current result with a failing regression. Use a concave farm, hole, road, detached plot and adjacent outsider, including a target-linked note outside and a track crossing the boundary. Test contentless, no-position and low-accuracy records too. Compare current box selection with explicit scope for every record type.
2. Apply an authoritative server-side scope to all formats. Keep a rectangular prefilter only for speed. Test geometry membership including holes, boundary uncertainty, target mismatch and no fix. Separate unrelated and ambiguous records. Require explicit selection for private content, with media subordinate to selected records. Show a Spanish preview of inclusions, exclusions and unknowns. Decline unsafe selection, stale snapshots and missing permission.
3. Carry the same approved set to PDF, nested PDF, CSV, GeoPackage, manifest, media and well readings. Check cached and offline copies, file names and metadata. Preserve underlying private history. Record an explicit policy decision. Document a safe fallback that disables private attachments or refuses the affected export if selection cannot be guaranteed.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No reclassification of historical ownership, new sharing mechanism, public upload, deletion of existing records or redesign of scoring.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- Tests inspect actual generated files for unique synthetic markers, including empty and interrupted requests, stale grants and opt-in combinations. Every selected in-scope marker appears only where authorised. Zero unselected markers appear. Demonstrate a clean default pack, an explicit private export and the fail-closed fallback. An old binary with unsafe selection is an unacceptable rollback.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** On success f01 needs m01 and its own approval, and w01 needs a separate private-history decision. On failure keep affected exports internal and blocked. m01, or m02 after m01, remains independent. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
