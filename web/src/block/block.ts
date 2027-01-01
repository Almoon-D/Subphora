// Copyright (c) 2026 Almoon-D. All rights reserved.
// The block of ground under an area (decision 0051), as arithmetic kept out of the 3D
// component so it is tested: which cells a cut leaves visible and where each one lies, which
// of them are the material or the water looked at (decision 0075), the colour of each, the
// water table now or "if the trend continues", and the vertical exaggeration that keeps a
// block readable. Coordinates: x east and y north in the block's CRS (metres), z up
// (metres above sea level); the 3D component places them in its own scene.
import type { BlockColumn, SubsurfaceBlock } from "../api.ts";
import { groupColour } from "../section/composition.ts";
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

export const UNKNOWN_COLOUR = "#9e9e9e";
export const WATER_COLOUR = "#2b7bd6";
/** Water in ground that gives it only sometimes. */
export const SCARCE_WATER_COLOUR = "#8fc1f0";

export const BOREHOLE_COLOUR = "#222222";
/** The pink the map gives to known water. */
export const WELL_COLOUR = "#e6007e";
export const CONSTRUCTION_COLOURS = { building: "#f7f3ea", tank: "#b8c4cc", pond: "#3fc1c9" } as const;

/** What the materials are: the most probable composition, or only the geological map's units
 * where its evidence reaches. */
export const COLOURINGS = ["composition", "unit"] as const;
export type ColourBy = (typeof COLOURINGS)[number];

/** A cell's material (its index), or null where it is unknown: the composition is estimated
 * everywhere, the units only as deep as their evidence. */
export function materialOf(cell: Cell, by: ColourBy): number | null {
  return by === "composition" ? cell.group : cell.unit;
}

/** The plain colour of a cell's material. How sure it is, is not drawn here (decision 0075):
 * the section and the other maps say it. */
export function cellColour(cell: Cell, by: ColourBy, block: SubsurfaceBlock): string {
  const material = materialOf(cell, by);
  if (material === null) {
    return UNKNOWN_COLOUR;
  }
  return by === "unit" ? unitColour(material) : groupColour(block.composition.groups[material]?.id);
}

/** What is looked at: everything alike, the water, or one material (its index). */
export type Focus = "all" | "water" | number;

/** How much is seen of what was chosen, and of the ground around it. */
export const CHOSEN_OPACITY = 0.95;
export const REST_OPACITY = 0.2;

/** How well the estimate of a cell holds (decision 0077), by how often ones like it were
 * right: drawn as lines one way, as a net of lines, or whole. */
export const SURENESS = ["doubtful", "between", "sure"] as const;
export type Sureness = (typeof SURENESS)[number];

export function surenessOf(cell: Cell, composition: SubsurfaceBlock["composition"]): Sureness {
  return cell.right >= composition.sure_right ? "sure" : cell.right >= composition.min_right ? "between" : "doubtful";
}

/** A box to draw: a cell, or the part of it above or below the water. */
export interface Piece {
  cell: Cell;
  top: number;
  bottom: number;
  colour: string;
  sureness: Sureness;
}

/** The cells as the pieces chosen and the rest. Water is no material of its own: it fills the
 * pores and cracks of the others. So "water" is the part under the water table of the ground
 * that gives it, and wet clay, which hardly does, stays with the rest. With `hideDoubtful`
 * what is doubtful joins the rest too. */
export function pieces(block: SubsurfaceBlock, cells: Cell[], focus: Focus, by: ColourBy, when: When, hideDoubtful = false): { chosen: Piece[]; rest: Piece[] } {
  const chosen: Piece[] = [];
  const rest: Piece[] = [];
  const levels = focus === "water" ? block.columns.map((column) => waterLevel(column, when)?.elevation ?? null) : [];
  for (const cell of cells) {
    const { top, bottom } = cell;
    // The map's units are no such estimate; which ground gives water is, whatever is shown.
    const sureness = focus === "water" || by === "composition" ? surenessOf(cell, block.composition) : "sure";
    const whole = { cell, top, bottom, colour: cellColour(cell, by, block), sureness };
    if (hideDoubtful && sureness === "doubtful") {
      rest.push(whole);
      continue;
    }
    if (focus !== "water") {
      const material = materialOf(cell, by);
      (material !== null && (focus === "all" || material === focus) ? chosen : rest).push(whole);
      continue;
    }
    const level = levels[cell.index] ?? null;
    const gives = block.composition.groups[cell.group]?.water ?? "rare";
    if (level === null || gives === "rare" || level <= bottom) {
      rest.push(whole);
      continue;
    }
    const surface = Math.min(top, level);
    chosen.push({ ...whole, top: surface, colour: gives === "usual" ? WATER_COLOUR : SCARCE_WATER_COLOUR });
    if (surface < top) {
      rest.push({ ...whole, bottom: surface });
    }
  }
  return { chosen, rest };
}

/** The sides of a cell, each a bit: east, west, up, down, south and north. */
const SIDES = [
  { east: 1, north: 0, down: 0 },
  { east: -1, north: 0, down: 0 },
  { east: 0, north: 0, down: -1 },
  { east: 0, north: 0, down: 1 },
  { east: 0, north: -1, down: 0 },
  { east: 0, north: 1, down: 0 },
] as const;

/** On which sides of each piece a sure one lies: seen through the gaps of a doubtful piece it
 * would pass for it, so it is drawn paler there. */
export function sureAround(block: SubsurfaceBlock, drawn: Piece[]): number[] {
  const key = (column: number, row: number, k: number) => `${String(column)} ${String(row)} ${String(k)}`;
  const place = (cell: Cell) => [cell.index % block.columns_x, Math.floor(cell.index / block.columns_x), cell.k] as const;
  const sure = new Set(drawn.filter((p) => p.sureness === "sure").map((p) => key(...place(p.cell))));
  return drawn.map((p) => {
    if (p.sureness === "sure") {
      return 0;
    }
    const [column, row, k] = place(p.cell);
    return SIDES.reduce((bits, side, i) => (sure.has(key(column + side.east, row + side.north, k + side.down)) ? bits | (1 << i) : bits), 0);
  });
}

export interface Material {
  index: number;
  colour: string;
  /** The depths below the ground between which it is found somewhere in the block. */
  from: number;
  to: number;
}

/** The materials found in the block, the shallowest first. */
export function materials(block: SubsurfaceBlock, by: ColourBy): Material[] {
  const found = new Map<number, Material>();
  for (const cell of visibleCells(block, fullCut(block))) {
    const index = materialOf(cell, by);
    if (index === null) {
      continue;
    }
    const from = cell.k * block.row_m;
    const known = found.get(index);
    found.set(index, {
      index,
      colour: cellColour(cell, by, block),
      from: Math.min(known?.from ?? from, from),
      to: Math.max(known?.to ?? 0, from + block.row_m),
    });
  }
  return [...found.values()].sort((a, b) => a.from - b.from || a.index - b.index);
}

/** The column of the block at a place, if the cut leaves it: what stands there is drawn on
 * its ground. */
export function columnAt(block: SubsurfaceBlock, cut: Cut, x: number, y: number): (BlockColumn & { ground_m: number }) | null {
  const [west, south, , north] = block.bounds;
  const east = Math.floor((x - west) / block.spacing_m);
  const up = Math.floor(((y - south) * block.rows_y) / (north - south));
  if (east < 0 || up < 0 || east > cut.east || up > cut.north) {
    return null;
  }
  const column = block.columns[up * block.columns_x + east];
  if (!column || column.ground_m === null || (cut.insideOnly && !column.inside)) {
    return null;
  }
  return { ...column, ground_m: column.ground_m };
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
