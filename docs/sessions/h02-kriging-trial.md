# Session h02 — Can spatial dependence improve compatible heads?

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Challenge the best simple h01 method and the production IDW on identical withheld locations. Restrict conclusions to the connected compartments, periods and support actually tested.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require h01 and an authorised, versioned dataset with known compatible screens, reference, period and defensible connectivity. Require untouched sites, spatial blocks and enough training pairs in every fold. As a conservative proposed minimum use 30 independent training sites, five occupied blocks and five distance bins each supported by 10 distinct sites and 20 pairs. Require more than one direction, usable short lags, residual structure above noise and stable ranges on cluster deletion. Pair counts alone are insufficient. If any condition fails, stop before changes and retain h01. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§2–3, 4.3–4.4. Decisions 0031–0033, 0051. Probe 4, h01 report, its locked metrics and untouched evaluation manifest.
- `src/subphora/model/depth.py`, `src/subphora/services/piezometry.py`, `src/subphora/services/basin_levels.py`, `config/defaults/piezometry.yaml`, `tests/unit/test_depth.py`, `tests/unit/test_piezometry.py`.

## Build

1. Pre-register a small set of candidate variograms and practical bounds in experiment config. Reconfirm h01 folds and leakage exclusions. Use train-only trends, transforms, distances and covariance fits. Keep an unmodified baseline run and a blind final comparison. State which data could falsify the connectivity assumption.
2. Compare ordinary kriging with IDW, nearest, median, local plane, h01's best alternative and abstention. Add regression residuals or anisotropy only with independent covariate support and stable directional evidence on training folds. Do not bridge suspected barriers. Check positive-definite fits, singular sites, trend sensitivity, deletion of dense clusters, extrapolation and fallback refusal.
3. Report h01 metrics and decision gates unchanged with paired spatial uncertainty, period tests, large errors, common support, all-site service, interval reliability and width. Separate conditional kriging variance from observation, parameter, datum, boundary and time uncertainty. Test block-residual calibration without touching final cases. Show the effect on depth, scenario assumptions, location choices and budget bands.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No geological or binary outcome interpolation, shared layer, production dependency, new data source or promotion of a winning method.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- Produce a replay command, per-compartment decision table and negative controls for no structure, isolated barriers and clustered duplicates. Reject weak, unstable or overwide results even after a mean gain. With inadequate fresh evaluation, label exploratory and discard the candidate. Keep h01 and production untouched.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** Return the restricted finding for a separate design decision. d01 may use only approved evidence. If blocked or rejected, use h01 and proceed to independently eligible f01 or g01. No automatic implementation follows. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
