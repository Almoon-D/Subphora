<!-- Copyright (c) 2026 Almoon-D. All rights reserved. -->

# m02 · Does ranking beat simple maps?

**Field skill pending in every domain and at both scales.** No historical sample
was supplied. These artificial farms show how a seemingly strong result can reverse
when recorded sites cluster near the inventory. No scoring change qualifies for m03.
Only an approved presentation or abstention proposal remains eligible there after
p01 and f01. The [m01](../m01/README.md) overlapping-region failure still vetoes
a geography claim.

## Reproduce locally

Start at the repository root with Python 3.15, the locked development environment
(`uv sync --locked` once) and empty owner overrides. The first two commands only
print to stdout. They need no server, credentials, previous report or data directory.

```sh
uv run --locked --offline --no-sync python -B -m scripts.m02
uv run --locked --offline --no-sync python -B -m scripts.m02 --json
uv run --locked --offline pytest -n0 -q tests/unit/test_m02.py
```

The [v1 specification](../../config/experiments/m02.yaml) pins the
[contract](../../config/experiments/m01.yaml) and the two development eligibility
masks verified by rerunning m01 at `cf763d0f8bff586972812d4fb9331f6a76c89a63`.
The inherited v0.27.0 model and m01 perturbations are unchanged. The JSON gives
code and settings digests, the synthetic edition and dates, template CRS, affine,
quality, missingness and mask digests, fold exclusions and aggregate comparisons.
No private input mode. Discard any failed run. No results or production caches
are written. An independent historical map replay still uses the m01 command.

## Results

The budget is 10% of each farm's usable area. Capture is the share of distinct
recorded positives inside it, with fractional credit at ties. The table shows
the later period. Development has the same rates by construction. The gains and
paired 95% block intervals are in percentage points against the strongest simple
control chosen in development. All results are synthetic.

| Domain | Scenario | Cell | Control | Control capture | Displayed index | m01 | Gain [95%] | m01 ha served |
|---|---|---:|---|---:|---:|---:|---:|---:|
| Band | Inventory | 5 m | Permeability | 40.3% | 60.5% | 60.5% | +20.3 [17.0, 25.1] | 580 |
| Edge | Inventory | 5 m | Nearest | 83.3% | 0% | 0% | −83.3 [−91.7, −77.8] | 580 |
| Band | Transfer | 5 m | Permeability | 40.3% | 60.5% | 60.5% | +20.3 [17.0, 25.1] | 580 |
| Edge | Transfer | 5 m | Uniform | 10% | 0% | 0% | −10 [−10, −10] | 580 |
| Band | Inventory | 100 m | Permeability | 40.3% | 40.8% | 0% | −40.3 [−44.3, −37.6] | 0 |
| Edge | Inventory | 100 m | Nearest | 70% | 0% | 0% | −70 [−72.5, −68.3] | 0 |
| Band | Transfer | 100 m | Permeability | 40.3% | 40.8% | 0% | −40.3 [−44.3, −37.6] | 0 |
| Edge | Transfer | 100 m | Uniform | 10% | 0% | 0% | −10 [−10, −10] | 0 |

- At 5 m the band win coexists with an edge regression. Band lift is 6.05.
  The cutoff tie covers 59.975 ha. The same budget could capture 8.3–75.0%
  depending on tie resolution. Capture at 5% and 20% budgets is 28.3% and 83.3%.
  The uniform null recovers each budget exactly in expectation.
- Removing proximity from both index and confidence (`neither`) or halving the
  three terrain weights and renormalising (`reduced_dem`) gives the same primary
  capture as the displayed index here. The m01 challenger retains that index only
  where the full stability check passes. The worst common-land Jaccard is 0.663
  at 5 m and 0.400 at 100 m. At 100 m the challenger abstains on every farm,
  losing all 580 ha of service and retaining all 60 positives in the denominator.
- A survey confined to one of ten equal strips gives an effort-only map AUC 0.95
  against land and 0.50 against equally surveyed land. In the 5 m edge inventory
  case, mean displayed AUC falls from 0.690 to 0.431 when background is matched
  on the count of earlier inventory sites within 800 m. Density is a proxy for
  survey effort. Neither measure establishes yield.
- Separately, decision 0030's presence-background routine on the synthetic 100 m
  development grids gives band AUC 0.843 [0.820, 0.875] and edge 0.693 [0.681,
  0.711]. It sees 70 positive rows including aliases, 600 background centres
  before legal screening, ten blocks and zero dry labels per domain. Deduplication
  leaves 60 positives and AUC 0.824 and 0.684. The latter training-only estimates
  feed later confidence. The unlabelled first period starts with no measured skill.
  The separate `within_farm_auc` comparisons against explicit dry and low outcomes
  each have just ten such cases per domain and period. Missing classes return null.
  No calibration or probability follows.

## Eligibility and isolation

| Stage | Per domain and period, identical at both scales and in both scenarios |
|---|---|
| Geography | 10 farms in 10 different 10 km blocks, five folds of two farms |
| Land | 600 ha total, 10 excluded, 10 legally unknown, 580 usable, 58 budgeted |
| Observations | 120 farm rows, 10 duplicate visits removed, 10 undated groups removed, 100 distinct dated sites |
| Precision | 10 excluded at 120 m, 90 retained with 1 m uncertainty contained in both pixels |
| Outcome | 60 recorded positives, 10 explicit dry, 10 explicit low, 10 zero flows with unknown outcome |
| Effort | Five farms with 7 surveys and five with 11, 0.155 surveys and 0.103 positives per usable ha |
| Scientific screen | No further base loss. Full abstention at 100 m only. No failed folds |

The 520 rows also include 40 independent earlier inventory points. They contribute
distance, never positive or negative labels. The historical [queue](../../docs/ROADMAP.md#follow-ups)
records yields at only 2,707 of 139,699 inventory points, concentrated in three
provinces. Without surveyed area and drilling effort per region, historical rates
per hectare, representativeness and location precision remain unknown.

1. Sites link transitively by identifier, family or exact position before splitting.
   Conflicting groups or farms crossing blocks invalidate this restricted design.
   Dates are synthetic prediction cutoffs on 1 January 2024 and 2025, using only
   evidence known strictly earlier. Later farms occupy different blocks. They
   repeat the mechanism, so temporal agreement gives no independent replication.
2. Each farm translates the same m01 development rectangle. Both scales use the
   parcel evaluator, same projected extent and simulated legal mask, one label
   per physical site and complete coarse footprints. The scale comparison pairs
   native budget captures within the same farms. It does not test the national
   projection or create finer labels. All analytic inputs use m01's full age
   factor. The terrain has a fixed 2 km context. Real upstream influence can
   extend beyond it and remains unverified.
3. Inventory allows an earlier independent point west of each farm, across its
   block boundary. Transfer removes whole blocks whose minimum possible
   separation is within the 10 km evidence reach, conservatively including two
   block rings. All transfer distances saturate. Nearby inventory utility is
   untestable there. Rebuild distance and confidence together. Reuse computations
   only for identical template, offsets and skill or identical training histories.
   No gated source, private update or learned feature is available. Stale skill,
   admissions and extra derivative bands are refused. No post-test selection.
4. Choose among uniform, permeability and nearest in that order on ties. Charge
   the full budget even for refusals. Bound cutoff credit by sorting the number of
   positives per tied cell, allowing multiple sites per pixel. Resample whole
   blocks jointly 400 times, weighting by distinct positive counts. The ten blocks
   give nine effective blocks by squared sum of counts over sum of squares.
   The inherited minimum is 30 positives in five blocks, with five effective
   blocks required here. Screen all viable strata for harm. A conservative normal
   planning calculation for 80% power at a five-point gain with paired block SD
   one gives 3,140 effective blocks. This worst-case sensitivity is illustrative.
   Repeated templates can give very narrow intervals despite little information.
5. The [programme](../../docs/session-zero/PROGRAMME.md#rules-for-comparing-maps)
   requires a gain of at least five points, positive lower bound, at most five
   points of stratum or service loss and intact geography, uncertainty and safety.
   The synthetic results cannot pass. No trial changes the existing baseline.

## Missing for field validation

Keep all real final geography and the period from 2026 closed. Before any real
read, freeze an authorised local sample manifest, independent final blocks,
periods, precision, power assumptions and pipeline. Required inputs include
dated site and related-drilling links, surveyed boundaries and effort, compatible
positive outcomes and independently documented dry or low outcomes for their own
analyses, location uncertainty, prediction-date legal coverage and exclusions,
original job settings, editions, level snapshots and lineage for every training
feature and cache. Historical admissions, skill and private adjustments must be
reconstructed inside training or excluded. Unbounded influence, unverified
provenance and conflicting map views preclude confirmation. Keep records local.
