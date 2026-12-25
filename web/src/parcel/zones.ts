// Copyright (c) 2026 Almoon-D. All rights reserved.
// The spots of an area compared with each other, in words: which part to look at first and
// why, or that nothing public tells them apart. An order, never a probability of water.
import type { AreaComparison, LegendClass, ParcelLayer, SpotComparison, WaterComparison, Zone } from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";

/** The colours of the zones. */
export function zoneLegend(layers: readonly ParcelLayer[]): LegendClass[] {
  return layers.find((l) => l.unit === "zone")?.legend ?? [];
}

/** The layer's value at a height of a zone's ground, as the server draws it: the ground's
 * place (0 the best) plus how far up its own rise, the middle in a flat ground. */
function shade(zone: Zone, aboveM: number | null): number {
  const share = zone.ground_relief_m === null || aboveM === null ? 0.5 : aboveM / zone.ground_relief_m;
  return zone.ground_group - 1 + Math.min(Math.max(share, 0), 0.999);
}

/** The colours the map gives from one height of a zone's ground to another. */
function shades(zone: Zone, lowM: number | null, highM: number | null, legend: readonly LegendClass[]): string[] {
  const [low, high] = [shade(zone, lowM), shade(zone, highM)];
  return legend.filter((c) => (c.max === null || low < c.max) && c.min !== null && high >= c.min).map((c) => c.colour);
}

/** Colours side by side as a CSS background; null without any (an old map has no such legend). */
function background(colours: readonly string[]): string | null {
  const [only, ...more] = colours;
  return only === undefined ? null : more.length === 0 ? only : `linear-gradient(to right, ${colours.join(", ")})`;
}

/** A zone's colours on the map, from its lowest part to its highest. */
export function zoneColours(zone: Zone, legend: readonly LegendClass[]): string | null {
  return background(shades(zone, zone.above_low_m, zone.above_high_m, legend));
}

/** The colour of a spot on the map. */
export function spotColour(spot: SpotComparison, zones: readonly Zone[], legend: readonly LegendClass[]): string | null {
  const zone = zones.find((z) => z.rank === spot.zone);
  return zone ? background(shades(zone, spot.above_m, spot.above_m, legend)) : null;
}

/** A ground of the area in the legend: its name on the geological map (null where the map
 * says nothing), its colours from low to high, and how much it rises (null when flat). */
export interface GroundKey {
  group: number;
  name: string | null;
  colours: string | null;
  relief: number | null;
}

/** The grounds of the area, the first to look at first. */
export function groundKeys(zones: readonly Zone[], legend: readonly LegendClass[]): GroundKey[] {
  const firsts = zones.filter((zone, index) => zone.ground_group !== zones[index - 1]?.ground_group);
  return firsts.map((zone) => ({
    group: zone.ground_group,
    name: zone.ground[0] === undefined ? null : mapWords(zone.ground[0]),
    colours: background(shades(zone, 0, zone.ground_relief_m, legend)),
    relief: zone.ground_relief_m,
  }));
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
  if (ground.tested) {
    const { pairs, within_m, right, low, high } = ground.tested;
    lines.push(
      t("zones.ground.tested", {
        pairs,
        km: formatNumber(within_m / 1000),
        right: formatNumber(right * 100),
        low: formatNumber(low * 100),
        high: formatNumber(high * 100),
      }),
    );
  }
  if (ground.found) {
    const { pairs, within_m, right, low, high } = ground.found;
    lines.push(
      t("zones.ground.found", {
        pairs,
        km: formatNumber(within_m / 1000),
        right: formatNumber(right * 100),
        low: formatNumber(low * 100),
        high: formatNumber(high * 100),
      }),
    );
  }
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
