// Copyright (c) 2026 Almoon-D. All rights reserved.
// The views of an area's map (decision 0070): two on one scale for every farm, the depth to
// the water and how often boreholes found any, and one of this farm alone. Where a value
// falls on a scale, and the places around where the water, or its absence, was seen.
import type { Feature, FeatureCollection } from "geojson";
import type { AreaAnalysis, KnownPlace, KnownWater, ParcelLayer, ScaleStop } from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";

/** How near a tap must be to a place's mark, in screen pixels: a finger's width. */
export const KNOWN_TAP_RADIUS_PX = 22;

/** The units of the views, in the order the switch lists them. */
const VIEWS = ["depth", "chance", "zone"] as const;
type View = (typeof VIEWS)[number];

const isView = (unit: string): unit is View => (VIEWS as readonly string[]).includes(unit);

/** The views this area's map drew. */
export function viewsOf(layers: readonly ParcelLayer[]): (ParcelLayer & { unit: View })[] {
  return VIEWS.flatMap((view) => layers.filter((l): l is ParcelLayer & { unit: View } => isView(l.unit) && l.unit === view));
}

/** Where a value falls along a scale drawn with its stops evenly spaced, from 0 to 1. */
export function alongScale(stops: readonly ScaleStop[], value: number): number {
  const last = stops.length - 1;
  const after = stops.findIndex((stop) => stop.at >= value);
  const upper = stops[after];
  const lower = stops[after - 1];
  if (upper === undefined) {
    return 1;
  }
  return lower === undefined ? 0 : (after - 1 + (value - lower.at) / (upper.at - lower.at)) / last;
}

/** The part of a scale this area holds, in the units of its stops: null without any. */
export function heldRange(unit: string, analysis: AreaAnalysis): { low: number; high: number } | null {
  if (unit === "depth" && analysis.depth_range) {
    return { low: analysis.depth_range.low_m, high: analysis.depth_range.high_m };
  }
  const shares = unit === "chance" ? (analysis.chance?.parts ?? []).map((part) => part.chance.share) : [];
  return shares.length === 0 ? null : { low: Math.min(...shares), high: Math.max(...shares) };
}

/** A stop as the scale writes it: whole metres, or boreholes of each hundred. */
export function stopText(unit: string, stop: ScaleStop, last: boolean): string {
  if (unit === "chance") {
    return formatNumber(stop.at * 100);
  }
  return last ? t("views.orMore", { value: formatNumber(stop.at) }) : formatNumber(stop.at);
}

/** What this area holds, in words, with what the scale measures. */
export function heldText(unit: string, held: { low: number; high: number }): string {
  const scale = unit === "chance" ? 100 : 1;
  const low = formatNumber(held.low * scale);
  const high = formatNumber(held.high * scale);
  const value = low === high ? low : t("views.between", { low, high });
  return t(unit === "chance" ? "views.held.chance" : "views.held.depth", { value });
}

/** The places as GeoJSON points; a dry one is drawn in its own way. */
/** Which of the marks a place takes: water seen, looked for in vain, or only a right to it. */
export function knownMark(place: KnownPlace): "wet" | "dry" | "right" {
  if (place.water === null) {
    return "right";
  }
  return place.water ? "wet" : "dry";
}

export function knownFeatures(known: KnownWater): FeatureCollection {
  const features: Feature[] = known.places.map((place) => ({
    type: "Feature",
    properties: { mark: knownMark(place) },
    geometry: { type: "Point", coordinates: [place.longitude, place.latitude] },
  }));
  return { type: "FeatureCollection", features };
}

/** How far a place is from the land, in words. */
export function knownDistance(place: KnownPlace): string {
  return place.distance_m === 0
    ? t("known.inside")
    : t("known.away", { km: formatNumber(place.distance_m / 1000, 1) });
}

/** What was seen at a place, in one line each. */
export function knownFacts(place: KnownPlace): string[] {
  const facts = [
    place.level_m === null ? null : t("known.level", { level: formatNumber(Math.max(place.level_m, 0)) }),
    place.flow_l_s === null ? null : t("known.flow", { flow: formatNumber(place.flow_l_s, 1) }),
    place.depth_m === null ? null : t("known.depth", { depth: formatNumber(place.depth_m) }),
    place.year === null ? null : t("known.year", { year: String(place.year) }),
  ];
  return facts.filter((fact) => fact !== null);
}
