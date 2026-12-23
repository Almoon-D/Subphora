# Session h01 — Measure head error and check depth consistency

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Build an offline evaluation of depth and hydraulic head and demonstrate the failure cases across numerical and displayed outputs. Deliver a compatibility census and an explicit verdict on whether a geostatistical comparison is justified.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Ready independently after selection. Synthetic checks and a local-only runner require no imported levels. Missing or incompatible evidence prevents empirical estimates, while the software comparisons still run. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§3, 4.3–4.4, 4.6. Decisions 0031–0033, 0043, 0044, 0049, 0051. Probe 4. `docs/knowledge/water-authorities.md`.
- `config/defaults/piezometry.yaml`, `config/defaults/drilling.yaml`, `src/subphora/services/piezometry.py`, `src/subphora/services/basin_levels.py`, `src/subphora/model/depth.py`, `src/subphora/model/trend.py`, `src/subphora/services/section.py`, `web/src/block/block.ts`.
- `tests/unit/test_depth.py`, `tests/unit/test_piezometry.py`, `tests/unit/test_trend.py`, `tests/unit/test_well_levels.py`, `tests/unit/test_block.py`.

## Build

1. Freeze a target head in a specified vertical datum, compatible screened horizon and date window. Enumerate existing licensed station records, duplicate codes/locations, aquifer splits, elevation uncertainty, pumping flags, trend, barriers and usable dates. Exclude incompatible or unverified groups, preserve rejection reasons. Medians over different periods cannot supply a simultaneous target. If only summaries exist, limit claims accordingly. Keep private records separate and local.
2. Reproduce probe 4, including discordant heads with equal within-site ranges, input order and colocated screens. Check same-body filter, 1 m cutover, 5 km boundary, karst, no compatible station, terrain above and below head, unknown datum, stale series and moving time origin. Trace point, depth grid, tap, candidate, section, block, PDF, ZIP and scenarios, documenting absent outputs. Test held-out ground separately from head and compare cost implications.
3. Compare current six-neighbour inverse-square method, nearest compatible point, compartment training median, a simple plane where supported, a disagreement-aware alternative and abstention. Predeclare whole-site and blocked folds, temporal forward tests, alias removal including derivatives, and a sealed final set. Fit preprocessing and intervals only on training sites. Before h02 reserve its final evaluation separately or keep a common final set unopened during method selection.
4. Report unique sites, coverage by domain, date, errors in metres (MAE, signed bias, RMSE, 90th percentile absolute error), nominal 90% interval coverage and width, abstentions, budget and ranking changes. Use paired 95% block intervals, both common-site and all-eligible denominators and a refusal-cost sensitivity. Treat the current range as heuristic. Require at least 10% and 1 m MAE improvement over the best simple comparator, positive lower paired gain, no >1 m tail or absolute bias deterioration and ≤5 percentage points served loss. For a claimed 90% interval require estimated coverage within 5 points, uncertainty precise enough to exclude <80% coverage and no wider median than an independently calibrated simple reference. Report safety failures irrespective of averages.
5. Produce a training-only distance-pair, direction, independent-site and deletion-stability audit for h02. Provide a redacted report and exact local invocation. When no eligible data exist, prove the metrics on known planes, gradients, barriers, pumping and null controls. Mark field performance and interval coverage pending.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No production change to 0031, 0049 or 0051, new downloads, fitted kriging release, artificial observations, long-range forecast or inference from head to yield.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- The comparison reruns from a clean checkout with no personal files. Permutation, coverage and held-out contamination tests detect known failures. The report lists any eligible compartments with evidence or explains why none qualify. Roll back by discarding experimental artefacts. Preserve input and holdout manifests locally under their permissions.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** h02 only if its entry evidence exists. Otherwise retain the simpler comparator or abstention. d01 can consume a negative or pending result with appropriately limited claims after m03 and approval. If unselected, m01 is first. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
