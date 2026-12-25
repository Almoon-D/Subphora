// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { OldBorehole } from "../api.ts";
import { boreholeTitle } from "./oldBoreholes.ts";

const borehole: OldBorehole = {
  id: "iryda-1",
  place: "LA VEGA",
  distance_m: 3_760,
  depth_m: 120.4,
  year: 1965,
  remark: null,
  test: null,
};

describe("an old borehole in one line", () => {
  it("says its place, how far, how deep and when", () => {
    expect(boreholeTitle(borehole)).toBe("LA VEGA · a 3,8 km · 120 m de hondo · 1965");
  });

  it("leaves out what the archive does not say, and says one at the edge is beside", () => {
    expect(boreholeTitle({ ...borehole, place: null, year: null, distance_m: 0 })).toBe(
      "Dentro o al lado · 120 m de hondo",
    );
  });
});
