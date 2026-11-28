// Copyright (c) 2026 Almoon-D. All rights reserved.
// The recent-rainfall layer in the browser: AEMET's stations as points coloured by the last
// hydrological year's total against the normal, and the station a tap falls on. Context
// only: nothing here enters the model, and nothing is interpolated between stations.
import type { Feature, FeatureCollection } from "geojson";

import type { LegendClass, RainfallMap, StationRainfall } from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";

/** The colour of a station not compared with a normal (drawn as a ring). */
export const UNCOMPARED_COLOUR = "#808080";
// Web Mercator: metres per screen pixel at zoom 0 on the equator, for 512-pixel tiles.
const METRES_PER_PIXEL_Z0 = 78271.51696402048;
const EARTH_RADIUS_M = 6371008.8;
const DEGREE = Math.PI / 180;

/** The class colour of a percentage of the normal: from min (inclusive) to max. */
export function classColour(percent: number, classes: readonly LegendClass[]): string {
  const found = classes.find((c) => (c.min === null || percent >= c.min) && (c.max === null || percent < c.max));
  return found?.colour ?? UNCOMPARED_COLOUR;
}

/** The stations as GeoJSON points, each with its colour and whether it was compared. */
export function rainfallFeatures(rainfall: RainfallMap | null): FeatureCollection {
  const stations = rainfall?.layer?.stations ?? [];
  const features: Feature[] = stations.map((s) => ({
    type: "Feature",
    properties: {
      station: s.station,
      compared: s.percent_of_normal !== null,
      colour: s.percent_of_normal === null ? UNCOMPARED_COLOUR : classColour(s.percent_of_normal, rainfall?.classes ?? []),
    },
    geometry: { type: "Point", coordinates: [s.longitude, s.latitude] },
  }));
  return { type: "FeatureCollection", features };
}

function distanceM(lon1: number, lat1: number, lon2: number, lat2: number): number {
  const dLat = (lat2 - lat1) * DEGREE;
  const dLon = (lon2 - lon1) * DEGREE;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * DEGREE) * Math.cos(lat2 * DEGREE) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_M * Math.asin(Math.sqrt(a));
}

/** The station nearest a tap, if it lies within the layer's tap radius on screen. */
export function stationAt(rainfall: RainfallMap | null, lon: number, lat: number, zoom: number): StationRainfall | null {
  const stations = rainfall?.layer?.stations ?? [];
  if (!rainfall || stations.length === 0) {
    return null;
  }
  const metresPerPixel = (METRES_PER_PIXEL_Z0 * Math.cos(lat * DEGREE)) / 2 ** zoom;
  const reach = rainfall.tap_radius_px * metresPerPixel;
  let best: StationRainfall | null = null;
  let bestDistance = Infinity;
  for (const station of stations) {
    const distance = distanceM(lon, lat, station.longitude, station.latitude);
    if (distance <= reach && distance < bestDistance) {
      best = station;
      bestDistance = distance;
    }
  }
  return best;
}

/** "2025-10" → "oct. 2025". */
export function monthText(month: string): string {
  const [year, number] = month.split("-");
  const date = new Date(Date.UTC(Number(year), Number(number) - 1, 1));
  return new Intl.DateTimeFormat("es", { month: "short", year: "numeric", timeZone: "UTC" }).format(date);
}

/** "612 mm", or "sin dato" for a month AEMET did not publish. */
export function millimetres(value: number | null): string {
  return value === null ? t("rainfall.noValue") : `${formatNumber(value, 1)} mm`;
}

/** "< 50 %", "90 – 110 %" or "≥ 150 %". */
export function percentClassText(item: LegendClass): string {
  if (item.min === null && item.max !== null) {
    return `< ${formatNumber(item.max)} %`;
  }
  if (item.max === null && item.min !== null) {
    return `≥ ${formatNumber(item.min)} %`;
  }
  return `${formatNumber(item.min ?? 0)} – ${formatNumber(item.max ?? 0)} %`;
}

/** How many stations of the layer are in each state. */
export function stationCounts(rainfall: RainfallMap | null): Record<StationRainfall["state"], number> {
  const counts = { compared: 0, incomplete_year: 0, no_normal: 0 };
  for (const station of rainfall?.layer?.stations ?? []) {
    counts[station.state] += 1;
  }
  return counts;
}
