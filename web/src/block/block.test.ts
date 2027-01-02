// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe as group, expect, it } from "vitest";

import type { BlockColumn, BlockWater, CompositionColumn, SubsurfaceBlock } from "../api.ts";
import {
  SCARCE_WATER_COLOUR,
  UNKNOWN_COLOUR,
  WATER_COLOUR,
  cellAt,
  cellColour,
  columnAt,
  defaultExaggeration,
  elevationRange,
  footprint,
  fullCut,
  materials,
  outlineAtGround,
  pieces,
  runs,
  sureAround,
  surenessOf,
  visibleCells,
  waterCount,
  waterLevel,
} from "./block.ts";
import type { Cell } from "./block.ts";
import { groupColour } from "../section/composition.ts";
import { unitColour } from "../section/section.ts";

const UNKNOWN_WATER: BlockWater = {
  state: "unknown",
  reason: "not_imported",
  elevation_m: null,
  low_m: null,
  high_m: null,
  body_label: null,
  slope_m_per_year: null,
  slope_low: null,
  slope_high: null,
  trend_reason: null,
};

function column(row: number, col: number, extra: Partial<BlockColumn> = {}): BlockColumn {
  return {
    row,
    column: col,
    x: 12.5 + col * 25,
    y: 12.5 + row * 25,
    inside: row === 0,
    ground_m: 600 + col,
    evidence: null,
    evidence_m: null,
    reach_m: 20,
    units: [0, 1, null],
    confidence: [0.8, 0.5, null],
    water: UNKNOWN_WATER,
    ...extra,
  };
}

const ESTIMATED: CompositionColumn = {
  first: [0, 0, 1],
  first_share: [0.9, 0.8, 0.5],
  second: [1, 1, 0],
  second_share: [0.1, 0.2, 0.4],
  logs: [0, 0, 0],
  right: [1, 0.8, 0.4],
  nearest_log_m: null,
};

function block(extra: Partial<SubsurfaceBlock> = {}): SubsurfaceBlock {
  return {
    label: "interpretation",
    area_id: "0123456789abcdef",
    crs: "EPSG:25830",
    built_at: "2026-12-09T00:00:00Z",
    bounds: [0, 0, 50, 50],
    spacing_m: 25,
    row_m: 10,
    depth_m: 30,
    columns_x: 2,
    rows_y: 2,
    units: [
      { index: 0, label: "Calizas" },
      { index: 1, label: "Margas" },
      { index: 2, label: "Arenas" },
    ],
    columns: [column(0, 0), column(0, 1), column(1, 0), column(1, 1, { ground_m: null, units: [null, null, null], confidence: [null, null, null] })],
    boreholes: [],
    wells: [],
    constructions: [],
    outline: [
      [
        [0, 0],
        [50, 0],
        [0, 50],
        [0, 0],
      ],
    ],
    thresholds: [0.4, 0.7],
    horizons_years: [10, 20],
    window_years: 10,
    min_years: 8,
    trend_interval: 0.3,
    soil: null,
    sources: {},
    levels: [],
    gaps: ["no_borehole_logs"],
    composition: {
      label: "estimate",
      groups: [
        { index: 0, id: "coarse", water: "usual" },
        { index: 1, id: "fine", water: "rare" },
      ],
      min_right: 0.5,
      sure_right: 0.75,
      logs_used: 0,
      logs_asked: 0,
      check: { wells: 10, rows: 100, right: 0.7, map_right: 0.5, surface_right: 0.4, commonest_right: 0.3 },
      columns: [ESTIMATED, ESTIMATED, ESTIMATED, null],
    },
    ...extra,
  };
}

group("the cut", () => {
  it("leaves every row of every column with ground, unknown ones included", () => {
    const cells = visibleCells(block(), fullCut(block()));
    expect(cells).toHaveLength(9); // three columns with ground × three rows
    expect(cells.filter((c) => c.unit === null)).toHaveLength(3);
    const first = cells[0];
    expect(first).toMatchObject({ index: 0, k: 0, top: 600, bottom: 590, unit: 0 });
  });

  it("cuts from the north, from the east, by depth and to the outline", () => {
    const whole = fullCut(block());
    expect(visibleCells(block(), { ...whole, north: 0 }).map((c) => c.index)).not.toContain(2);
    expect(visibleCells(block(), { ...whole, east: 0 }).map((c) => c.index)).not.toContain(1);
    expect(visibleCells(block(), { ...whole, depth: 15 }).map((c) => c.k)).toEqual([0, 1, 0, 1, 0, 1]);
    expect(new Set(visibleCells(block(), { ...whole, insideOnly: true }).map((c) => c.index))).toEqual(new Set([0, 1, 2]));
  });
});

group("the ground drawn", () => {
  const inside = (b: SubsurfaceBlock) => footprint(b, { ...fullCut(b), insideOnly: true });

  it("is each whole column, or what the outline leaves of it", () => {
    expect(footprint(block(), fullCut(block())).get(1)).toEqual([{ x: 37.5, y: 12.5, width: 25, height: 25 }]);
    const cut = inside(block());
    // The first column lies whole inside; the one to its east narrows northwards.
    expect(cut.get(0)).toEqual([{ x: 12.5, y: 12.5, width: 25, height: 25 }]);
    const widths = (cut.get(1) ?? []).map((p) => p.width);
    expect(widths).toEqual([21.875, 15.625, 9.375, 3.125]);
    expect(widths.reduce((sum, w) => sum + w * 6.25, 0)).toBeCloseTo((25 * 25) / 2);
    expect(cut.has(3)).toBe(false); // no ground there
  });

  it("leaves out a hole and joins two parcels at their seam", () => {
    const ring = (x0: number, x1: number): [number, number][] => [[x0, 0], [x1, 0], [x1, 50], [x0, 50], [x0, 0]];
    const width = (outline: [number, number][][]) => (inside(block({ outline })).get(0) ?? []).map((p) => p.width);
    expect(width([ring(0, 25), ring(5, 15)])).toEqual([5, 10, 5, 10, 5, 10, 5, 10]);
    expect(width([ring(0, 10), ring(14, 50)])).toEqual([25]);
  });

  it("is everything without an outline", () => {
    expect(inside(block({ outline: [] })).size).toBe(3);
  });
});

group("the boxes drawn", () => {
  const all = (b: SubsurfaceBlock) => pieces(b, visibleCells(b, fullCut(b)), "all", "composition", 0).chosen;

  it("join the cells of a column that look the same, and give each one back", () => {
    const found = runs(block(), all(block()));
    expect(found).toHaveLength(6); // three columns: twenty metres sure, then ten doubtful
    const [sure, doubtful] = found;
    expect(sure).toMatchObject({ top: 600, bottom: 580, sureness: "sure", around: 0 });
    expect(doubtful).toMatchObject({ top: 580, bottom: 570, sureness: "doubtful", around: 4 });
    if (!sure) {
      throw new Error("a run expected");
    }
    expect([600, 591, 589, 580, 579].map((z) => cellAt(sure, z)?.k)).toEqual([0, 0, 1, 1, 1]);
  });
});

group("the materials", () => {
  const cellsOf = (b: SubsurfaceBlock) => visibleCells(b, fullCut(b));

  it("colours a cell by its material, as plain where the estimate is less often right", () => {
    const [first, second, third] = cellsOf(block());
    if (!first || !second || !third) {
      throw new Error("cells expected");
    }
    expect(first).toMatchObject({ group: 0, second: 1, right: 1 });
    expect(cellColour(first, "composition", block())).toBe(groupColour("coarse"));
    expect(cellColour(second, "composition", block())).toBe(groupColour("coarse"));
    expect(cellColour(third, "composition", block())).toBe(groupColour("fine"));
    expect(cellColour(first, "unit", block())).toBe(unitColour(0));
    expect(cellColour(third, "unit", block())).toBe(UNKNOWN_COLOUR);
  });

  it("lists those the block holds with the depths they are found at, the shallowest first", () => {
    expect(materials(block(), "composition")).toEqual([
      { index: 0, colour: groupColour("coarse"), from: 0, to: 20 },
      { index: 1, colour: groupColour("fine"), from: 20, to: 30 },
    ]);
    // Of the map's units, only those the block uses; the unknown is no material.
    expect(materials(block(), "unit").map((m) => m.index)).toEqual([0, 1]);
  });

  it("sets the one chosen apart from the rest", () => {
    const all = pieces(block(), cellsOf(block()), "all", "composition", 0);
    expect([all.chosen.length, all.rest.length]).toEqual([9, 0]);
    const fine = pieces(block(), cellsOf(block()), 1, "composition", 0);
    expect(fine.chosen.map((p) => p.cell.k)).toEqual([2, 2, 2]);
    expect(fine.rest).toHaveLength(6);
    // By the map's units the unknown is never chosen, not even among everything.
    expect(pieces(block(), cellsOf(block()), "all", "unit", 0).rest.every((p) => p.cell.unit === null)).toBe(true);
  });
});

group("how well the estimate holds", () => {
  const cellsOf = (b: SubsurfaceBlock) => visibleCells(b, fullCut(b));
  const at = (right: number) => surenessOf({ ...(cellsOf(block())[0] as Cell), right }, block().composition);

  it("is sure, between or doubtful by how often ones like it were right, each limit in the better one", () => {
    expect([1, 0.75, 0.74, 0.5, 0.49, 0].map(at)).toEqual(["sure", "sure", "between", "between", "doubtful", "doubtful"]);
  });

  it("is told of the estimate, not of the geological map's units", () => {
    expect(pieces(block(), cellsOf(block()), 1, "composition", 0).chosen.map((p) => p.sureness)).toEqual(["doubtful", "doubtful", "doubtful"]);
    expect(pieces(block(), cellsOf(block()), "all", "unit", 0).chosen.every((p) => p.sureness === "sure")).toBe(true);
  });

  it("knows on which sides of a doubtful piece a sure one lies", () => {
    const { chosen } = pieces(block(), cellsOf(block()), "all", "composition", 0);
    const up = 4;
    // Two sure rows over a doubtful one in every column: only above it.
    expect(sureAround(block(), chosen)).toEqual([0, 0, up, 0, 0, up, 0, 0, up]);
    // With the first column sure to its bottom, its neighbours to the east and north see it.
    const deep = chosen.map((p) => (p.cell.index === 0 ? { ...p, sureness: "sure" as const } : p));
    const [west, south] = [2, 16];
    expect(sureAround(block(), deep)).toEqual([0, 0, 0, 0, 0, up | west, 0, 0, up | south]);
  });

  it("sends what is doubtful to the rest when asked, and nothing else", () => {
    const { chosen, rest } = pieces(block(), cellsOf(block()), "all", "composition", 0, true);
    expect(chosen.map((p) => p.cell.k)).toEqual([0, 1, 0, 1, 0, 1]);
    expect(rest.map((p) => p.cell.k)).toEqual([2, 2, 2]);
    // The units are as known as before.
    expect(pieces(block(), cellsOf(block()), "all", "unit", 0, true).chosen).toHaveLength(6);
  });
});

group("the water chosen", () => {
  // Ground at 600 m with coarse ground to 20 m deep and fine below; the water at 588 m, which
  // falls 4 m in a drought.
  const wet: BlockWater = { ...UNKNOWN_WATER, state: "estimated", reason: null, elevation_m: 588, low_m: 585, high_m: 591, drought_drop_m: 4, drought_drop_low_m: 1, drought_drop_high_m: 6 };
  const one = (water: BlockWater, gives: "usual" | "variable" | "rare" = "usual") => {
    const base = block();
    return block({
      columns: [column(0, 0, { water }), ...base.columns.slice(1)],
      composition: { ...base.composition, groups: [{ index: 0, id: "coarse", water: gives }, { index: 1, id: "fine", water: "rare" }] },
    });
  };
  const waterIn = (b: SubsurfaceBlock, when: 0 | "drought" = 0) => pieces(b, visibleCells(b, fullCut(b)), "water", "composition", when);

  it("is the part below its level of the ground that gives it, cut at the level", () => {
    const { chosen, rest } = waterIn(one(wet));
    expect(chosen).toHaveLength(1);
    expect(chosen[0]).toMatchObject({ top: 588, bottom: 580, colour: WATER_COLOUR });
    // The dry top of that cell stays with the rest; so does the wet clay under it.
    expect(rest).toContainEqual(expect.objectContaining({ top: 590, bottom: 588 }));
    expect(rest).toContainEqual(expect.objectContaining({ top: 580, bottom: 570 }));
    expect(rest).toHaveLength(9);
  });

  it("is less in a drought, and paler in ground that gives it only sometimes", () => {
    expect(waterIn(one(wet), "drought").chosen[0]).toMatchObject({ top: 584, bottom: 580 });
    expect(waterIn(one(wet, "variable")).chosen[0]).toMatchObject({ colour: SCARCE_WATER_COLOUR });
  });

  it("fills a cell to its top at most, where the water stands above the ground", () => {
    expect(waterIn(one({ ...wet, elevation_m: 604, high_m: 606 })).chosen.map((p) => p.top)).toEqual([600, 590]);
  });

  it("is nowhere when its level is unknown or only clay lies below", () => {
    expect(waterIn(one(UNKNOWN_WATER)).chosen).toEqual([]);
    expect(waterIn(one(wet, "rare")).chosen).toEqual([]);
  });
});

group("what stands on the ground", () => {
  it("stands on the column under it, if the cut leaves it", () => {
    const whole = fullCut(block());
    expect(columnAt(block(), whole, 30, 10)).toMatchObject({ row: 0, column: 1, ground_m: 601 });
    expect(columnAt(block(), { ...whole, east: 0 }, 30, 10)).toBeNull();
    // The outline runs from (50, 0) to (0, 50).
    expect(columnAt(block(), { ...whole, insideOnly: true }, 10, 30)).not.toBeNull();
    expect(columnAt(block(), { ...whole, insideOnly: true }, 24, 30)).toBeNull();
    expect(columnAt(block(), whole, 30, 30)).toBeNull(); // no ground there
    expect(columnAt(block(), whole, -1, 10)).toBeNull();
    expect(columnAt(block(), whole, 51, 10)).toBeNull();
  });
});

group("the water table", () => {
  const estimated: BlockWater = {
    ...UNKNOWN_WATER,
    state: "estimated",
    reason: null,
    elevation_m: 580,
    low_m: 578,
    high_m: 582,
    slope_m_per_year: -0.5,
    slope_low: -0.7,
    slope_high: -0.3,
  };

  it("is drawn now, and in a horizon only where the column has a trend", () => {
    expect(waterLevel(column(0, 0, { water: estimated }), 0)).toEqual({ elevation: 580, low: 578, high: 582 });
    expect(waterLevel(column(0, 0, { water: estimated }), 10)).toEqual({ elevation: 575, low: 571, high: 579 });
    const flat = { ...estimated, slope_m_per_year: null, slope_low: null, slope_high: null, trend_reason: "not_enough_years" as const };
    expect(waterLevel(column(0, 0, { water: flat }), 0)).not.toBeNull();
    expect(waterLevel(column(0, 0, { water: flat }), 10)).toBeNull();
    expect(waterLevel(column(0, 0), 0)).toBeNull();
  });

  it("counts the columns it is drawn at", () => {
    const b = block({ columns: [column(0, 0, { water: estimated }), column(0, 1), column(1, 0), column(1, 1)] });
    expect(waterCount(b, fullCut(b), 0)).toEqual({ drawn: 1, columns: 4 });
  });
});

group("the drawing's scale", () => {
  it("spans the deepest bottom to the highest ground, exaggerated to stay readable", () => {
    expect(elevationRange(block())).toEqual({ bottom: 570, top: 601 });
    expect(defaultExaggeration(block())).toBe(1); // 50 m wide, 31 m tall: true scale
    const wide = block({ bounds: [0, 0, 2000, 2000] });
    expect(defaultExaggeration(wide)).toBe(5); // capped
  });

  it("puts the outline on the ground of the nearest column, cut with the block", () => {
    const edges = outlineAtGround(block(), fullCut(block()));
    expect(edges).toHaveLength(3);
    expect(edges[0]).toEqual([
      [0, 0, 600],
      [50, 0, 601],
    ]);
    // Cut to the west column: only the edge along the west side stays.
    expect(outlineAtGround(block(), { ...fullCut(block()), east: 0 })).toEqual([
      [
        [0, 50, 600],
        [0, 0, 600],
      ],
    ]);
  });
});

group("the water in a drought", () => {
  const water: BlockWater = {
    ...UNKNOWN_WATER,
    state: "estimated",
    reason: null,
    elevation_m: 590,
    low_m: 585,
    high_m: 595,
    drought_drop_m: 4,
    drought_drop_low_m: 1,
    drought_drop_high_m: 13,
  };

  it("lies lower by its fall, with the range of both", () => {
    expect(waterLevel(column(0, 0, { water }), "drought")).toEqual({ elevation: 586, low: 572, high: 594 });
  });

  it("is unknown without a fall, or in a map made before it existed", () => {
    expect(waterLevel(column(0, 0, { water: { ...water, drought_drop_m: null } }), "drought")).toBeNull();
    expect(waterLevel(column(0, 0, { water: UNKNOWN_WATER }), "drought")).toBeNull();
    const old: BlockWater = { ...water };
    delete old.drought_drop_m;
    expect(waterLevel(column(0, 0, { water: old }), "drought")).toBeNull();
  });
});
