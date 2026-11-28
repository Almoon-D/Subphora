// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { RainfallMap, StationRainfall } from "../api.ts";
import { initialLayers } from "./layers.ts";
import {
  classColour,
  millimetres,
  monthText,
  percentClassText,
  rainfallFeatures,
  stationAt,
  stationCounts,
  UNCOMPARED_COLOUR,
} from "./rainfall.ts";

const CLASSES = [
  { min: null, max: 75, colour: "#8c510a" },
  { min: 75, max: 125, colour: "#f5f5f5" },
  { min: 125, max: null, colour: "#01665e" },
];

const months = (total: number | null) =>
  Array.from({ length: 12 }, (_, i) => ({
    month: `${String(i < 3 ? 2025 : 2026)}-${String(((i + 9) % 12) + 1).padStart(2, "0")}-01`,
    total_mm: total,
  }));

function station(change: Partial<StationRainfall>): StationRainfall {
  return {
    station: "3195",
    name: "MADRID, RETIRO",
    province: "MADRID",
    longitude: -3.678,
    latitude: 40.412,
    altitude_m: 667,
    months: months(10),
    total_mm: 120,
    normal_mm: 400,
    normal_years: 30,
    percent_of_normal: 30,
    state: "compared",
    ...change,
  };
}

function rainfall(stations: StationRainfall[], built = true): RainfallMap {
  return {
    built,
    layer: built
      ? {
          first_month: "2025-10-01",
          last_month: "2026-09-01",
          built_at: "2026-11-28T22:00:00Z",
          source: { service_id: "aemet-opendata", publisher: "AEMET", attribution: "© AEMET", retrieved_at: "2026-11-28T22:00:00Z" },
          stations,
        }
      : null,
    classes: CLASSES,
    visible: true,
    opacity: 0.9,
    tap_radius_px: 12,
  };
}

describe("rainfall classes", () => {
  it("colours a percentage by its class, its lower edge inclusive", () => {
    expect(classColour(30, CLASSES)).toBe("#8c510a");
    expect(classColour(75, CLASSES)).toBe("#f5f5f5");
    expect(classColour(125, CLASSES)).toBe("#01665e");
    expect(classColour(500, CLASSES)).toBe("#01665e");
  });

  it("writes open and closed classes in percent", () => {
    expect(CLASSES.map(percentClassText)).toEqual(["< 75 %", "75 – 125 %", "≥ 125 %"]);
  });
});

describe("rainfall points", () => {
  it("draws compared stations by class and the others as grey rings", () => {
    const features = rainfallFeatures(
      rainfall([station({}), station({ station: "6297", total_mm: null, normal_mm: null, normal_years: null, percent_of_normal: null, state: "incomplete_year", months: months(null) })]),
    ).features;
    expect(features.map((f) => f.properties)).toEqual([
      { station: "3195", compared: true, colour: "#8c510a" },
      { station: "6297", compared: false, colour: UNCOMPARED_COLOUR },
    ]);
    expect(features[0]?.geometry).toEqual({ type: "Point", coordinates: [-3.678, 40.412] });
  });

  it("draws nothing before the layer is built", () => {
    expect(rainfallFeatures(rainfall([], false)).features).toEqual([]);
    expect(rainfallFeatures(null).features).toEqual([]);
  });

  it("counts the stations by state", () => {
    expect(stationCounts(rainfall([station({}), station({ state: "no_normal", normal_mm: null, normal_years: null, percent_of_normal: null })]))).toEqual({
      compared: 1,
      no_normal: 1,
      incomplete_year: 0,
    });
  });
});

describe("a tap on a station", () => {
  const map = rainfall([station({}), station({ station: "3196", longitude: -3.6, latitude: 40.45 })]);

  it("reads the nearest station within the tap radius on screen", () => {
    expect(stationAt(map, -3.6781, 40.4121, 13)?.station).toBe("3195");
    expect(stationAt(map, -3.6001, 40.4501, 13)?.station).toBe("3196");
  });

  it("reads none farther than the radius, which shrinks on the ground as the map zooms in", () => {
    // About 2 km from the station: within 12 px at zoom 8, not at zoom 13.
    expect(stationAt(map, -3.678, 40.43, 8)?.station).toBe("3195");
    expect(stationAt(map, -3.678, 40.43, 13)).toBeNull();
    expect(stationAt(null, -3.678, 40.412, 13)).toBeNull();
    expect(stationAt(rainfall([], false), -3.678, 40.412, 13)).toBeNull();
  });
});

describe("rainfall text and state", () => {
  it("names months and millimetres in Spanish, a missing month as such", () => {
    expect(monthText("2025-10-01")).toMatch(/oct.*2025/);
    expect(millimetres(612.4)).toBe("612,4 mm");
    expect(millimetres(null)).toBe("sin dato");
  });

  it("starts the layer as configured once built, hidden otherwise", () => {
    const config = { base_maps: [{ id: "pnoa" }], cadastre: { visible: false, opacity: 1 }, overlays: [] } as unknown as Parameters<typeof initialLayers>[0];
    expect(initialLayers(config, null, rainfall([station({})])).rainfall).toEqual({ visible: true, opacity: 0.9 });
    expect(initialLayers(config, null, rainfall([], false)).rainfall.visible).toBe(false);
    expect(initialLayers(config).rainfall.visible).toBe(false);
  });
});
