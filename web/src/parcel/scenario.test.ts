// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { DepthScenario } from "../api.ts";
import { direction, scenarioLines } from "./scenario.ts";

const UNKNOWN: DepthScenario = {
  state: "unknown",
  reason: "not_enough_years",
  window_years: 15,
  min_years: 10,
  piezometers: 3,
  with_trend: 0,
  slope_m_per_year: null,
  slope_low: null,
  slope_high: null,
  shortest_years: null,
  longest_years: null,
  first: null,
  last: null,
  confidence: null,
  horizons: [],
};

const FALLING: DepthScenario = {
  ...UNKNOWN,
  state: "scenario",
  reason: null,
  with_trend: 2,
  slope_m_per_year: -1.06,
  slope_low: -1.22,
  slope_high: -0.89,
  shortest_years: 11.2,
  longest_years: 14.9,
  first: "2011-10-20",
  last: "2026-10-01",
  confidence: 0.95,
  horizons: [
    { years: 10, depth_m: 52.4, low_m: 40.1, high_m: 66.0 },
    { years: 20, depth_m: 63.0, low_m: 49.0, high_m: 78.2 },
  ],
};

describe("the depth if the trend continues", () => {
  it("reads a falling, rising or unclear trend from its interval", () => {
    expect(direction(FALLING)).toBe("falling");
    expect(direction({ ...FALLING, slope_m_per_year: 0.3, slope_low: 0.1, slope_high: 0.5 })).toBe("rising");
    expect(direction({ ...FALLING, slope_m_per_year: -0.1, slope_low: -0.3, slope_high: 0.1 })).toBe("unclear");
  });

  it("gives the trend, each horizon, its basis and that it is no forecast", () => {
    const lines = scenarioLines(FALLING);
    expect(lines).toHaveLength(5);
    expect(lines[0]).toContain("-1,06 m al año (baja; entre -1,22 y -0,89, con un 95 % de confianza)");
    expect(lines[1]).toBe("En 10 años: unos 52 m (entre 40 y 66 m).");
    expect(lines[2]).toBe("En 20 años: unos 63 m (entre 49 y 78 m).");
    expect(lines[3]).toContain("De 2 de 3 piezómetro(s)");
    expect(lines[3]).toContain("de 11 a 15 años");
    expect(lines[4]).toContain("últimos 15 años");
    expect(lines[4]).toContain("No es una previsión");
  });

  it("says when there are not enough years, or the analysis predates trends", () => {
    expect(scenarioLines(UNKNOWN)).toEqual([
      "Escenario con la tendencia: no hay años suficientes. Ninguno de sus 3 piezómetro(s) tiene una serie reciente de al menos 10 años.",
    ]);
    expect(scenarioLines({ ...UNKNOWN, reason: "not_computed" })[0]).toContain("Vuelve a calcular la zona");
  });

  it("adds nothing when the depth itself is unknown", () => {
    expect(scenarioLines({ ...UNKNOWN, reason: "depth_unknown", piezometers: 0 })).toEqual([]);
  });
});
