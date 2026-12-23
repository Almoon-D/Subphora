# Session m03 — Show the supported level of spatial precision

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Carry a defensible map decision from the detailed map to the farmer's list, report and field target. Distinguish a stable inspection area, multiple comparable areas, insufficient evidence and an unusable input set.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require reviewed m01, m02 and f01, including p01 safeguards, and explicit approval for the selected presentation under 0006/0046. Changing scores additionally requires a named winning m02 arm at the deployed scale passing the frozen programme gates and explicit model approval. Otherwise keep the baseline model and work only on the approved presentation. If neither scope is authorised, stop. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§4.1–4.3, 4.5–4.7. Decisions 0027–0030, 0034, 0036–0038, 0046 and 0050. Use the reviewed m01 comparison, m02 verdict and f01 invariants.
- `src/subphora/model/candidates.py`, `src/subphora/domain/parcel_map.py`, `src/subphora/services/parcel_compute.py`, `src/subphora/services/national_map.py`, `src/subphora/services/export.py`, `src/subphora/report/pack.py`, `web/src/parcel/`, `web/src/field/FieldPanel.tsx`, `web/src/packs/`.
- `tests/unit/test_parcel_model.py`, `tests/unit/test_parcel_jobs.py`, `tests/unit/test_report.py`, `web/e2e/parcel.spec.ts`, `web/e2e/field.spec.ts`, `web/e2e/packs.spec.ts`.

## Build

1. Replay m01 at each supported scale and retain a matched baseline. Choose the simplest output warranted by its evidence. Whole-area ties, unstable leaders, noncomparable inputs or no local support cannot yield a unique winner. Represent a point only as a labelled inspection waypoint with its own legal status. Never extend a point verdict to a zone. Keep restricted, unchecked and missing areas distinct.
2. Explain input coverage, scale, age, confidence components, stability and validation design separately in plain Spanish. Preserve contributions, provenance, confidence and missingness on every estimate. Distinguish no score, low support, applicability conflict and inability to separate alternatives. Protect muted no-data, readable legend breaks, list access, keyboard use and phone tap targets.
3. Check one consistent version of the decision on API, tap, list, map, comparison, PDF, ZIP, offline pack and field guidance. Use versioned cache invalidation for changed semantics. Test an overlapping national region and a detached farm. Preserve historical estimates and show a dated warning or withhold obsolete targets. Where a format cannot carry the revised semantics, say so and suppress misleading rankings.
4. If model promotion is expressly within scope, reproduce its held-out result with the frozen manifest, verify no regressions by scale or domain and roll out only in qualified domains. Otherwise assert bitwise baseline score parity. Record the decision, version and reset procedure without altering stored observations.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No additional learned criteria, automatic production promotion, probability from a presence sample, universal legal pass, drilling instruction or automatic conversion of old visits.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- Show same-land before and after examples including a flat field, tied peaks, real contrast, missing coverage and blocked candidate. Regression tests enforce the chosen gates, target identity, export privacy and reversal to the previous safe model with unsupported pins hidden. Report claims supported and claims withheld.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** d01 needs h01 and its own approval. If entry fails, return to the missing m01, m02, p01 or f01 result. With inconclusive skill retain presentation-only work when approved, or stop. h01 remains independent. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
