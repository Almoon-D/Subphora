# SoilGrids fixtures

Real values of SoilGrids 2.0 (ISRIC, CC BY 4.0), read on 2026-12-08 from the WCS
`https://maps.isric.org/mapserv?map=/map/<property>.map` with one `GetCoverage` per
coverage, subset `X(260750,261000)`, `Y(4123750,4124000)` on SoilGrids' own grid
(Interrupted Goode Homolosine): the 250 m cell holding 37.045 N, 4.650 W, in the Antequera
plain (a public place). Third-party data: exempt from the copyright notice.

| File | Content | Trimmed |
|---|---|---|
| `antequera_cell.json` | the cell's integer of each of the 108 coverages (6 properties × 6 depths × Q0.05, Q0.5, Q0.95), as mapped (before the divisors of `config/defaults/soil.yaml`) | only the one cell kept |

The same values came back from the REST point query
`https://rest.isric.org/soilgrids/v2.0/properties/query` at that point on the same day.
