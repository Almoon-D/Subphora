// Copyright (c) 2026 Almoon-D. All rights reserved.
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import type { AreaAnalysis, KnownPlace, ParcelAnswer, ParcelLayer } from "../api.ts";
import { alongScale, heldRange, heldText, knownDistance, knownFacts, knownFeatures, stopText, viewsOf } from "./views.ts";

const DONE = JSON.parse(
  readFileSync(new URL("../../e2e/fixtures/parcel-daimiel.json", import.meta.url), "utf-8"),
) as ParcelAnswer;
const ANALYSIS = DONE.job.analysis as AreaAnalysis;

const STOPS = [0, 10, 40].map((at) => ({ at, colour: "#000000" }));

const PLACE: KnownPlace = {
  kind: "borehole",
  longitude: -3.6,
  latitude: 39,
  distance_m: 0,
  position_m: 300,
  water: true,
  year: 1966,
  level_m: 7.2,
  flow_l_s: 15.5,
  depth_m: 25,
};

describe("the views of an area's map", () => {
  it("are listed in one order, whatever order the layers come in", () => {
    expect(viewsOf([...DONE.layers].reverse()).map((view) => view.unit)).toEqual(["depth", "chance", "zone"]);
    expect(viewsOf(DONE.layers.filter((l: ParcelLayer) => l.unit === "index"))).toEqual([]);
  });

  it("place a value along a scale whose stops are evenly spaced", () => {
    expect(alongScale(STOPS, 0)).toBe(0);
    expect(alongScale(STOPS, 5)).toBe(0.25);
    expect(alongScale(STOPS, 10)).toBe(0.5);
    expect(alongScale(STOPS, 25)).toBe(0.75);
    // Beyond the last stop, its end.
    expect(alongScale(STOPS, 300)).toBe(1);
  });

  it("say what part of the scale the area holds", () => {
    const depth = { ...ANALYSIS, depth_range: { low_m: 12.1, high_m: 34.7, margin_m: 16, known_share: 1 } };
    expect(heldRange("depth", depth)).toEqual({ low: 12.1, high: 34.7 });
    expect(heldText("depth", { low: 12.1, high: 34.7 })).toBe("Aquí, el agua a unos 12 a 35 m");
    expect(heldText("depth", { low: 12.1, high: 12.3 })).toBe("Aquí, el agua a unos 12 m");
    expect(heldText("chance", { low: 0.77, high: 0.86 })).toBe("De cada 100 sondeos, 77 a 86 dieron agua");
    // Nothing to tell: no depth here, no ground told, or a map made before the views.
    expect(heldRange("depth", { ...ANALYSIS, depth_range: null })).toBeNull();
    expect(heldRange("chance", { ...ANALYSIS, chance: null })).toBeNull();
    expect(heldRange("zone", ANALYSIS)).toBeNull();
  });

  it("write a stop as the scale reads it", () => {
    expect(stopText("depth", { at: 150, colour: "" }, true)).toBe("150+");
    expect(stopText("depth", { at: 10, colour: "" }, false)).toBe("10");
    expect(stopText("chance", { at: 1, colour: "" }, true)).toBe("100");
  });
});

describe("the places where water is known", () => {
  it("tell what was seen, and nothing the source does not say", () => {
    expect(knownFacts(PLACE)).toEqual([
      "El agua estaba a 7 m.",
      "Al bombear dio 15,5 litros por segundo.",
      "25 m de hondo.",
      "Último dato: 1966.",
    ]);
    expect(knownFacts({ ...PLACE, level_m: null, flow_l_s: null, depth_m: null, year: null })).toEqual([]);
    // Water that stood above the ground is not at a depth below zero.
    expect(knownFacts({ ...PLACE, level_m: -2 })[0]).toBe("El agua estaba a 0 m.");
  });

  it("say how far they are, and whether they were wet", () => {
    expect(knownDistance(PLACE)).toBe("dentro de la finca");
    expect(knownDistance({ ...PLACE, distance_m: 2340 })).toBe("a 2,3 km");
    const { features } = knownFeatures({ within_m: 5000, places: [PLACE, { ...PLACE, water: false }, { ...PLACE, water: null }] });
    expect(features.map((f) => f.properties)).toEqual([{ mark: "wet" }, { mark: "dry" }, { mark: "right" }]);
  });
});
