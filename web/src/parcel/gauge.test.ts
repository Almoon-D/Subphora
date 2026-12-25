// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import { WELL, wellMarks } from "./gauge.ts";

describe("wellMarks", () => {
  it("keeps the order and the proportions of the depths", () => {
    const at = wellMarks(27, 1, 52);
    expect(at.low).toBeLessThan(at.depth);
    expect(at.depth).toBeLessThan(at.high);
    expect((at.depth - WELL.top) / (at.high - WELL.top)).toBeCloseTo(27 / 52);
    expect(at.high).toBeLessThan(WELL.bottom);
  });

  it("puts water at the surface, or above it, on the ground line", () => {
    expect(wellMarks(0, -2, 0)).toEqual({ depth: WELL.top, low: WELL.top, high: WELL.top });
  });
});
