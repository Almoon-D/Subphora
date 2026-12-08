# 0049 — Water-table trends as scenarios, never forecasts

- Date: 2026-12-08 · Status: accepted · MASTER_PLAN §4.3; 0031, 0043, 0044
- Decision: per piezometer, on monthly means of the last 15 years, a line plus an annual
  harmonic; the 95 % interval from a 12-month moving-block bootstrap of the residuals,
  seeded per piezometer. Under 10 years, 60 months, or a last reading over 5 years old:
  an explicit reason, no trend. A candidate's scenario moves its depth by its piezometers'
  slopes, weighted as the depth weights their levels, at 10 and 20 years, never past 20.
  Readings a basin file marks as pumping, doubtful or wrong leave the levels and the trend,
  with the national copy of the same reading (Júcar: same month within 5 cm; Guadiana:
  same month). The horizon counts from the depth estimate, itself a recent median.
- Rejected: a forecast model (rain, pumping drivers), Sen's slope without seasonality,
  an i.i.d. bootstrap (it ignores autocorrelation), filling gaps between months.

Copyright (c) 2026 Almoon-D. All rights reserved.
