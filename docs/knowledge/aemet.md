# AEMET OpenData

Host `opendata.aemet.es`. Catalogue id: `aemet-opendata`. Used by `subphora national
rainfall` (decision 0045). Findings observed on 2026-11-24 and, with the owner's key, on
2026-11-28.

## Access

- API base `https://opendata.aemet.es/opendata/api/…`. It needs an API key (a JWT) in the
  `api_key` header: without a valid one it answers HTTP 401 with JSON
  `{"descripcion": "JWT strings must contain exactly 2 period characters. Found: 0", "estado": 401}`.
  `(GET /valores/climatologicos/inventarioestaciones/todasestaciones, 2026-11-24)`
- The key is free, requested by e-mail at `https://opendata.aemet.es/centrodedescargas/altaUsuario`;
  the owner keeps it in the environment variable `AEMET_API_KEY`, never in the repository
  (hard rule 4).
- Every call answers in two steps: HTTP 200 with `{"descripcion": "exito", "estado": 200,
  "datos": "https://opendata.aemet.es/opendata/sh/<id>", "metadatos": "…/sh/<id>"}`, then
  the data at the `datos` URL (same host, no key needed). `(GET /valores/climatologicos/normales/estacion/3195, 2026-11-28)`
- "Nothing for that request" is HTTP 200 with `{"descripcion": "No hay datos que
  satisfagan esos criterios", "estado": 404}`. `(GET …/normales/estacion/ZZZZ9, 2026-11-28)`
- A `datos` URL expires: fetched late, it answers HTTP 200 with `{"descripcion": "datos
  expirados", "estado": 404}` instead of the data; asking the first step again gives a new
  one. Seen once in a 19-station run spaced 2.6 s apart. `(GET /opendata/sh/…, 2026-11-28)`
- Answers are ISO-8859-15 (`Content-Type: application/json;charset=ISO-8859-15` for the
  first step, `text/plain;charset=ISO-8859-15` for the data). `(2026-11-28)`
- `subphora sources check` marks the service "not checked" (it sends no key); the rainfall
  command is its live check.

## Rate limit

- Each answer carries `Remaining-request-endpoint`, counting down per minute: 23 after the
  first call of a minute on `/normales` and `/inventarioestaciones`, 39 on
  `/mensualesanuales`. The second-step fetches count against it too (three `datos`
  fetches took it from 23 to 19 with the next first step). `(2026-11-28)`
- The 25th call within a minute answered HTTP 429 with `{"descripcion": "Se ha alcanzado
  uno de los límites de uso. Vuelva a intentarlo el próximo minuto.", "estado": 429}`, no
  `Retry-After`; it answered again within the next minute. `(burst on /normales, 2026-11-28)`
- The catalogue therefore spaces calls 2.6 s apart (about 23 a minute, both steps), and a
  429 waits `rate_limit_wait_s` (61 s). A station costs four requests (normal and monthly,
  two steps each): about 10 s, so all 926 stations take some 2.7 h cold; normals are kept
  a year in the cache, so a later run costs about half.

- On the full run of 926 stations (owner's PC, about 3 h) it answered HTTP 500 to a request
  every 50 to 150 stations; the same request answered when asked again. A server error
  therefore waits `server_error_wait_s` and is asked again up to `server_error_retries`
  times. `(2026-11-29)`

## Climate data used

- Inventory: `/valores/climatologicos/inventarioestaciones/todasestaciones`, 926 stations;
  each `indicativo`, `nombre`, `provincia`, `altitud` (m, text) and `latitud`/`longitud`
  as `DDMMSS` plus hemisphere (`402441N`, `034040W`). `(2026-11-28)`
- Monthly values: `/valores/climatologicos/mensualesanuales/datos/anioini/{first}/aniofin/{last}/estacion/{id}`
  (two calendar years for one hydrological year): one row per month, `fecha` `YYYY-M`
  (month 13 is the calendar year), `p_mes` total precipitation in mm as text. Months not
  yet closed come as rows with only `indicativo` and `fecha`. `(…/2025/aniofin/2026/estacion/3195, 2026-11-28)`
- Normals: `/valores/climatologicos/normales/estacion/{id}`: 13 rows (`mes` `01`…`13`)
  with, per variable, mean (`_md`), median, quintiles and `_n`, the years with data. The
  answer does not state the period. Madrid Retiro (3195): `p_mes_md` 416.8 mm, 30 years;
  Almería airport (6325O): 197.5 mm, 30 years. Most secondary stations answer normals
  with `p_mes_n` 0 or a few years. `(2026-11-28)`
- Almería (box −3, 36.6, −1.6, 37.5): 19 stations, for October 2025 to September 2026 one
  compared with its normal (Almería airport, 77 %), 5 with a full year but no normal of
  20 years, 13 with months missing (1 to 12). `(subphora national rainfall, 2026-11-28)`

## Terms

- Footer of `https://opendata.aemet.es/centrodedescargas/inicio`, `https://www.aemet.es/es/nota_legal`
  and the `copyright` field of every metadata answer: "© AEMET. Autorizado el uso de la
  información y su reproducción citando a AEMET como autora de la misma." Caching and
  reproducing the data with that attribution is allowed. `(2026-11-28)`
- AEMET publishes no recharge (decision 0041): recharge stays MITECO's SIMPA layer.

Copyright (c) 2026 Almoon-D. All rights reserved.
