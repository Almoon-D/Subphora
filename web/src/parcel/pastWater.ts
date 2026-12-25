// Copyright (c) 2026 Almoon-D. All rights reserved.
// Evidence of past water on the detailed map (decision 0048): the places of IGN's
// Nomenclátor named for water, as points, and the place a tap falls on. Context only:
// a name recalls water found once, never water there today.
import type { Feature, FeatureCollection } from "geojson";
import type { PastWater } from "../api.ts";

// Web Mercator: metres per screen pixel at zoom 0 on the equator, for 512-pixel tiles.
const METRES_PER_PIXEL_Z0 = 78271.51696402048;
const EARTH_RADIUS_M = 6371008.8;
const DEGREE = Math.PI / 180;

/** The places as GeoJSON points. */
export function pastWaterFeatures(pastWater: PastWater | null): FeatureCollection {
  const features: Feature[] = (pastWater?.points ?? []).map((p) => ({
    type: "Feature",
    properties: { id: p.id, word: p.word },
    geometry: { type: "Point", coordinates: [p.longitude, p.latitude] },
  }));
  return { type: "FeatureCollection", features };
}

function distanceM(lon1: number, lat1: number, lon2: number, lat2: number): number {
  const dLat = (lat2 - lat1) * DEGREE;
  const dLon = (lon2 - lon1) * DEGREE;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * DEGREE) * Math.cos(lat2 * DEGREE) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_M * Math.asin(Math.sqrt(a));
}

/** The place nearest a tap, if it lies within ``radiusPx`` screen pixels of it. */
export function placeAt<Place extends { longitude: number; latitude: number }>(
  places: readonly Place[],
  lon: number,
  lat: number,
  zoom: number,
  radiusPx: number,
): Place | null {
  const reach = ((METRES_PER_PIXEL_Z0 * Math.cos(lat * DEGREE)) / 2 ** zoom) * radiusPx;
  let best: Place | null = null;
  let bestDistance = Infinity;
  for (const point of places) {
    const distance = distanceM(lon, lat, point.longitude, point.latitude);
    if (distance <= reach && distance < bestDistance) {
      best = point;
      bestDistance = distance;
    }
  }
  return best;
}

/** How many places hold each word, most first. */
export function wordCounts(pastWater: PastWater | null): [string, number][] {
  const counts = new Map<string, number>();
  for (const point of pastWater?.points ?? []) {
    counts.set(point.word, (counts.get(point.word) ?? 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}
