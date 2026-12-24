// Copyright (c) 2026 Almoon-D. All rights reserved.
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import type { AreaComparison, ParcelAnswer } from "../api.ts";
import { evidence, mapWords, reason, spotHeight, zoneColour, zoneHeight, zoneLegend } from "./zones.ts";

const ANSWER = JSON.parse(
  readFileSync(new URL("../../e2e/fixtures/parcel-daimiel.json", import.meta.url), "utf-8"),
) as ParcelAnswer;
const COMPARISON = ANSWER.job.analysis?.comparison as AreaComparison;
const LEGEND = zoneLegend(ANSWER.layers);
const { water, ground } = COMPARISON;

describe("zones", () => {
  it("takes the ends of the scale for the first zone and the last", () => {
    expect(zoneColour(1, 2, LEGEND)).toBe(LEGEND.at(-1)?.colour);
    expect(zoneColour(2, 2, LEGEND)).toBe(LEGEND[0]?.colour);
    expect(new Set([1, 2, 3, 4, 5].map((rank) => zoneColour(rank, 5, LEGEND))).size).toBe(5);
    expect(zoneColour(1, 2, [])).toBeNull();
    expect(zoneLegend([])).toEqual([]);
  });

  it("says why the first zone comes first", () => {
    expect(reason(COMPARISON)).toBe("Su terreno suele dar mejor el agua: Areniscas");
    expect(reason({ ...COMPARISON, ground: { ...ground, state: "alike" } })).toContain("la parte más baja");
    expect(reason({ ...COMPARISON, zones: [] })).toBeNull();
  });

  it("writes the map's capitals as a sentence and leaves the rest", () => {
    expect(mapWords("ARCILLAS; ARENISCAS Y YESOS")).toBe("Arcillas; areniscas y yesos");
    expect(mapWords("Gravas (TERRAZA)")).toBe("Gravas (TERRAZA)");
  });

  it("gives metres of water only where they were measured", () => {
    const zone = { rank: 2, area_m2: 1, ground_group: 1, ground: [], above_low_m: 10, above_high_m: 20 };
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
    const [rock, height, ...more] = evidence({ ...COMPARISON, water: { ...water, measured_here: true } });
    expect(rock).toContain("no está demostrado con pozos");
    expect(height).toContain("89 % de las parejas");
    expect(more).toEqual([]);
    expect(evidence({ ...COMPARISON, water: { ...water, measured_here: false } })).toHaveLength(3);
    const flat = { ...water, state: "flat" as const, agreement: null, relief_m: 2 };
    expect(evidence({ ...COMPARISON, water: flat })[1]).toContain("como mucho 2 m");
    for (const state of ["alike", "unknown", "unavailable"] as const) {
      expect(evidence({ ...COMPARISON, ground: { ...ground, state } })[0]).toContain("mapa geológico 1:50.000");
    }
  });
});
