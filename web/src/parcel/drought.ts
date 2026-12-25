// Copyright (c) 2026 Almoon-D. All rights reserved.
// Whether the water at a spot lasts through a drought (decisions 0070 and 0071), as the
// sentences that say it: the depth a well needs first, then how far the water falls, which
// rain it follows and what it has done, each with how often it is right; or why it is unknown.
import type { DroughtOutlook } from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";
import { outOfTen } from "../section/composition.ts";

const metres = (value: number) => formatNumber(value, 0);
const right = (share: number | null) => ({ right: outOfTen(share ?? 0) });

export interface DroughtLines {
  /** The answer itself. */
  lead: string;
  facts: string[];
  /** What it rests on and what it leaves out. */
  basis: string[];
}

export function droughtLines(outlook: DroughtOutlook): DroughtLines {
  if (outlook.state === "unknown") {
    return { lead: t(`drought.unknown.${outlook.reason ?? "not_computed"}`), facts: [], basis: [] };
  }
  const { course, rain } = outlook;
  return {
    lead:
      outlook.safe_depth_m === null
        ? t("drought.noSafeDepth")
        : t("drought.safeDepth", {
            // Up to the next metre: never shallower than what was tested.
            depth: metres(Math.ceil(outlook.safe_depth_m)),
            ...right(outlook.safe_holds),
          }),
    facts: [
      t("drought.drop", {
        drop: metres(outlook.drop_m ?? 0),
        low: metres(outlook.drop_low_m ?? 0),
        high: metres(outlook.drop_high_m ?? 0),
        ...right(outlook.range_holds),
      }),
      rain === null ? t("drought.rain.unclear") : t(`drought.rain.${rain}`, right(outlook.rain_right)),
      course === null || course === "unclear" ? t("drought.course.unclear") : t(`drought.course.${course}`, right(outlook.course_right)),
    ],
    basis: [
      t("drought.basis", {
        count: outlook.piezometers,
        nearest: `${formatNumber((outlook.nearest_m ?? 0) / 1000, 1)} km`,
        since: String(outlook.from_year ?? ""),
        yearly: metres(outlook.yearly_m ?? 0),
        years: outlook.worst_years.join(", "),
      }),
      t("drought.notCounted"),
      t("drought.rainSource"),
    ],
  };
}
