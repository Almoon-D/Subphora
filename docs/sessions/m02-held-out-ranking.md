# Session m02 — Test whether ranking beats simple maps

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Measure how much useful land can be prioritised on independent historical sites at the supported scale. Produce a repeatable comparison and a domain-by-domain verdict even if only leakage and metric correctness can be tested here.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require the reviewed m01 replay, frozen comparison protocol and eligibility masks. Real labels are optional for building and validating the evaluator. Do not start with a broken replay or inspect reserved outcomes before freezing decisions. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§3, 4.3. Decisions 0027–0030, 0040, 0041, 0046, 0048. Probes 1–2 and the m01 report. `docs/knowledge/igme.md` and `docs/knowledge/nationwide-inputs.md`.
- `config/defaults/validation.yaml`, `config/defaults/model.yaml`, `src/subphora/services/validation.py`, `src/subphora/model/validation.py`, `src/subphora/services/national_compute.py`, `src/subphora/services/parcel.py`, `src/subphora/services/wells.py`.
- `tests/unit/test_validation.py`, `tests/unit/test_national_build.py`, `tests/unit/test_parcel_vegetation.py`, `tests/unit/test_past_water.py`.

## Build

1. Freeze distinct positive sites, actual dry/low-yield cases if any, periods, land denominator, fold counts, buffer reach, viable domain sizes, precision and power limits, exclusions and untouched final geography. Keep an eligibility flow table. Report historical sampling bias by area and survey intensity. Do not turn zero IGME flow or arbitrary background into failures.
2. Reproduce current presence-background AUC with its block bootstrap separately. Group physical sites, aliases, repeated readings and related drillings before splitting. Hold out entire farms and spatial blocks, with a second period where possible. Test a known-inventory scenario with only independent earlier neighbours and a separate buffered transfer scenario. Flag saturated proximity comparisons. Inside training only, fit thresholds, admissions, feature choices and transformations. Rebuild all affected proximity, evidence, derived maps, private updates and cached skill. If provenance cannot exclude test sites, drop the offending arm or label it exploratory.
3. Compare displayed and proximity-excluded baselines, uniform area, permeability, nearest training inventory, a reduced correlated-terrain model and the m01 challenger at identical points and scales. Include site-density matched background sensitivity and one counterexample where spatial clustering alone produces high apparent skill. Measure paired top-10% capture, lift, ties, usable and served hectares, regional spread and 95% block intervals. Apply the programme thresholds. Compare 5 m against 100 m within farms only when labels and location precision support that unit. Use independent dry and low-yield records for a separate discrimination analysis only.
4. Publish a versioned offline runner, redacted results and exact read-only local command. Include numbers of unique sites, blocks, farms, dry records, lost cases and failures per scale, time and domain. If evidence is insufficient, run known-answer synthetic cases including leakage and return “field skill pending” with the exact missing inputs. Keep the final test closed until the pipeline and challenger are frozen.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No production scoring, data collection, calibration from background, private uploads, extrapolation to unsampled farms or post-test model selection.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- A clean run detects duplicate inflation, wrong dates, leaked derivatives, tied cutoffs, missing blocks, no dry class and zero usable area. A null control has the expected area baseline. Show the owner a reproducible table of wins, regressions and untestable claims. Preserve the previous baseline and discard any invalid run.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** A positive result may qualify a specific challenger for m03 after f01 and approval. A null, negative or pending result permits only a presentation or abstention proposal there. If blocked, m01 is the prerequisite, h01 can run independently. Prioritise p01 then f01 when eligible. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
