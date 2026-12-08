// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import { readFileSync } from "node:fs";

import type { ParcelAnswer, SoilProfile } from "../api.ts";
import { columnFeatures, hasWebGl2, NO_SOIL_COLOUR, ROCK_COLOUR, shade, share, waterColour, waterPerMetre } from "./soil.ts";

const read = (name: string) => readFileSync(new URL(`../../e2e/fixtures/${name}`, import.meta.url), "utf-8");
const PROFILE = JSON.parse(read("soil-daimiel.json")) as SoilProfile;
const DONE = JSON.parse(read("parcel-daimiel.json")) as ParcelAnswer;

describe("the soil profile drawn", () => {
  it("shades a layer by its value, never fully blank or past black", () => {
    expect(shade("clay", 0)).toBe(0.1);
    expect(shade("clay", 30)).toBeCloseTo(0.5);
    expect(shade("clay", 200)).toBe(1);
  });

  it("gives each layer its share of the 2 m bar", () => {
    const shares = PROFILE.layers.map((layer) => share(layer, 200));
    expect(shares.reduce((a, b) => a + b, 0)).toBeCloseTo(1);
    expect(shares.at(-1)).toBeCloseTo(0.5);
  });

  it("colours the water per metre, and a layer without soil grey", () => {
    const first = PROFILE.layers[0];
    if (!first?.water) {
      throw new Error("the fixture's first layer has soil");
    }
    expect(waterPerMetre(first)).toBeCloseTo(first.water.mm / 0.05);
    expect(waterPerMetre({ ...first, values: null, water: null })).toBeNull();
    expect(waterColour(null)).toBe(NO_SOIL_COLOUR);
    expect(waterColour(10)).not.toBe(waterColour(250));
  });
});

describe("the 3D column", () => {
  const relief = DONE.relief;
  if (!relief) {
    throw new Error("the detailed map's fixture carries its relief");
  }

  it("stands the rock under the soil, the surface on top", () => {
    const column = columnFeatures(PROFILE, relief);
    const parts = column.features.map((f) => f.properties as { part: string; base: number; height: number; colour: string });
    expect(parts[0]?.part).toBe("rock");
    expect(parts[0]?.colour).toBe(ROCK_COLOUR);
    expect(parts.filter((p) => p.part === "soil")).toHaveLength(PROFILE.layers.length);
    const top = parts.at(1);
    const deepest = parts.at(-1);
    // The first layer (0-5 cm) is the column's top; the 1-2 m layer sits on the rock.
    expect(top?.height).toBeCloseTo((relief.column.rock_m + 2) * relief.column.height_per_m);
    expect(deepest?.base).toBeCloseTo(relief.column.rock_m * relief.column.height_per_m);
  });

  it("has no rock where the geological map was not read", () => {
    const column = columnFeatures({ ...PROFILE, below: null }, relief);
    expect(column.features.every((f) => (f.properties as { part: string }).part === "soil")).toBe(true);
  });
});

describe("WebGL2", () => {
  it("is missing when the canvas has no context", () => {
    const doc = { createElement: () => ({ getContext: () => null }) } as unknown as Document;
    expect(hasWebGl2(doc)).toBe(false);
  });

  it("is missing when asking throws", () => {
    const doc = {
      createElement: () => ({
        getContext: () => {
          throw new Error("blocked");
        },
      }),
    } as unknown as Document;
    expect(hasWebGl2(doc)).toBe(false);
  });
});
