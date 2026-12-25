// Copyright (c) 2026 Almoon-D. All rights reserved.
// A well drawn to scale: the ground, the tube, the water where it is estimated, and the
// band where it may really lie, so that a wide range looks wide. The words are beside it.
import { WELL, wellMarks } from "./gauge.ts";

export function WellGauge({ depth, low, high }: { depth: number; low: number; high: number }) {
  const { width, height, top, bottom } = WELL;
  const at = wellMarks(depth, low, high);
  const middle = width / 2;
  return (
    <svg className="well-gauge" viewBox={`0 0 ${String(width)} ${String(height)}`} aria-hidden="true">
      <rect x={0} y={top} width={width} height={bottom - top} rx={3} className="gauge-ground" />
      <rect x={0} y={at.low} width={width} height={Math.max(2, at.high - at.low)} className="gauge-range" />
      <rect x={middle - 5} y={top - 7} width={10} height={bottom - top + 3} className="gauge-tube" />
      <rect x={middle - 5} y={at.depth} width={10} height={bottom - 4 - at.depth} className="gauge-water" />
      <line x1={0} y1={at.depth} x2={width} y2={at.depth} className="gauge-level" />
      <line x1={0} y1={top} x2={width} y2={top} className="gauge-surface" />
    </svg>
  );
}
