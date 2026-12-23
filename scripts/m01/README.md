<!-- Copyright (c) 2026 Almoon-D. All rights reserved. -->

# Can the map distinguish places within a farm?

**Keep the index. Avoid a unique target.** The smallest change worth testing is to
show the extent of equal maxima, with a way to say “sin preferencia”. Keep the
five existing pins as the comparator. A wider tie-break alone can move the leader
between distant patches with identical scores. Even the intersection of several
top sets can be empty or cover much more than the proposed visit budget.

These are synthetic screening results. No field skill, yield, price quote, authority
clearance or production change follows from them. The geography check below fails
for overlapping regions. It rules out claiming agreement across map views.

## Reproduce

From the repository root with Python 3.15 and uv, install the locked environment
once, including the development group. Use the clean checkout's empty owner
overrides for the synthetic report.

```sh
uv sync --locked
uv run --locked --offline python -m scripts.m01
uv run --locked --offline pytest -n0 -q tests/unit/test_m01.py
```

Open `data/m01/comparison.html` locally. Its Spanish comparisons have embedded
images and need no server. `metrics.json` holds the manifest, specification, all
arms and pairwise overlaps. `performance.json` separates variable timings and
peak traced allocations from reproducible results. Discard `data/m01/` to roll
back the experiment. No production job directory is used.

The [frozen specification](../../config/experiments/m01.yaml) records the starting
revision, default file digests, controls, reserved seeds, cutoffs and evaluation
contract. The code at that revision inherits v0.27.0 from `8bfefbf`. The two
reserved translations were read after designing the experiment. They test the
same artificial mechanism and provide no independent field outcomes. No fitting
or selection on these runs is justified.

## What moved

| Control | Observation | Interpretation |
|---|---|---|
| Two plateaux | 2,122 of 5,781 cells tie at the maximum. The components cover 11,025 and 42,025 m². Changing 50 to 100 m moves the first pin 552.27 m. Reversing traversal moves it 608.28 m. | The decile sets are identical. The wider square favours the broad interior. Position breaks the remaining ties. |
| Uniform | Five pins despite a whole-map tie. All six pairwise comparisons have no informative top set. | Abstain even when the displayed confidence is high. |
| 250 m disc | 323 maxima among 7,841 scored cells. The wider neighbourhood moves the leader 61.03 m. Removing proximity from both channels leaves the first choice at each width unchanged. | Tie-breaking moves the pin. The full decile tie expands the intersection to 43,325 m². |
| Same disc with synthetic national validation | Mean confidence rises from 0.6214 to 0.8214. The high count rises from zero to 7,841. Removing proximity evidence alone returns it to zero with unchanged indices. | No measured local skill. All five depths remain unknown. The simulated point checks mark all five as probably not allowed. |
| Same disc with mock levels | The wider neighbourhood raises the two cost bounds by €49 and €180. | The candidate moved across a synthetic head surface. No new measurement or legal assessment. |
| Five plots | The hole and gaps are excluded, leaving 48,400 m². The leading 20 cells tie. The eastern subset removes the first pin and changes the first plot by a 100 m move. | Common scores stay identical. Re-ranking that land gives Jaccard 1, but the original shortlists have no shared core. Abstain. |
| Fixed valley | At the same centre, northward extension changes channel distance from 550 to 0 m. Adding 500 m of buffer instead gives 50 m. The individual police-zone finding changes from clear to authorisation even with an unreadable official layer. | Captured upstream area changes. The terrain proxy cannot establish clearance. The overall status stays conditional. |

The rectangular controls use a shared projected frame, 2 km of terrain context,
and 60 complete 100 m footprints each. A finer index is averaged only when every
underlying cell is eligible. No coarse observation is multiplied into fine labels.

| Case | Worst pair at 5 m | Worst pair at 100 m | 5 m vs 100 m decile Jaccard | Strict pair reversals across scales |
|---|---:|---:|---:|---:|
| Development | 0.866 | 0.400 | 0.200 | 38 / 1,381 |
| Reserved 1 | 0.852 | 0.455 | 0.300 | 234 / 1,583 |
| Reserved 2 | 0.858 | 0.250 | 0.667 | 188 / 1,526 |

All six medians are 1. The 100 m cases fail the 0.50 floor under a half-cell
eastward shift. In development the shift moves the first coarse point 111.80 m.
Removing western competitors excludes the original leader and moves it 273.91 m
at 5 m and 223.61 m at 100 m. Both reserved fine grids move 55.90 m within ties
when the half-width doubles. Only the fine rectangular cases qualify within their
own perturbations. That result cannot be transferred between scales.

The wetness sensitivity shifts the 100 m breaks by `ln(cell_m / 100)`, matching
the cell-size term for a self-draining cell. The three cross-scale overlaps stay
the same, while the reversal counts change. This analytical check cannot correct
routing or calibrate classes. The coarse and fine controls isolate resolution in
one CRS. The notebook's small mocked national build supplies only the disc's
validation. Its request-relative features are never moved between extent arms.

## Reading the evidence

- The production evaluator, completeness filter, selector, summary and candidate
  explanations run before comparisons. Stored index, confidence and skill must
  agree exactly as float32, including missing cells. The copied job also has to
  match the ordered candidates, missing reasons, depth, costs and scenarios.
- Use `cases.<case>.runs.<arm>`. Each synthetic grid gives its CRS, affine, shape
  and masks. Decode each `masks_hex` value with `bytes.fromhex`, then NumPy
  `unpackbits` in big-bit order, trim to height times width and reshape row-major.
  Source editions, dates and resolutions for the disc are synthetic catalogue
  metadata. Analytic controls assume current inputs at grid resolution except
  permeability (100 m) and soil (250 m). The plateau inputs are prescribed.
- Eligible land requires a finite score, minimum confidence and complete inputs.
  Gated criteria count only in their admitted domains for scoring. The existing
  completeness filter still works across the whole area. The gated stress case
  separates inapplicable inputs from missing observations. Complementary half
  masks lose every candidate to incompleteness. Unknown legal coverage is tallied
  separately. A point assessment never becomes an area mask.
- Four-neighbour components group eligible equal maxima. The decile includes the
  entire cutoff tie. `membership_jaccard` intersects the original selections with
  common eligible land. `common_rank_jaccard` first recomputes both cutoffs on
  that land. Empty or nondiscriminating sets have no statistic. Strict reversals
  omit ties and require matched centres. Half-cell shifts use exact strip area
  for overlap only. Pin displacement uses projected centres.
- Report stability per case across the declared arms. Require a median of at least
  0.70, a worst supported pair of at least 0.50, no indeterminate pair and a
  nonempty intersection of complete selected footprints. This conservative
  minimum also guards every supported stratum. Five of twelve case variants
  abstain, including the flat control. Variants reuse land. This fraction has
  no population interpretation. Movement over 50 m vetoes a unique target.
- Uniform and permeability references inherit the same scientific screen.
  Their model means describe that screen. Weight changes renormalise the
  always-admitted weights. Omitting proximity from the index also changes the
  coverage term. Omitting evidence alone preserves the index. Missingness,
  references and the wetness sensitivity are separate diagnostics.
- The geography probe tests a hole, one no-data pixel and a value on a class
  break across the UTM 29/30 boundary. Single-region tiles, taps, report PNG
  and COG agree at the sampled centres. With conflicting valid grids, 16 of 16
  valid overlap samples disagree across both orders, zooms and tile sizes.
  The last valid region wins the tile while the first wins the tap. This uses
  tiny grids and zooms 16–17 to isolate ordering. It does not verify PDF
  downsampling, real imagery, phone caches or national service coverage.
- Performance covers both terrain evaluations, scoring and comparison of the
  rectangular cases after warm-up. Traced Python and NumPy memory excludes
  untracked native allocations. Neither timing nor peak is a nationwide estimate.

## One private replay

On the authorised offline machine, use a trusted read-only copy, the matching
v0.27.0 settings and a single original request. Preserve nanosecond modification
times, particularly for `map.json` and the level file. The job fingerprint uses
them. The default layout under ignored `data/m01-copy/` is

```text
area.json                         original AreaOfInterest request, including geometry
data/parcels/regions/<id>.json    completed parcel manifest
data/parcels/regions/<id>.tif     original band stack
data/parcels/analyses/<id>.json   saved analysis
data/parcels/outlines/<id>.json   projected polygons
data/national/map.json            matching map edition
data/national/regions/*.json      all overlapping region manifests from that edition
data/piezometry/piezometers.json  matching imported level snapshot
```

```sh
uv run --locked --offline python -m scripts.m01 --local
```

The command prints aggregates only. Compare `base` with `wide` for 50 and 100 m,
`no_score` and `no_evidence` to separate proximity channels, and `neither` with
`wide_neither` to repeat both widths without proximity. No assessment is inferred
at a new location. Null cost or legal differences mean unsupported comparisons.
Do not upload the input or output. A refusal invalidates that comparison. Files
and metadata can verify consistency, but cannot prove lineage of unrecorded
observations. Without the matching snapshot, historical accuracy remains pending.
