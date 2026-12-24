// Copyright (c) 2026 Almoon-D. All rights reserved.
// The spots of an area compared with each other, in words: which part to look at first and
// why, or that nothing public tells them apart. An order, never a probability of water.
import type { AreaComparison, LegendClass, ParcelLayer, SpotComparison, WaterComparison, Zone } from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";

/** The colours of the zones. */
export function zoneLegend(layers: readonly ParcelLayer[]): LegendClass[] {
  return layers.find((l) => l.unit === "zone")?.legend ?? [];
}

/** The colour a zone has on the map: 1 at the top of the scale, the last at its foot. */
export function zoneColour(rank: number, zones: number, legend: readonly LegendClass[]): string | null {
  const rating = 1 - (rank - 1) / (zones - 1);
  return legend.find((c) => (c.min === null || rating >= c.min) && (c.max === null || rating < c.max))?.colour ?? null;
}

/** Why the first zone comes first: its ground, or else its height. */
export function reason(comparison: AreaComparison): string | null {
  const first = comparison.zones[0];
  if (!first) {
    return null;
  }
  const ground = first.ground[0];
  return comparison.ground.state === "differs" && ground
    ? t("zones.why.ground", { ground: mapWords(ground) })
    : t("zones.why.water");
}

/** The geological map's words; its older sheets are written all in capitals. */
export function mapWords(text: string): string {
  return text === text.toUpperCase() ? text.charAt(0) + text.slice(1).toLowerCase() : text;
}

const metres = (value: number) => formatNumber(value, 0);

/** A zone's height above the lowest part of its ground, and how much deeper the water lies
 * where that was measured. */
export function zoneHeight(zone: Zone, water: WaterComparison): string | null {
  if (zone.above_low_m === null || zone.above_high_m === null) {
    return null;
  }
  const low = metres(zone.above_low_m);
  const high = metres(zone.above_high_m);
  if (!water.measured_here) {
    return t("zones.higher", { low, high });
  }
  return t("zones.higherDeeper", {
    low,
    high,
    deeperLow: metres(zone.above_low_m * water.metres_per_metre),
    deeperHigh: metres(zone.above_high_m * water.metres_per_metre),
  });
}

/** The same of one spot; the lowest metre is "the lowest part". */
export function spotHeight(spot: SpotComparison, water: WaterComparison | null): string | null {
  if (spot.above_m === null) {
    return null;
  }
  if (Math.round(spot.above_m) === 0) {
    return t("zones.spotLowest");
  }
  const above = metres(spot.above_m);
  return water?.measured_here
    ? t("zones.spotDeeper", { above, deeper: metres(spot.above_m * water.metres_per_metre) })
    : t("zones.spotHigher", { above });
}

/** What the ground and the heights each say, and how far that was tested. */
export function evidence(comparison: AreaComparison): string[] {
  const { ground, water } = comparison;
  const relief = formatNumber(water.relief_m, 0);
  const lines = [t(`zones.ground.${ground.state}`)];
  if (water.state === "flat" || water.agreement === null) {
    lines.push(t("zones.water.flat", { relief }));
  } else {
    lines.push(t("zones.water.differs", { relief, share: formatNumber(water.agreement * 100) }));
    if (!water.measured_here) {
      lines.push(t("zones.water.notMeasured"));
    }
  }
  return lines;
}
