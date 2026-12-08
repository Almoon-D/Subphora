# JRC Global Surface Water

Host `jeodpp.jrc.ec.europa.eu` (the JRC's open-data file server). Catalogue id `jrc-gsw`.
Findings observed on 2026-12-08.

## Access

- The aggregated layers of the Global Surface Water Explorer (Pekel et al. 2016, Nature
  540: 418-422, doi:10.1038/nature20584) are files under
  `https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GSWE/Aggregated/LATEST/<layer>/tiles/`
  (`occurrence`, `change`, `extent`, `recurrence`, `seasonality`, `transitions`);
  `VER1-0` to `VER4-0` hold the older releases. No account, no key; an Apache directory
  listing. `(GET .../GSWE/Aggregated/, 2026-12-08)`
- The occurrence is 504 GeoTIFF tiles of 40,000 × 40,000 pixels (10° × 10°), named by
  their pixel offsets from 80° N, 180° W: `occurrence-<row>-<column>.tif`, ten digits each
  (`occurrence-0000160000-0000680000.tif` holds 30-40° N, 10° W-0°: the south of the
  mainland). `(GET .../occurrence/tiles/, 2026-12-08)`
- Each tile: EPSG:4326, 0.00025° pixels (about 22 × 28 m in Spain), `uint8`, one band,
  tiled 256 × 256, LZW, no overviews, no nodata tag; the server answers `Accept-Ranges:
  bytes` (15.5 MB for a northern tile). GDAL's `/vsicurl/` reads only the blocks under a
  window: a 0.06° window took 2.7 s from the cloud. `(HEAD, GDAL range reads, 2026-12-08)`
- Values: the percentage (0-100) of the valid observations 1984-2021 in which the pixel
  held water; 0 is never water. The users' guide gives 255 as no data; no 255 was met in
  the windows read. Laguna de Fuente de Piedra (37.08-37.14 N, 4.74-4.80 W): 0-67 %, a
  seasonal lake; the Antequera plain at 37.045 N, 4.650 W: 0 in a 0.02° square.
  `(GDAL window reads, 2026-12-08)`
- Google's tile service of the explorer
  (`storage.googleapis.com/global-surface-water/tiles2021/occurrence/{z}/{x}/{y}.png`)
  answers coloured PNGs (no values): not used.

## Terms

- `GSWE/copyright.txt`: "(c) European Union, 1995-2021 … licensed under the Creative
  Commons Attribution 4.0 International (CC BY 4.0) licence. Reuse is allowed provided
  appropriate credit is given and any changes are indicated" (the Commission's reuse
  policy, Decision 2011/833/EU). The explorer's download page asks publications and
  products to cite the dataset and the Nature paper, and maps to credit "Source: EC
  JRC/Google". Storing and offline use: allowed (CC BY 4.0). `(GET copyright.txt,
  2026-12-08)`

## Use

The detailed map's context layer "Agua superficial (JRC)" (decision 0047): the occurrence
read over the area's window from the tile holding its centre, each 5 m cell taking the
pixel it lies in. Context only, never an input of the index.

Copyright (c) 2026 Almoon-D. All rights reserved.
