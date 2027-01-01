# Commercial use: whom to ask before selling

The owner tests Subphora on his own land first and sells nothing until then (decision 0015).
This list is for that later moment: every organisation whose terms a paid product would
need, what the term says, where it is written and what to ask. A session that finds a new
one adds a row; evidence and dates live in the knowledge file named.

## To contact

| Organisation | What a paid product needs | Term and source | Knowledge |
|---|---|---|---|
| IGME (CN IGME-CSIC) | Consent to use the MAGNA 1:50,000 WMS, and its faults and bedding dips read by REST for the detailed map (session 06), inside a paid service | MAGNA WMS `AccessConstraints`: "No está permitido implementar un servicio de valor añadido no gratuito sin establecer contacto con el IGME" | `docs/knowledge/igme.md` |
| IGME (CN IGME-CSIC) | Confirmation that a paid service may read its EPOS API at scale (borehole logs since 0.31.0, water levels since 0.33.0) and its IRYDA sheets (since 0.35.0); analyses per water point | The data are free to reuse citing IGME (general licence, 2022); the API states no limit or service level, and the analyses are only in the BDAguas web application | `docs/knowledge/igme.md` |
| Dirección General del Catastro | Confirmation that showing cadastral maps and parcel outlines to paying customers, and storing a parcel's outline on their device in an offline pack, fits the licence (own use or transformed value-added products; no untransformed redistribution; not called "cartografía catastral"; no tiled requests, no massive downloads) | Licencia de acceso y uso INSPIRE, `https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf` | `docs/knowledge/catastro.md` |
| Each landowner (not Catastro) | Offering customers their parcels pre-grouped by owner needs the owner's identity, which is protected cadastral data: only with each owner's express, specific written consent (or the owner signing in and listing their own) | TRLCI (RDLeg 1/2004) arts. 51-53; decision 0050 | `docs/knowledge/catastro.md` |
| Junta de Andalucía (REDIAM) | Confirmation that "free and gratuitous use citing the authors" covers a paid product | REDIAM WMS `AccessConstraints` | `docs/knowledge/junta-andalucia.md` |
| Confederación Hidrográfica del Guadalquivir | Its public map services (IDE-CHG) were not reachable; ask for the current endpoints and terms | `idechg.chguadalquivir.es` redirects to an error page | `docs/knowledge/water-authorities.md` |
| MITECO, Dirección General del Agua | Automated access to the national piezometry database for a paid service (today it is a hand download behind a human-only form) | Download form with an ALTCHA challenge | `docs/knowledge/water-authorities.md` |
| MITECO, Dirección General del Agua | The licence of the national piezometry database itself (session 07 imports it and shows depths derived from it); the download page and file state none | Download page and `basedatospiezometria.zip` | `docs/knowledge/water-authorities.md` |
| MITECO and CEDEX | The licence of the monthly grids of the water-resources model (since 0.37.0 the app holds which rain each piezometer follows, measured with them; since 0.40.0 also their 30-year mean, dry year and good years per cell, in the repository) | None stated on the download page; MITECO's legal notice allows reuse citing the source, its map services are CC BY 4.0 | `docs/knowledge/miteco-basins.md` |
| CH Guadiana, CH Ebro, CH Júcar; Govern de les Illes Balears | The licence of their level spreadsheets, downloads and service, not stated on their pages (Guadiana's and Júcar's are imported since 0.10.0) | Their piezometry pages and service | `docs/knowledge/water-authorities.md` |
| CH Guadiana | The licence of its register of wells with a water right (WFS `usos:captaciones`), not stated in the service; the same server's WMS states no constraint | WFS capabilities | `docs/knowledge/water-authorities.md` |
| Element 84 (Earth Search STAC) | Confirmation that a paid service may search its API at scale (the build reads Sentinel-2 through it); the data are free and open, the service is a third party's, without a stated limit or SLA. The alternative is CDSE with an account | The API's landing page and collection state no terms of use beyond the Sentinel legal notice | `docs/knowledge/copernicus.md` |
| GRAFCAN (Gobierno de Canarias) | Permission to show its geological map in a paid product (not used today: GEODE is as detailed on the islands) | WMS `AccessConstraints`: "Prohibido el uso comercial y la descarga masiva de información" | `docs/knowledge/regional-layers.md` |
| Gobierno de Cantabria | Its 1:25,000 geological map (made with IGME), if a later session adds it: downloads are licensed for non-commercial use only | WMS `AccessConstraints`: "Licencia de Uso No Comercial" | `docs/knowledge/regional-layers.md` |
| Govern de les Illes Balears | Its groundwater, geology and public-water-domain services are CC BY-SA: a product that redistributes derived data must share it alike | WMS `AccessConstraints`: "Attribution-ShareAlike (by-sa)" | `docs/knowledge/regional-layers.md` |
| CH Segura, CH Tajo, CH Miño-Sil, Augas de Galicia, the seven Canary island water councils | Their data services and terms (none reachable or found from the cloud) | — | `docs/knowledge/water-authorities.md` |

## Cost, not permission

| Organisation | Why it matters when selling | Source | Knowledge |
|---|---|---|---|

## Open licences: attribution only

IGN/CNIG (PNOA, base maps, MDT, CartoCiudad, the Nomenclátor, the first-edition MTN50 and the historical orthophotos: CC BY 4.0; the cartographic drafts: access with "© Instituto Geográfico Nacional de España", no licence stated), FEGA (SIGPAC: CC BY 4.0), MITECO
("sin limitaciones al acceso público", reuse citing the source), SoilGrids (CC BY 4.0, all six properties since session 18), JRC Global Surface Water (CC BY 4.0),
Copernicus (free and open, with attribution), AEMET (use authorised citing AEMET), IDENA
Navarra (CC BY 4.0), CH Duero and CH Guadiana WMS (no constraint), URA WMS (none stated),
ICGC (public, full access; its legal notice allows any reuse, commercial included, citing the source and the date of last update), IGN administrative units (CC BY 4.0), Comunidad de Madrid and
the Generalitat Valenciana's ICV (CC BY 4.0). Each
keeps its attribution text from `config/defaults/sources.yaml`.

## Beyond data licences (for the decision that allows selling)

- Many customers instead of a few users: accounts, separation of each customer's private
  data, data-protection duties (MASTER_PLAN §4.9 is single-owner today).
- The legal guidance shown to customers stays "guidance, not legal advice" (hard rule 2).

Copyright (c) 2026 Almoon-D. All rights reserved.
