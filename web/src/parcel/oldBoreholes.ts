// Copyright (c) 2026 Almoon-D. All rights reserved.
// An old borehole in one line: where it is, how deep it went and when.
import type { OldBorehole } from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";

/** Nearer than this, in metres, it is at the land's edge: "0,0 km" would say nothing. */
const BESIDE_M = 100;

export function boreholeTitle(borehole: OldBorehole): string {
  const where =
    borehole.distance_m < BESIDE_M
      ? t("oldBoreholes.beside")
      : t("oldBoreholes.away", { km: formatNumber(borehole.distance_m / 1000, 1) });
  const facts = [
    borehole.place,
    where,
    t("oldBoreholes.depth", { depth: formatNumber(borehole.depth_m) }),
    borehole.year === null ? null : String(borehole.year),
  ];
  const line = facts.filter((fact) => fact !== null).join(" · ");
  return line.charAt(0).toUpperCase() + line.slice(1);
}
