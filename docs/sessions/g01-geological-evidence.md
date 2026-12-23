# Session g01 — What can a section legitimately show?

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Correct unsupported lithology and direction-dependent interpretation in 2D and 3D while keeping observable borehole depths. Preserve the usefulness of a shared section engine and make unknown volumes legible.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require explicit approval to revise decisions 0033 and 0051, including removal of total-depth-only support for lithology and the current reach test. Without that approval preserve the baseline and stop. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/MASTER_PLAN.md` §§3, 4.4, 4.6. Decisions 0031, 0033, 0047, 0049, 0051. Probes 4 and 6. `docs/knowledge/igme.md`.
- `config/defaults/section.yaml`, `src/subphora/model/section.py`, `src/subphora/services/section.py`, `src/subphora/domain/section.py`, `src/subphora/domain/block.py`, `web/src/block/BlockView.tsx`, `web/src/block/block.ts`, `web/src/section/`.
- `tests/unit/test_section.py`, `tests/unit/test_block.py`, `web/e2e/section.spec.ts`, `web/e2e/block.spec.ts`.

## Build

1. Capture the old synthetic outputs, including the test expecting an unlogged hole to extend reach. Add paired cases varying only length, location and presence of the stick. Keep the measured total depth visible with provenance. Require unchanged lithology, support, reach and unknown mask when only unlogged length changes. Document the superseding decision and intentional test change.
2. Compare observation-only columns with supported contact projection. Distinguish surface mapping, usable dip and direction, structural assumptions and verified intervals. Resolve or abstain on a reversed line, strike-parallel apparent dip, vertical and overturned strata, conflicting contacts, gaps, uncertain faults, fracture context and cross-fault evidence. Reject coloured unnamed units and unsupported extrapolation below a partially constrained row. Avoid using the same evidence twice.
3. Check co-located 2D and west–east block cells on sloping terrain at fixed world coordinates, row depths, ground datum, support thresholds and unknown masks. Test clipping of sticks, water and context by footprint, depth and cuts. Mark unavailable outputs in reports instead of implying a geological export. Keep water scenarios separate and check agreement with the h01 arithmetic if available. Exercise phone-size rendering, keyboard access and a text alternative.
4. If permitted logs already exist, reserve entire independent boreholes and all derivatives. Compare contact-depth errors, per-unit thickness, unassigned volume and structural violations with simple alternatives. Otherwise ship only the approved evidence correction and a reproducible synthetic table, flagging geological accuracy unverified.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No 3D inversion, categorical kriging, fabricated contacts, use of length, head or weather as a rock log, new instrumental measurements or change to the water estimator.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- A reversible paired demonstration shows unknown below support, visible depth sticks, reversal invariance or symmetric refusal, and consistent cross-view clipping. Record intervention counts and remaining unknown volume. If a safe interpretation fails, revert to observations and unknowns for the affected geometry. Retain the real-phone and MAGNA checks until actually performed.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** m03 after its prerequisites, or h01 independently. If approval is absent, use m01 or h01. Independent logs would justify a new evaluation decision only. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
