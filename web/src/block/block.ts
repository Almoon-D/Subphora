// Copyright (c) 2026 Almoon-D. All rights reserved.
// The block of ground under an area (decision 0051), as arithmetic kept out of the 3D
// component so it is tested: which cells a cut leaves visible and where each one lies, the
// colour of a cell by its most probable composition, by unit or by confidence, the water table now or "if the trend
// continues", a cell's description for a tap, and the vertical exaggeration that keeps a
// block readable. Coordinates: x east and y north in the block's CRS (metres), z up
// (metres above sea level); the 3D component places them in its own scene.
import type { BlockColumn, SubsurfaceBlock } from "../api.ts";
import { faded, groupColour } from "../section/composition.ts";
import { unitColour } from "../section/section.ts";

/** What a cut leaves: rows up to `north` (south to north), columns up to `east` (west to
 * east), rows below the ground down to `depth` metres, and, with `insideOnly`, only the
 * columns whose centre lies inside the area's outline. */
export interface Cut {
  north: number;
  east: number;
  depth: number;
  insideOnly: boolean;
}

/** The whole block. */
export function fullCut(block: SubsurfaceBlock): Cut {
  return { north: block.rows_y - 1, east: block.columns_x - 1, depth: block.depth_m, insideOnly: false };
}

export interface Cell {
  /** The column's position in block.columns. */
  index: number;
  /** The row below the ground: from k × row_m to (k + 1) × row_m. */
  k: number;
  x: number;
  y: number;
  top: number;
  bottom: number;
  unit: number | null;
  confidence: number | null;
  /** The most probable composition's first and second groups there, and how often such an
   * estimate is right. */
  group: number;
  second: number;
  right: number;
}

/** The cells a cut leaves visible: interpreted ones and "unknown" ones (unit null). A
 * column without ground elevation has none: its place stays empty. */
export function visibleCells(block: SubsurfaceBlock, cut: Cut): Cell[] {
  const cells: Cell[] = [];
  const rows = Math.min(block.columns[0]?.units.length ?? 0, Math.ceil(cut.depth / block.row_m - 1e-9));
  block.columns.forEach((column, index) => {
    if (column.row > cut.north || column.column > cut.east || column.ground_m === null) {
      return;
    }
    if (cut.insideOnly && !column.inside) {
      return;
    }
    const estimated = block.composition.columns[index];
    for (let k = 0; k < rows; k++) {
      cells.push({
        index,
        k,
        x: column.x,
        y: column.y,
        top: column.ground_m - k * block.row_m,
        bottom: column.ground_m - (k + 1) * block.row_m,
        unit: column.units[k] ?? null,
        confidence: column.confidence[k] ?? null,
        group: estimated?.first[k] ?? 0,
        second: estimated?.second[k] ?? 0,
        right: estimated?.right[k] ?? 0,
      });
    }
  });
  return cells;
}

/** The elevations the block spans: its deepest cell's bottom to its highest ground. */
export function elevationRange(block: SubsurfaceBlock): { bottom: number; top: number } {
  const grounds = block.columns.map((c) => c.ground_m).filter((g): g is number => g !== null);
  if (grounds.length === 0) {
    return { bottom: -block.depth_m, top: 0 };
  }
  return { bottom: Math.min(...grounds) - block.depth_m, top: Math.max(...grounds) };
}

/** A vertical exaggeration that makes the block about half as tall as it is wide, from 1
 * (true scale) to `most`. */
export function defaultExaggeration(block: SubsurfaceBlock, most = 5): number {
  const [west, south, east, north] = block.bounds;
  const width = Math.max(east - west, north - south);
  const { bottom, top } = elevationRange(block);
  const height = top - bottom;
  if (height <= 0) {
    return 1;
  }
  return Math.min(most, Math.max(1, Math.round((width * 0.5) / height)));
}

export type ConfidenceClass = "low" | "medium" | "high";

export function confidenceClass(value: number, thresholds: readonly [number, number]): ConfidenceClass {
  if (value >= thresholds[1]) {
    return "high";
  }
  return value >= thresholds[0] ? "medium" : "low";
}

/** Confidence classes in one hue, darker where surer; never a unit's or water's colour. */
export const CONFIDENCE_COLOURS: Readonly<Record<ConfidenceClass, string>> = {
  low: "#f3e0c7",
  medium: "#d9a25f",
  high: "#8c4f12",
};
export const UNKNOWN_COLOUR = "#9e9e9e";
export const WATER_COLOUR = "#2b7bd6";

export const COLOURINGS = ["composition", "unit", "confidence"] as const;
export type ColourBy = (typeof COLOURINGS)[number];

/** Whether a cell is drawn solid: the composition is estimated everywhere, the units only
 * as deep as their evidence. */
export function isSolid(cell: Cell, by: ColourBy): boolean {
  return by === "composition" || cell.unit !== null;
}

export function cellColour(cell: Cell, by: ColourBy, block: SubsurfaceBlock): string {
  if (by === "composition") {
    return faded(groupColour(block.composition.groups[cell.group]?.id), cell.right);
  }
  if (cell.unit === null || cell.confidence === null) {
    return UNKNOWN_COLOUR;
  }
  return by === "unit" ? unitColour(cell.unit) : CONFIDENCE_COLOURS[confidenceClass(cell.confidence, block.thresholds)];
}

/** The units the block holds, in order, each with its colour (as cellColour gives it). */
export function legend(block: SubsurfaceBlock): { index: number; label: string | null; colour: string }[] {
  const used = new Set(block.columns.flatMap((c) => c.units.filter((u): u is number => u !== null)));
  return block.units.filter((u) => used.has(u.index)).map((u) => ({ ...u, colour: unitColour(u.index) }));
}

export interface WaterLevel {
  elevation: number;
  low: number;
  high: number;
}

/** When the water is drawn: now (0), in so many years if its trend continues, or in a drought. */
export type When = number | "drought";

/** The water table under a column now, in some years if its trend continues, or in a drought
 * (decision 0071), the range widened by the trend's or the fall's own range; null where it is
 * unknown, or where the column has no trend or no drought outlook. */
export function waterLevel(column: BlockColumn, when: When): WaterLevel | null {
  const water = column.water;
  if (water.state !== "estimated" || water.elevation_m === null || water.low_m === null || water.high_m === null) {
    return null;
  }
  if (when === 0) {
    return { elevation: water.elevation_m, low: water.low_m, high: water.high_m };
  }
  if (when === "drought") {
    const { drought_drop_m: drop, drought_drop_low_m: least, drought_drop_high_m: most } = water;
    return drop == null || least == null || most == null
      ? null
      : { elevation: water.elevation_m - drop, low: water.low_m - most, high: water.high_m - least };
  }
  if (water.slope_m_per_year === null || water.slope_low === null || water.slope_high === null) {
    return null;
  }
  return {
    elevation: water.elevation_m + water.slope_m_per_year * when,
    low: water.low_m + water.slope_low * when,
    high: water.high_m + water.slope_high * when,
  };
}

/** How many columns have a water level then (and of how many shown). */
export function waterCount(block: SubsurfaceBlock, cut: Cut, when: When): { drawn: number; columns: number } {
  const shown = block.columns.filter(
    (c) => c.row <= cut.north && c.column <= cut.east && c.ground_m !== null && (!cut.insideOnly || c.inside),
  );
  return { drawn: shown.filter((c) => waterLevel(c, when) !== null).length, columns: shown.length };
}

export type Described =
  | {
      kind: "interpreted";
      unit: string | null;
      from: number;
      to: number;
      confidence: number;
      confidenceClass: ConfidenceClass;
      column: BlockColumn;
    }
  | { kind: "unknown"; from: number; to: number; reach: number; column: BlockColumn };

/** What a tapped cell is: its unit, its depths below the ground and its confidence, or
 * "unknown" below the reach of the evidence. */
export function describe(block: SubsurfaceBlock, cell: Cell): Described | null {
  const column = block.columns[cell.index];
  if (!column) {
    return null;
  }
  const from = cell.k * block.row_m;
  const to = from + block.row_m;
  if (cell.unit === null || cell.confidence === null) {
    return { kind: "unknown", from, to, reach: column.reach_m, column };
  }
  return {
    kind: "interpreted",
    unit: block.units[cell.unit]?.label ?? null,
    from,
    to,
    confidence: cell.confidence,
    confidenceClass: confidenceClass(cell.confidence, block.thresholds),
    column,
  };
}

type Point3 = [number, number, number];

/** The outline's edges within what the cut leaves, each end at the ground of its nearest
 * column (for drawing it on top): an edge with an end past the cut is left out. */
export function outlineAtGround(block: SubsurfaceBlock, cut: Cut): [Point3, Point3][] {
  const grounded = block.columns.filter((c): c is BlockColumn & { ground_m: number } => c.ground_m !== null);
  if (grounded.length === 0) {
    return [];
  }
  const [west, south, , north] = block.bounds;
  const eastEdge = west + (cut.east + 1) * block.spacing_m;
  const northEdge = south + ((cut.north + 1) * (north - south)) / block.rows_y;
  const within = ([x, y]: [number, number]) => x <= eastEdge + 1e-6 && y <= northEdge + 1e-6;
  const lifted = ([x, y]: [number, number]): Point3 => {
    const nearest = grounded.reduce((best, c) => (Math.hypot(c.x - x, c.y - y) < Math.hypot(best.x - x, best.y - y) ? c : best));
    return [x, y, nearest.ground_m];
  };
  return block.outline.flatMap((ring) =>
    ring.slice(1).flatMap((end, i) => {
      const start = ring[i];
      return start && within(start) && within(end) ? [[lifted(start), lifted(end)] as [Point3, Point3]] : [];
    }),
  );
}
