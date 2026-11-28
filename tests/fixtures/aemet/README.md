# AEMET OpenData fixtures

Real answers of `https://opendata.aemet.es/opendata/api`, fetched on 2026-11-28 with the
owner's key (never recorded) and the `subphora` User-Agent. Third-party data (© AEMET,
reproduction authorised citing AEMET): exempt from the copyright notice. Trimmed only by
removing whole stations or fields, as noted.

| File | Request | Trimmed |
|---|---|---|
| `step_one.json` | first step of `/valores/climatologicos/normales/estacion/6325O` (its `datos` URL long expired) | no |
| `inventory.json` | second step of `/valores/climatologicos/inventarioestaciones/todasestaciones` | 4 of 926 stations kept (Lluc, Telde, Madrid Retiro, Almería airport) |
| `normals_3195.json`, `normals_6325O.json` | second step of `/valores/climatologicos/normales/estacion/{3195,6325O}` | only `indicativo`, `mes` and the `p_mes_*` fields kept |
| `monthly_3195.json`, `monthly_6325O.json` | second step of `/valores/climatologicos/mensualesanuales/datos/anioini/2025/aniofin/2026/estacion/{3195,6325O}` | only `indicativo`, `fecha`, `p_mes` and `np_001` kept |
| `no_data.json` | `/valores/climatologicos/normales/estacion/ZZZZ9`: HTTP 200, `estado` 404 | no |
| `bad_key.json` | the same with the key `x.y`: HTTP 401 | no |
| `rate_limited.json` | the 25th call within a minute: HTTP 429 | no |
| `expired.json` | a `datos` URL fetched after it expired: HTTP 200, `estado` 404 | no |
