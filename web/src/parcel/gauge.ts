// Copyright (c) 2026 Almoon-D. All rights reserved.
// Where a well's drawing puts the water: one scale from the ground to a little under the
// deepest the water may be.

/** The drawing's box, in its own units, and where the ground starts and ends in it. */
export const WELL = { width: 56, height: 96, top: 12, bottom: 94 } as const;
// The ground drawn below the deepest water, as a share of it.
const SPARE = 0.15;

export function wellMarks(depth: number, low: number, high: number): { depth: number; low: number; high: number } {
  const deepest = Math.max(depth, high, 1) * (1 + SPARE);
  const at = (metres: number) => WELL.top + (Math.max(0, metres) / deepest) * (WELL.bottom - WELL.top);
  return { depth: at(depth), low: at(low), high: at(high) };
}
