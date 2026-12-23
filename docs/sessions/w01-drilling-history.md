# Session w01 — Enter once and retain private drilling history

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Extend the existing registry so a contributor can enter or import historical drillings once, correct them without losing provenance and recover a usable private archive. This increment must remain useful without a central service.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require the reviewed p01 selection safeguards and explicit approval for private history, migration, deletion and isolation policy under 0039/0040/0043. Require a defined single-organisation deployment or proven individual scope. No additional organisation may use an unpartitioned installation. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/session-zero/CONTRIBUTIONS.md`, `docs/MASTER_PLAN.md` §§2–3, 4.3, 4.7, 4.9. Decisions 0036, 0038–0040, 0043, 0044. Probes 1 and 5.
- `config/defaults/wells.yaml`, `src/subphora/domain/wells.py`, `src/subphora/services/wells_csv.py`, `src/subphora/services/wells.py`, `src/subphora/store/wells.py`, `src/subphora/services/backup.py`, `web/src/wells/`, `web/src/field/db.ts`, `web/src/field/outbox.ts`.
- `tests/unit/test_wells.py`, `tests/unit/test_well_levels.py`, `tests/unit/test_auth.py`, `tests/unit/test_backup.py`, `web/e2e/wells.spec.ts`.

## Build

1. Baseline form, CSV, offline readings, update, conflict and delete semantics on a disposable pre-migration store. Compare same-name different coordinates, renamed well, duplicate import, same id conflicting revision and correction of a reading. Test two users and two isolated roots including offline account changes and exports. Keep every legacy entry private and preserve its original meaning and dates.
2. Implement only the approved gaps in the private design. Maintain stable identity, versioned corrections, original units, precision, provenance and supersession. Include position uncertainty, datum, drilled date/depth, screened intervals, optional logs, static/dynamic levels, pumping, yield, test duration and outcome when known. Preserve partial records and explicit unknowns. Keep untested, unexplained zero, abandoned, insufficient and documented dry distinct. Never promote any positive flow to sustainable success.
3. Use one validation path for manual entry and imports, with conflict preview, row errors and repeatable correction. Verify accidental units, missing CRS, duplicate dates and intervals, invalid coordinates and contradictory values. Record a local entry before offline acknowledgement. Preserve unsynced material across retry, reload, logout, revoked access and storage failure. Never replay another user's outbox. Test old schema compatibility and version collisions.
4. Provide private history export and verified round-trip restore on disposable data, respecting the p01 boundary. Design and test reversible migration, tombstones and policy-compliant deletion. Show owner in Spanish which entries are eligible for the existing private layer, which remain unresolved, and why. Ensure repeated or superseded versions never add evidence twice.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No central API, sharing defaults, consent backfill, transfer, pooled model, changed distance kernel, OCR, document partnerships, production migration or destructive action on owner data.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- A synthetic dry well, unknown test, duplicate, correction and private-only record survive reload, repeat import, backup, export and restore exactly as authorised. Compare against original storage and demonstrate rollback without discarding revisions. On an isolation or migration failure withhold the migration and stop.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** w02 only after all privacy and restore tests pass and rehearsal is approved. If blocked by export policy, p01 first. If sharing is declined, finish with private history. m01 and h01 stay independent. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
