Copyright (c) 2026 Almoon-D. All rights reserved.
# 0046 — A candidate holds the area's inputs and sits inside its zone

- Date: 2026-12-08 · Status: accepted; amended by 0066 · MASTER_PLAN §4.3 (Candidates); 0006
- Found: in a walkthrough, all five candidates of a 250 m disc lay on its rim. Two causes:
  a cell lacking permeability scored higher because the weights renormalise over what is
  present, and a plateau of equal index was ordered north to south, so its north edge won.
- Decision: a cell that lacks an input present in at least `min_input_share` of the area
  is not a candidate. Equal indices are ordered by confidence, then by the mean index of the
  square of half-width `neighbourhood_m` (outside the area counts as zero), then position.
- The index itself is unchanged: renormalisation stays the model's rule (0006); only the
  choice of spots refuses to reward a missing input.
- Rejected: penalising missing inputs in the index (changes every map and the validation).
