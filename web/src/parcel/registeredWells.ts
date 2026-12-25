// Copyright (c) 2026 Almoon-D. All rights reserved.
// The wells with a water right in words: one well in a line, and how deep those around go.
import type { RegisteredWell, RegisteredWells } from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";
import { awayText } from "./oldBoreholes.ts";

export function wellTitle(well: RegisteredWell): string {
  const facts = [
    awayText(well.distance_m),
    well.depth_m === null ? null : t("oldBoreholes.depth", { depth: formatNumber(well.depth_m) }),
    well.volume_m3 === null ? null : t("registeredWells.volume", { volume: formatNumber(well.volume_m3) }),
  ];
  const line = facts.filter((fact) => fact !== null).join(" · ");
  return line.charAt(0).toUpperCase() + line.slice(1);
}

export function depthText(found: RegisteredWells): string {
  const { depth } = found;
  if (depth === null) return t("registeredWells.noDepth");
  return t("registeredWells.depth", {
    wells: formatNumber(depth.wells),
    low: formatNumber(depth.low_m),
    central: formatNumber(depth.central_m),
    high: formatNumber(depth.high_m),
    right: formatNumber(depth.holds * 10),
  });
}
