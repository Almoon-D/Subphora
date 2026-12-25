// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { RegisteredWell, RegisteredWells } from "../api.ts";
import { depthText, wellTitle } from "./registeredWells.ts";

const well: RegisteredWell = {
  longitude: -3.6,
  latitude: 39.1,
  distance_m: 1_240,
  depth_m: 80.4,
  volume_m3: 12_500,
};
const found: RegisteredWells = {
  searched_m: 3_000,
  published: true,
  complete: true,
  count: 12,
  depth: { wells: 10, low_m: 42, central_m: 80, high_m: 121.4, holds: 0.8 },
  wells: [well],
  provenance: [],
};

describe("the wells with a water right, in words", () => {
  it("says how far, how deep and what the right allows", () => {
    expect(wellTitle(well)).toBe("A 1,2 km · 80 m de hondo · hasta 12.500 m³ al año");
  });

  it("leaves out what the register does not say", () => {
    expect(wellTitle({ ...well, distance_m: 0, depth_m: null, volume_m3: null })).toBe("Dentro o al lado");
  });

  it("gives the depth as a range with how often it held, or says there is none", () => {
    expect(depthText(found)).toContain("entre 42 y 121 m; lo normal, 80 m");
    expect(depthText(found)).toContain("8 de cada 10 veces");
    expect(depthText({ ...found, depth: null })).toContain("no damos una cifra");
  });
});
