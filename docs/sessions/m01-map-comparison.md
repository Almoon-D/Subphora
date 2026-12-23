# Session m01 — Can the map distinguish places within a farm?

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Deliver an offline, reproducible comparison of today's five candidate pins, tied areas, a stability-based shortlist and refusal to distinguish. Show the same farm side by side and recommend the smallest defensible change. This is the first trial. No national build, personal file, historical rerun or new observation is required.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. No scientific prerequisite. On the draft planning base follow the owner's trial instruction in place of the header's automatic completion steps. Require a separate branch and draft-only delivery in that case. If the planning files have landed on main, use the normal approved-session path. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§3, 4.1–4.3, 4.6–4.7. Decisions 0006, 0027–0030, 0041, 0046, 0048, 0050. Notebook probes 1–3 and 6.
- `config/defaults/model.yaml`, `config/defaults/parcel.yaml`, `config/defaults/national.yaml`, `src/subphora/model/evaluate.py`, `src/subphora/model/candidates.py`, `src/subphora/geo/terrain.py`, `src/subphora/services/parcel_compute.py`, `src/subphora/services/national_map.py`, `src/subphora/store/national.py`.
- `tests/parcel_support.py`, `tests/national_support.py`, `tests/unit/test_parcel_model.py`, `tests/unit/test_parcel_jobs.py`, `web/src/parcel/ParcelPanel.tsx`, `web/e2e/parcel.spec.ts`.

## Build

1. Before comparing, freeze cases, config, seeds, spatial masks, periods, class breaks and the programme's thresholds in a machine-readable experiment specification. Keep a separate set of synthetic or permitted areas unseen during design. Give each run a manifest, counts and exclusions. Measure runtime and memory at both scales.
2. Build a small offline command using existing computation and explanation functions. Start with the plateau and 5 m disc in probes 1 and 2, the fixed valley in 3 and the five-plot outline in 6. Anchor all features in world coordinates. Reproduce the baseline bands, candidate order, missing reasons and confidence before evaluating alternatives. Fail that comparison on a replay mismatch. Compare 100 m and 5 m on common support with matched masks, context and scale-appropriate terrain classes. Never upsample a label and count it as new evidence.
3. Compare unmodified selection with equal-score connected areas, robust overlap across runs and explicit no-preference. Include simple permeability and uniform reference maps. Keep score and confidence inputs visible. Vary one factor at a time, then predeclared combinations. Cover 50/100 m half-widths, ties and traversal order, weight perturbations, correlated DEM criteria, proximity score and evidence separately, gated and missing layers, grid phase, extent, buffer, clipping, rounding and partial overlap. Check high confidence with no measured local skill and differentiate inapplicable from missing inputs.
4. Report tied area, chosen and discarded land, first-point metres, first parcel changes, pair reversals, top-decile Jaccard, refusal rate, legal or cost differences where supported and cases with no discrimination. Separate membership from changed competitors. Retain the worst failures. Include a same-extent, same-palette side-by-side image or HTML with boundaries, missingness, effective resolution, legend and a Spanish explanation of what is safe to infer. Verify cell centres at a CRS boundary, overlap ordering, tile/tap and export agreement, including a hole, no-data pixel and a class edge.
5. Support read-only local replay with a copied job, matched national manifest and level snapshot. Print exact invocation and required files, including how to repeat the two neighbourhoods and the proximity exclusion. Store no private path, identifier, coordinate or raw derived layer in Git or logs. If missing, complete the synthetic report, state empirical accuracy pending and freeze the m02 evaluation protocol before tuning.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No production defaults, candidate, legal or UI changes. No outcome fitting or migration. No claim that stability measures predictive accuracy.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- A documented command regenerates the comparison and machine-readable metrics from a clean checkout. Tests cover equal flat and informative controls, missing inputs, deterministic reruns, area drift and mismatched versions. Explain any movement beyond 50 m without evidence and apply the programme's zone thresholds. If uninformative, recommend abstention. Discard experimental outputs to roll back.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** After a verified replay, m02 is eligible even with no local outcomes. Prioritise p01 if its approval exists. On a broken replay stop that arm, repair within scope or record the blocker. h01 remains independent. If the trial instruction is missing, wait for an explicit launch. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
