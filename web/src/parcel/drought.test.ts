// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { DroughtOutlook } from "../api.ts";
import { droughtLines } from "./drought.ts";

const OUTLOOK: DroughtOutlook = {
  state: "estimated",
  reason: null,
  drop_m: 4.2,
  drop_low_m: 1.3,
  drop_high_m: 14.3,
  range_holds: 0.8,
  yearly_m: 1.9,
  safe_depth_m: 26.4,
  safe_holds: 0.9,
  course: "falling",
  course_right: 0.83,
  rain: "years",
  rain_right: 0.65,
  from_year: 2004,
  piezometers: 7,
  nearest_m: 2300,
  worst_years: [2012, 2023],
};
const UNKNOWN: DroughtOutlook = {
  state: "unknown",
  reason: "no_record_nearby",
  drop_m: null,
  drop_low_m: null,
  drop_high_m: null,
  range_holds: null,
  yearly_m: null,
  safe_depth_m: null,
  safe_holds: null,
  course: null,
  course_right: null,
  rain: null,
  rain_right: null,
  from_year: null,
  piezometers: 0,
  nearest_m: null,
  worst_years: [],
};

describe("whether the water lasts through a drought", () => {
  it("says how deep a well must go first, and how often each thing is right", () => {
    const { lead, facts, basis } = droughtLines(OUTLOOK);
    expect(lead).toBe(
      "Probablemente sí, con un pozo de más de 27 m. Acierta 9 de cada 10 veces.",
    );
    expect(facts[0]).toContain("unos 4 m más (entre 1 y 14). Acierta 8 de cada 10");
    expect(facts[1]).toContain("reserva de años");
    expect(facts[1]).toContain("Acierta 7 de cada 10");
    expect(facts[2]).toContain("no dice si seguirá");
    expect(basis[0]).toContain("De 7 pozos de control");
    expect(basis[0]).toContain("a 2,3 km");
    expect(basis[0]).toContain("desde 2004; lo tuvieron en 2012, 2023");
    expect(basis[0]).toContain("sube y baja unos 2 m");
    expect(basis[1]).toContain("la bomba está en marcha");
  });

  it("tells each kind of water from the others", () => {
    const rain = (kind: DroughtOutlook["rain"]) => droughtLines({ ...OUTLOOK, rain: kind, rain_right: kind && 0.7 }).facts[1];
    expect(rain("recent")).toContain("agua de la lluvia reciente");
    expect(rain("not_rain")).toContain("No sigue a la lluvia");
    expect(rain(null)).toContain("No se sabe");
  });

  it("gives no depth where the water's own is not sure", () => {
    const { lead, facts } = droughtLines({ ...OUTLOOK, safe_depth_m: null, safe_holds: null, course: "unclear", course_right: null });
    expect(lead).toContain("No se sabe qué profundidad");
    expect(facts[2]).toBe("No está claro si el nivel lleva años bajando.");
  });

  it("says why it is unknown, and nothing else", () => {
    for (const reason of ["not_computed", "no_body", "no_record_nearby"] as const) {
      const lines = droughtLines({ ...UNKNOWN, reason });
      expect(lines.lead).toMatch(/^No se sabe:/);
      expect(lines.facts).toEqual([]);
      expect(lines.basis).toEqual([]);
    }
  });
});
