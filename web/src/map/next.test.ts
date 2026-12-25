// Copyright (c) 2026 Almoon-D. All rights reserved.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import type { AreaOfInterest, ParcelAnswer } from "../api.ts";
import type { ParcelView } from "../parcel/parcel.ts";
import { nextStep, placeBelow, onArea, type Spot } from "./next.ts";

const read = (name: string) => JSON.parse(readFileSync(`e2e/fixtures/${name}`, "utf-8")) as unknown;
const POINT = read("area-point-daimiel.json") as AreaOfInterest;
const PARCEL = read("area-sigpac-campos.json") as AreaOfInterest;
const TOWN = read("area-daimiel.json") as AreaOfInterest;
const DONE: ParcelView = { state: "answered", answer: read("parcel-daimiel.json") as ParcelAnswer };
const QUEUED: ParcelView = { state: "answered", answer: read("parcel-queued.json") as ParcelAnswer };
const ON_MAP: Spot = { longitude: -3.6115, latitude: 39.0675, near: true };
const ELSEWHERE: Spot = { longitude: -3.7, latitude: 39.0675, near: true };
// A square of side 4 with a hole from 1 to 3.
const SQUARE = {
  type: "MultiPolygon" as const,
  coordinates: [
    [
      [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]],
      [[1, 1], [3, 1], [3, 3], [1, 3], [1, 1]],
    ],
  ] as [number, number][][][],
};

describe("what to do next on the map", () => {
  it("asks to come closer, then to tap, until something is chosen", () => {
    expect(nextStep(null, undefined, null, false)).toEqual({ step: "approach" });
    expect(nextStep(null, undefined, null, true)).toEqual({ step: "tap" });
  });

  it("takes a town for the way there, not for the land to study", () => {
    expect(nextStep(TOWN, undefined, null, true)).toEqual({ step: "tap" });
    expect(nextStep(POINT, undefined, null, true)).toEqual({ step: "start" });
  });

  it("offers a tapped point, but not one tapped from too far to tell parcels apart", () => {
    expect(nextStep(TOWN, undefined, ELSEWHERE, true)).toEqual({ step: "offer", spot: ELSEWHERE, what: "parcel", unreached: false });
    expect(nextStep(null, undefined, { ...ELSEWHERE, near: false }, false)).toEqual({ step: "approach" });
  });

  it("waits for the parcel under a tap, and offers the point where there is none", () => {
    expect(nextStep(null, undefined, { ...ELSEWHERE, parcel: "looking" }, true)).toEqual({ step: "looking" });
    const nowhere: Spot = { ...ELSEWHERE, parcel: "none" };
    expect(nextStep(TOWN, undefined, nowhere, true)).toEqual({ step: "offer", spot: nowhere, what: "point", unreached: false });
    // A service that does not answer is not a place without a parcel.
    const silent: Spot = { ...ELSEWHERE, parcel: "unreached" };
    expect(nextStep(TOWN, undefined, silent, true)).toEqual({ step: "offer", spot: silent, what: "point", unreached: true });
  });

  it("keeps the parcel searched for when the tap falls on it", () => {
    const parcel: AreaOfInterest = { ...PARCEL, geometry: SQUARE };
    expect(nextStep(parcel, undefined, { longitude: 0.5, latitude: 0.5, near: true }, true)).toEqual({ step: "start" });
    expect(nextStep(parcel, undefined, ELSEWHERE, true)).toEqual({ step: "offer", spot: ELSEWHERE, what: "parcel", unreached: false });
  });

  it("tells inside from outside, and from a hole", () => {
    expect(onArea(SQUARE, 0.5, 0.5)).toBe(true);
    expect(onArea(SQUARE, 2, 2)).toBe(false);
    expect(onArea(SQUARE, 5, 2)).toBe(false);
    expect(onArea(POINT.geometry, -3.6115, 39.0675)).toBe(false);
  });

  it("follows the job, and says when it failed", () => {
    expect(nextStep(POINT, { state: "asking" }, null, true)).toEqual({ step: "running" });
    expect(nextStep(POINT, QUEUED, null, true)).toEqual({ step: "running" });
    expect(nextStep(POINT, QUEUED, ELSEWHERE, true)).toEqual({ step: "running" });
    expect(nextStep(POINT, { state: "failed", failure: "too_large" }, null, true)).toEqual({ step: "failed" });
  });

  it("answers a tap on the finished map, and offers one beyond it", () => {
    expect(nextStep(POINT, DONE, null, true)).toEqual({ step: "done", tapped: false });
    expect(nextStep(POINT, DONE, ON_MAP, true)).toEqual({ step: "done", tapped: true });
    expect(nextStep(POINT, DONE, ELSEWHERE, true)).toEqual({ step: "offer", spot: ELSEWHERE, what: "parcel", unreached: false });
  });
});

describe("placeBelow", () => {
  it("is the last tap, else the chosen land's centre, and nowhere from too far", () => {
    expect(placeBelow(POINT, null)).toEqual(POINT.centre);
    expect(placeBelow(POINT, ELSEWHERE)).toEqual([ELSEWHERE.longitude, ELSEWHERE.latitude]);
    expect(placeBelow(POINT, { ...ELSEWHERE, near: false })).toBeNull();
    expect(placeBelow(TOWN, null)).toBeNull();
    expect(placeBelow(null, null)).toBeNull();
  });
});
