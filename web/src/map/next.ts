// Copyright (c) 2026 Almoon-D. All rights reserved.
// What to do next, which the sheet over the map always says first (decision 0062): find the
// land, tap its parcel, ask where to drill, wait, read the answer.
import type { AoiGeometry, AoiOrigin, AreaOfInterest, Position } from "../api.ts";
import { analysisOf, onAnalysis, type ParcelView } from "../parcel/parcel.ts";

// These find a town or a street, not the land to look at: the next step is to tap it.
const WAY_THERE: readonly AoiOrigin[] = ["municipality", "place", "street"];

/** The last tap, while its area is the one selected. */
export interface Spot {
  longitude: number;
  latitude: number;
  /** Whether parcels could be told apart at the tap's zoom. */
  near: boolean;
  /** The parcel there: being looked for; none (a road, a town); not known, because SIGPAC
   * was out of reach; absent when nobody asked, because the land chosen has its map. */
  parcel?: "looking" | "none" | "unreached";
}

/** Whether a point falls inside the area's outline, holes excluded (even-odd rule). */
export function onArea(geometry: AoiGeometry, longitude: number, latitude: number): boolean {
  if (geometry.type === "Point") {
    return false;
  }
  let inside = false;
  for (const ring of geometry.coordinates.flat()) {
    ring.forEach(([x, y], index) => {
      const [previousX, previousY] = ring.at(index - 1) ?? [x, y];
      if (y > latitude !== previousY > latitude && longitude < ((previousX - x) * (latitude - y)) / (previousY - y) + x) {
        inside = !inside;
      }
    });
  }
  return inside;
}

/** The area when it is land to study, and not the town or street on the way there. */
export function landOf(area: AreaOfInterest | null): AreaOfInterest | null {
  return area && !WAY_THERE.includes(area.origin) ? area : null;
}

export type NextStep =
  /** Nothing chosen: come closer, or tap. */
  | { step: "approach" }
  | { step: "tap" }
  /** The parcel under the tap is being looked for. */
  | { step: "looking" }
  /** A tap outside the land chosen: offer its parcel or, where there is none, the point. */
  | { step: "offer"; spot: Spot; what: "parcel" | "point"; unreached: boolean }
  /** An area is chosen and its detailed map not asked for. */
  | { step: "start" }
  | { step: "running" }
  | { step: "failed" }
  /** The detailed map is drawn; `tapped` when the last tap fell on it. */
  | { step: "done"; tapped: boolean };

export function nextStep(
  area: AreaOfInterest | null,
  view: ParcelView | undefined,
  spot: Spot | null,
  near: boolean,
): NextStep {
  const analysis = analysisOf(view);
  const failed = view?.state === "failed" || (view?.state === "answered" && view.answer.job.state === "failed");
  if (view && !analysis && !failed) {
    // A tap made while waiting does not hide that the map is on its way.
    return { step: "running" };
  }
  const land = landOf(area);
  const onLand = land !== null && spot !== null && onArea(land.geometry, spot.longitude, spot.latitude);
  if (spot && !onLand && !onAnalysis(analysis, spot.longitude, spot.latitude)) {
    // With land chosen, its size on the screen is guide enough to tell the next one.
    if (!spot.near && !land) {
      return { step: "approach" };
    }
    if (spot.parcel === "looking") {
      return { step: "looking" };
    }
    return { step: "offer", spot, what: spot.parcel ? "point" : "parcel", unreached: spot.parcel === "unreached" };
  }
  if (analysis) {
    return { step: "done", tapped: spot !== null };
  }
  if (failed) {
    return { step: "failed" };
  }
  if (land) {
    return { step: "start" };
  }
  return { step: near ? "tap" : "approach" };
}

/** Where "what lies below" is asked for: the last tap once parcels can be told apart, else
 * the chosen land's centre; null when no place is chosen. */
export function placeBelow(area: AreaOfInterest | null, spot: Spot | null): Position | null {
  if (spot) {
    return spot.near ? [spot.longitude, spot.latitude] : null;
  }
  return landOf(area)?.centre ?? null;
}
