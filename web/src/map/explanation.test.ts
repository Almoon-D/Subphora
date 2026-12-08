// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import type { DomainValidation } from "../api.ts";
import { domainLabel } from "./Explanation.tsx";

const validation = (domain: string, label: string) => ({ domain, label }) as DomainValidation;

describe("domainLabel", () => {
  it("names the area outside every groundwater body in Spanish", () => {
    expect(domainLabel(validation("none", "Outside every groundwater body"))).toBe(
      "Fuera de toda masa de agua subterránea",
    );
  });

  it("keeps a groundwater body's own name", () => {
    expect(domainLabel(validation("ES040MSBT000030599", "Vegas Bajas (ES040MSBT000030599)"))).toBe(
      "Vegas Bajas (ES040MSBT000030599)",
    );
  });
});
