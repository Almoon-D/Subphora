# Session d01 — Connect water needs, restrictions, uncertainty and cost

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Make the screening decision intelligible in Spanish from the first parcel check to an offline visit. Let the farmer state intended use, required quantity, time and budget. Keep unknown feasibility visible throughout.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require reviewed m03 and h01, including f01 and p01 safeguards. Require explicit approval for changes to 0031/0034/0035/0049 as applicable, the terrain-proxy refusal rule and the scenario interface. If h01 did not establish field accuracy, only correct software inconsistencies and label ranges as assumptions. No model promotion is included. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§3, 4.3, 4.5–4.7, `docs/knowledge/legal-groundwater.md`, `config/legal/es/es.yaml`, `config/defaults/legal.yaml`, `config/defaults/drilling.yaml`. Probes 3–6. Decisions 0031, 0034–0038, 0043, 0044, 0049, 0050.
- `src/subphora/services/legal.py`, `src/subphora/legal/engine.py`, `src/subphora/model/depth.py`, `src/subphora/model/trend.py`, `web/src/legal/LegalPanel.tsx`, `web/src/field/session.ts`, `web/src/field/FieldPanel.tsx`, `web/src/App.tsx`, `web/src/parcel/Depth.tsx`.
- `tests/unit/test_legal.py`, `tests/unit/test_legal_api.py`, `tests/unit/test_depth.py`, `tests/unit/test_report.py`, `web/e2e/field.spec.ts`, `web/e2e/packs.spec.ts`, `web/e2e/wells.spec.ts`.

## Build

1. Capture the current 7,000 m³/year, unknown peak flow and +20 m baseline. Test explicit versus assumed demand, time, peak flow, existing uses and budget with units. Never multiply a limit by parcel count or infer a legal estate from grouping. Include inputs in scenario/cache identity. Compare 6,999/7,000/7,001, region and district changes, overlapping bodies, at-risk, unknown and blocked cases.
2. Keep dated official sources, articles, disclaimer and unanswered questions. Verify current applicable texts through permitted channels or queue exact live checks and withhold affected conclusions. Never clear a statutory distance from terrain or an incomplete inventory alone. Test unavailable and empty official layers. Distinguish authority, legal assessment point, parcel coverage, permissions and economic feasibility before navigation.
3. Reproduce h01's point/grid, conflicting-screen and clipped-head discrepancies. Use one consistent approved computation order and support policy, abstaining on unresolved conflicts. Preserve public versus private level separation. Distinguish static head, depth, dynamic drawdown, productive interval, construction depth, sustainable yield and quality. Keep 10/20-year scenarios conditional on dated support. Show a Decimal cost sensitivity including incremental metres, local quote date, exclusions and unknown quantities. No invented yield or expected return.
4. Walk through desktop and narrow-screen comparison, keyboard, screen reader labels, large controls, print and offline paths. Test A → choose rank 1 → exit → switch to B → enter → save a note. Resolve old target identity explicitly, preserve visits, distinguish a GPS radius from evidence and keep permissions visible. Test stale offline layers, no GPS, accuracy >10 m, failed sync, reload and idempotent retry. Reproduce the two offline-pack timeouts in `docs/session-zero/CHECKS.md` before claiming field readiness. Separate download progress, reload and cache recovery from the timing budget. Keep real-device tests pending when unavailable.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No fresh legislative assertion from memory, permit automation, fabricated pump tests, price scraping, new forecasting model or forced field survey.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- Demonstrate the same dated decision and missing reasons across screen, PDF, ZIP and field mode. Tests cover thresholds, missing layers and unsupported scenarios. Supply an unaided Spanish task script with measurable mistakes and timing versus ordinary public-map use. Separate observed results from proposed user research. Roll back to explicit unknowns and preserve previous records if parity fails.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** If blocked, complete the missing h01 or m03 evidence first. On completion pause for owner evaluation. Only a separately eligible h02 or private w01 path may be proposed. No rollout follows user-test failure. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
