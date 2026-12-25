// Copyright (c) 2026 Almoon-D. All rights reserved.
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import type { Composition, CompositionColumn, CrossSection } from "../api.ts";
import { es } from "../i18n/es.ts";
import { leg } from "../field/geodesy.ts";
import { compass, endsOf, faded, groupAt, groupColour, nearestLog, outOfTen, sameEverywhere, stretchesOf } from "./composition.ts";

// POST /api/section on the synthetic Spain (e2e/fixtures/README.md).
const SECTION = JSON.parse(
  readFileSync(new URL("../../e2e/fixtures/section-daimiel.json", import.meta.url), "utf-8"),
) as CrossSection;

function column(extra: Partial<CompositionColumn> = {}): CompositionColumn {
  return {
    first: [0, 0, 1, 1],
    first_share: [0.9, 0.7, 0.6, 0.4],
    second: [1, 2, 0, 2],
    second_share: [0.05, 0.2, 0.3, 0.35],
    logs: [3, 2, 1, 0],
    right: [0.9, 0.7, 0.6, 0.4],
    nearest_log_m: 700,
    ...extra,
  };
}

function composition(columns: Composition["columns"]): Composition {
  return { ...SECTION.composition, columns };
}

describe("a column read as a borehole", () => {
  it("joins the rows of the same material, but never an answer with a guess", () => {
    expect(stretchesOf(column(), 10, 0.5)).toEqual([
      // The second group is the one with most evidence over the stretch.
      { from: 0, to: 20, first: 0, second: 2, right: 0.8, clear: true, logs: 3, rows: 2 },
      { from: 20, to: 30, first: 1, second: 0, right: 0.6, clear: true, logs: 1, rows: 1 },
      { from: 30, to: 40, first: 1, second: 2, right: 0.4, clear: false, logs: 0, rows: 1 },
    ]);
  });

  it("tells the material at a depth, or that it is not clear", () => {
    const one = composition([column()]);
    const at = (depth: number) => groupAt({ ...one, min_right: 0.5 }, column(), 10, depth);
    expect(at(5)).toBe(one.groups[0]?.id);
    expect(at(25)).toBe(one.groups[1]?.id);
    expect(at(35)).toBeNull();
    expect(at(40)).toBeUndefined();
  });

  it("says how water lies in every material", () => {
    for (const group of SECTION.composition.groups) {
      expect(es).toHaveProperty([`composition.flow.${group.id}`]);
    }
  });

  it("covers the section's whole depth in every column", () => {
    for (const estimated of SECTION.composition.columns) {
      if (estimated) {
        const found = stretchesOf(estimated, SECTION.row_m, SECTION.composition.min_right);
        expect(found[0]?.from).toBe(0);
        expect(found.at(-1)?.to).toBe(SECTION.depth_m);
        found.slice(1).forEach((s, i) => {
          expect(s.from).toBe(found[i]?.to);
        });
      }
    }
  });

  it("never says ten out of ten", () => {
    expect([0.42, 0.66, 0.97, 1].map(outOfTen)).toEqual([4, 7, 9, 9]);
  });
});

describe("what the estimate can tell apart", () => {
  it("says when every column is the same", () => {
    expect(sameEverywhere(composition([column(), null, column({ nearest_log_m: 5 })]))).toBe(true);
    expect(sameEverywhere(composition([column(), column({ first: [0, 1, 1, 1] })]))).toBe(false);
    expect(sameEverywhere(composition([column()]))).toBe(false);
  });

  it("finds the nearest borehole with a log, if any", () => {
    expect(nearestLog(composition([column(), column({ nearest_log_m: 300 }), null]))).toBe(300);
    expect(nearestLog(composition([column({ nearest_log_m: null }), null]))).toBeNull();
  });
});

describe("colours", () => {
  it("fades toward white as the estimate is right less often", () => {
    expect(faded("#204060", 1)).toBe("#204060");
    expect(faded("#000000", 0)).toBe("#d9d9d9");
    expect(faded("#000000", 0.5)).toBe("#6c6c6c");
  });

  it("gives each configured group its own colour and name", () => {
    const ids = SECTION.composition.groups.map((g) => g.id);
    expect(new Set(ids.map(groupColour)).size).toBe(ids.length);
    for (const id of ids) {
      expect(es).toHaveProperty([`composition.group.${id}`]);
      expect(groupColour(id)).not.toBe(groupColour("no-such-group"));
    }
  });
});

describe("the line through a tapped point", () => {
  it("runs west to east, centred, with its length", () => {
    const [start, end] = endsOf({ centre: [-3.6, 39], azimuth: 90, length: 1000 });
    expect(start[0]).toBeLessThan(-3.6);
    expect(end[0]).toBeGreaterThan(-3.6);
    expect(leg(start, end).distance_m).toBeCloseTo(1000, 3);
    expect(leg(start, [-3.6, 39]).distance_m).toBeCloseTo(500, 3);
  });

  it("starts at its western end when turned, and at the southern one of a north line", () => {
    const [west, east] = endsOf({ centre: [-3.6, 39], azimuth: 135, length: 1000 });
    expect(west[0]).toBeLessThan(east[0]);
    expect(west[1]).toBeGreaterThan(east[1]);
    const [south, north] = endsOf({ centre: [-3.6, 39], azimuth: 180, length: 1000 });
    expect(south[1]).toBeLessThan(north[1]);
  });

  it("names the compass points", () => {
    expect([0, 44, 90, 225, 359, -90].map(compass)).toEqual(["n", "ne", "e", "sw", "n", "w"]);
  });
});
