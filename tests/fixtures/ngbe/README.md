# Nomenclátor (NGBE) fixtures

A real answer of IGN's Nomenclátor Geográfico Básico de España (CC BY 4.0 ign.es), read on
2026-12-08 from the INSPIRE WFS `https://www.ign.es/wfs-inspire/ngbe` with one
`GetFeature` (`typeNames=gn:NamedPlace`, `srsName=EPSG:4326`, `count=5000`, GML 3.2) and a
FES filter: any name holding fuente, pozo, noria, charca, laguna, aljibe, manantial or
nacimiento (case ignored), inside the box 36.90-37.15 N, 4.80-4.55 W around the Laguna de
Fuente de Piedra (public places). Third-party data: exempt from the copyright notice.

| File | Content | Trimmed |
|---|---|---|
| `fuente-de-piedra.xml` | 15 places: springs, a lagoon, farms, roads and a town named after a spring, and visitor centres with several names | not trimmed |
