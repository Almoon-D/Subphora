# 0044 — The rest time is a setting; time alone is labelled, never taken as stability

- Date: 2026-11-28 · Status: accepted · MASTER_PLAN §4.3; amends 0043 · Owner's ruling
- Context: 0043 counted a reading after 120 min stopped (or for no stated time) as at rest.
  The owner wants the time configurable and no reading taken as reliable by time alone.
- Decision: `wells.levels.rest.min_stopped_minutes` (owner-overridable) and
  `trust_time_alone`. Each own level carries a `RestCheck`; today only `time_only`, shown
  as "not checked stable". With `trust_time_alone: false` such readings stay out
  (`not_checked_stable`). A stopped pump with no time stated stays out (`rest_unstated`). A
  stabilisation check adds its own `RestCheck` and thresholds under `rest` (Follow-ups).
- Rejected: building the stabilisation check now (no recovery data to set it); a reduced
  weight for time-only levels (an unmeasured number).

Copyright (c) 2026 Almoon-D. All rights reserved.
