// Copyright (c) 2026 Almoon-D. All rights reserved.
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import type { AreaComparison, ParcelAnswer } from "../api.ts";
import {
  evidence,
  groundKeys,
  mapWords,
  reason,
  spotColour,
  spotHeight,
  zoneColours,
  zoneHeight,
  zoneLegend,
} from "./zones.ts";

const ANSWER = JSON.parse(
  readFileSync(new URL("../../e2e/fixtures/parcel-daimiel.json", import.meta.url), "utf-8"),
) as ParcelAnswer;
const COMPARISON = ANSWER.job.analysis?.comparison as AreaComparison;
const { water, ground } = COMPARISON;

describe("zones", () => {
  // A line, then two grounds of two shades each.
  const legend = [
    { min: null, max: 0, colour: "line" },
    { min: 0, max: 0.5, colour: "low" },
    { min: 0.5, max: 1, colour: "high" },
    { min: 1, max: 1.5, colour: "other-low" },
    { min: 1.5, max: null, colour: "other-high" },
  ];
  const lower = {
    rank: 1,
    area_m2: 1,
    ground_group: 1,
    ground: ["GRAVAS"],
    above_low_m: 0,
    above_high_m: 4,
    ground_relief_m: 10,
  };
  const upper = { ...lower, rank: 2, above_low_m: 4, above_high_m: 12 };
  const flat = { ...lower, rank: 3, ground_group: 2, ground: [], above_low_m: null, above_high_m: null, ground_relief_m: null };
  const zones = [lower, upper, flat];

  it("gives a zone the shades between its heights, never those of another ground", () => {
    expect(zoneColours(lower, legend)).toBe("low");
    expect(zoneColours(upper, legend)).toBe("linear-gradient(to right, low, high)");
    expect(zoneColours(flat, legend)).toBe("other-high");
    expect(zoneColours(lower, [])).toBeNull();
    expect(zoneLegend([])).toEqual([]);
  });

  it("gives a spot the colour it has on the map", () => {
    const spot = { zone: 2, zones: 3, ground: null, above_m: 4.5 };
    expect(spotColour(spot, zones, legend)).toBe("low");
    expect(spotColour({ ...spot, above_m: 11 }, zones, legend)).toBe("high");
    expect(spotColour({ ...spot, zone: 3, above_m: null }, zones, legend)).toBe("other-high");
    expect(spotColour({ ...spot, zone: null }, zones, legend)).toBeNull();
  });

  it("names each ground once in the key, with its rise", () => {
    expect(groundKeys(zones, legend)).toEqual([
      { group: 1, name: "Gravas", colours: "linear-gradient(to right, low, high)", relief: 10 },
      { group: 2, name: null, colours: "other-high", relief: null },
    ]);
  });

  it("says why the first zone comes first", () => {
    expect(reason(COMPARISON)).toBe("Su terreno es el que mejor deja pasar el agua: Areniscas");
    expect(reason({ ...COMPARISON, ground: { ...ground, state: "alike" } })).toContain("la parte más baja");
    expect(reason({ ...COMPARISON, zones: [] })).toBeNull();
  });

  it("writes the map's capitals as a sentence and leaves the rest", () => {
    expect(mapWords("ARCILLAS; ARENISCAS Y YESOS")).toBe("Arcillas; areniscas y yesos");
    expect(mapWords("Gravas (TERRAZA)")).toBe("Gravas (TERRAZA)");
  });

  it("gives metres of water only where they were measured", () => {
    const zone = { rank: 2, area_m2: 1, ground_group: 1, ground: [], above_low_m: 10, above_high_m: 20, ground_relief_m: 20 };
    expect(zoneHeight(zone, { ...water, measured_here: true })).toContain("unos 9 a 19 m más honda");
    expect(zoneHeight(zone, { ...water, measured_here: false })).toBe(
      "Entre 10 y 20 m por encima de lo más bajo de ese terreno.",
    );
    expect(zoneHeight({ ...zone, above_low_m: null, above_high_m: null }, water)).toBeNull();
  });

  it("compares a spot with the lowest part of its ground", () => {
    const spot = { zone: 2, zones: 4, ground: "Margas", above_m: 10 };
    expect(spotHeight(spot, { ...water, measured_here: true })).toContain("unos 9 m más honda");
    expect(spotHeight(spot, null)).toBe("10 m por encima de lo más bajo: el agua suele estar más honda.");
    expect(spotHeight({ ...spot, above_m: 0.2 }, water)).toContain("En lo más bajo");
    expect(spotHeight({ ...spot, above_m: null }, water)).toBeNull();
  });

  it("says what was tested and what was not", () => {
    const [rock, tested, found, height, ...more] = evidence({ ...COMPARISON, water: { ...water, measured_here: true } });
    expect(rock).toContain("con distinta facilidad");
    expect(tested).toContain("a menos de 2 km");
    expect(tested).toContain("no está demostrado");
    expect(found).toContain("fue el del terreno que pondríamos primero");
    expect(height).toContain("89 % de las parejas");
    expect(more).toEqual([]);
    expect(evidence({ ...COMPARISON, water: { ...water, measured_here: false } })).toHaveLength(5);
    const flat = { ...water, state: "flat" as const, agreement: null, relief_m: 2 };
    expect(evidence({ ...COMPARISON, water: flat })[3]).toContain("como mucho 2 m");
    // A map made before the order was tested says only what it knows.
    expect(evidence({ ...COMPARISON, ground: { ...ground, tested: null } })).toHaveLength(evidence(COMPARISON).length - 1);
    expect(evidence({ ...COMPARISON, ground: { ...ground, found: null } })).toHaveLength(evidence(COMPARISON).length - 1);
    for (const state of ["alike", "unknown", "unavailable"] as const) {
      expect(evidence({ ...COMPARISON, ground: { ...ground, state } })[0]).toContain("mapa geológico 1:50.000");
    }
  });
});
