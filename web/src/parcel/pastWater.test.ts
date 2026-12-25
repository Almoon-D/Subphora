// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { PastWater, PastWaterPoint } from "../api.ts";
import { pastWaterFeatures, placeAt, wordCounts } from "./pastWater.ts";

function point(id: string, word: string, longitude: number, latitude: number): PastWaterPoint {
  return { id, name: `${word} ${id}`, word, kind: "Hidrónimo puntual", name_source: "", longitude, latitude, recorded: null };
}

const PAST: PastWater = {
  area_id: "0123456789abcdef",
  points: [point("1", "fuente", -3.6, 39.0), point("2", "pozo", -3.599, 39.0), point("3", "fuente", -3.5, 39.1)],
  publisher: "IGN",
  attribution: "NGBE CC-BY 4.0 ign.es",
  retrieved_at: "2026-12-08T00:00:00Z",
  words: ["fuente", "pozo"],
};

describe("places named for water", () => {
  it("become points with their word", () => {
    const features = pastWaterFeatures(PAST).features;
    expect(features).toHaveLength(3);
    expect(features[0]?.geometry).toEqual({ type: "Point", coordinates: [-3.6, 39.0] });
    expect(features[1]?.properties).toEqual({ id: "2", word: "pozo" });
    expect(pastWaterFeatures(null).features).toEqual([]);
  });

  it("are counted by word, most first", () => {
    expect(wordCounts(PAST)).toEqual([
      ["fuente", 2],
      ["pozo", 1],
    ]);
    expect(wordCounts(null)).toEqual([]);
  });

  it("are read by a tap within the radius on screen, the nearest first", () => {
    // At zoom 16 a pixel is under a metre: 12 px reach about 9 m.
    expect(placeAt(PAST.points, -3.59999, 39.0, 16, 12)?.id).toBe("1");
    expect(placeAt(PAST.points, -3.5991, 39.0, 16, 12)?.id).toBe("2");
    expect(placeAt(PAST.points, -3.5995, 39.0, 16, 12)).toBeNull();
    // Zoomed out, the same tap reaches both and takes the nearer.
    expect(placeAt(PAST.points, -3.5993, 39.0, 10, 12)?.id).toBe("2");
    expect(placeAt([], -3.6, 39.0, 16, 12)).toBeNull();
  });
});
