// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import { nearestSnap } from "./Sheet.tsx";

describe("nearestSnap", () => {
  it("stops a dragged sheet at the nearest of its three heights", () => {
    expect([0, 0.2, 0.3, 0.5, 0.7, 1].map(nearestSnap)).toEqual(["peek", "peek", "half", "half", "full", "full"]);
  });
});
