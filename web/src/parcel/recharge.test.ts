// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { AreaRecharge } from "../api.ts";
import { rechargeLines } from "./recharge.ts";

const RECHARGE: AreaRecharge = {
  state: "estimated",
  reason: null,
  mean_m3: 51_234,
  dry_m3: 2_890,
  dry_share: 0.2,
  good_share: 0.3,
  mean_mm: 51.2,
  counted_share: 1,
  from_year: 1994,
  to_year: 2024,
  margin: { factor: 2, holds: 0.59 },
  source: {
    service_id: "s",
    publisher: "P",
    attribution: "MITECO y CEDEX (SIMPA)",
    retrieved_at: "2027-01-01T00:00:00Z",
    detail: { scale_denominator: null, cell_m: 500, edition: 2024 },
    resolution_m: 500,
  },
};
const UNKNOWN: AreaRecharge = {
  state: "unknown",
  reason: "outside_aquifers",
  mean_m3: null,
  dry_m3: null,
  dry_share: null,
  good_share: null,
  mean_mm: null,
  counted_share: null,
  from_year: null,
  to_year: null,
  margin: null,
  source: null,
};

describe("the rain that soaks down under the land", () => {
  it("says the mean, a dry year and how many are good, with two figures that count", () => {
    const { lead, facts, basis } = rechargeLines(RECHARGE, 1_000_000);
    expect(lead).toBe(
      "Aquí, en 100,0 ha, se filtran unos 51.000 m³ de lluvia al año de media. En año seco, 2.900 m³ o menos. Años buenos: unos 3 de cada 10.",
    );
    expect(facts[0]).toContain("entre 26.000 y 100.000 m³");
    expect(facts[0]).toContain("en 6 de cada 10 sitios");
    expect(facts).toHaveLength(2);
    expect(facts[1]).toContain("no un permiso ni una garantía");
    expect(basis[0]).toContain("uno de cada 5 es así o peor");
    expect(basis[1]).toContain("de octubre de 1994 a septiembre de 2024, en cuadros de 500 m: 51 litros");
    expect(basis[2]).toContain("SIMPA");
  });

  it("says when only part of the land counts, and when a dry year gives next to nothing", () => {
    const { lead, facts } = rechargeLines({ ...RECHARGE, dry_m3: 0.4, counted_share: 0.42 }, 1_000_000);
    expect(lead).toContain("En año seco, casi nada.");
    expect(facts[1]).toContain("42 % de la superficie");
  });

  it("never turns an unknown into a zero", () => {
    const { lead, facts, basis } = rechargeLines(UNKNOWN, 1_000_000);
    expect(lead).toContain("No quiere decir que no se filtre nada");
    expect([...facts, ...basis]).toEqual([]);
    expect(rechargeLines({ ...UNKNOWN, reason: "not_computed" }, 1).lead).toContain("volver a calcular");
    expect(rechargeLines({ ...UNKNOWN, reason: "no_data" }, 1).lead).toContain("no cubre");
  });
});
