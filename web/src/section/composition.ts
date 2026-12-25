// Copyright (c) 2026 Almoon-D. All rights reserved.
// The most probable composition (decision 0061) as arithmetic kept out of the components so
// it is tested: each group's colour and pattern, paler where the estimate is right less
// often; a column's stretches, as a borehole drilled there would list them; and the line
// under a tapped point.
import { Geodesic } from "geographiclib-geodesic";

import type { Composition, CompositionColumn, Position } from "../api.ts";

/** One colour per group, near those of geological maps; never the water's blue or a
 * fault's red. Nine cannot all be told apart by hue alone, so the section also draws each
 * one's pattern (GroupPattern) and every use has its legend. */
const GROUP_COLOURS: Readonly<Record<string, string>> = {
  coarse: "#f2c744",
  fine: "#8a4b2a",
  marl: "#8fbf6a",
  gypsum: "#f2a9d0",
  carbonate: "#2b8f8a",
  sandstone: "#e67a2e",
  schist: "#6f4fb0",
  granite: "#d6457f",
  volcanic: "#3a3a3a",
};
const NO_COLOUR = "#999999";

export function groupColour(id: string | undefined): string {
  return GROUP_COLOURS[id ?? ""] ?? NO_COLOUR;
}

/** The least of a colour left where the estimate is never right. */
const LEAST_COLOUR = 0.15;

/** A colour mixed with white: the less often an estimate is right, the paler. */
export function faded(colour: string, right: number): string {
  const kept = LEAST_COLOUR + (1 - LEAST_COLOUR) * Math.min(1, Math.max(0, right));
  const channel = (start: number) => {
    const value = Number.parseInt(colour.slice(start, start + 2), 16);
    return Math.round(255 - (255 - value) * kept)
      .toString(16)
      .padStart(2, "0");
  };
  return `#${channel(1)}${channel(3)}${channel(5)}`;
}

export interface Stretch {
  from: number;
  to: number;
  first: number;
  /** The group that comes second most often over the stretch. */
  second: number;
  /** How often such an estimate is right, on average over the stretch. */
  right: number;
  /** Whether it is right often enough to be given as an answer. */
  clear: boolean;
  /** The most boreholes whose log reaches one of its rows. */
  logs: number;
  rows: number;
}

/** A column read as a borehole's log: rows with the same first group, equally clear or
 * not, joined. */
export function stretchesOf(column: CompositionColumn, row_m: number, min_right: number): Stretch[] {
  const found: (Stretch & { seconds: Map<number, number> })[] = [];
  column.first.forEach((first, row) => {
    const right = column.right[row] ?? 0;
    const second = column.second[row] ?? first;
    const share = column.second_share[row] ?? 0;
    const logs = column.logs[row] ?? 0;
    const clear = right >= min_right;
    const last = found.at(-1);
    if (last?.first === first && last.clear === clear) {
      last.to += row_m;
      last.right = (last.right * last.rows + right) / (last.rows + 1);
      last.rows += 1;
      last.logs = Math.max(last.logs, logs);
      last.seconds.set(second, (last.seconds.get(second) ?? 0) + share);
    } else {
      const from = row * row_m;
      found.push({ from, to: from + row_m, first, second, right, clear, logs, rows: 1, seconds: new Map([[second, share]]) });
    }
  });
  return found.map(({ seconds, ...stretch }) => ({
    ...stretch,
    second: [...seconds].reduce((best, item) => (item[1] > best[1] ? item : best))[0],
  }));
}

/** "Right x times out of 10", never 10: no estimate is certain. */
export function outOfTen(right: number): number {
  return Math.min(9, Math.round(right * 10));
}

/** Whether every column gives the same first groups: the data do not tell one point of
 * the line from another. */
export function sameEverywhere(composition: Composition): boolean {
  const lists = composition.columns.flatMap((c) => (c === null ? [] : [c.first.join()]));
  return lists.length > 1 && new Set(lists).size === 1;
}

/** The distance to the nearest borehole with a log, over the columns. */
export function nearestLog(composition: Composition): number | null {
  const all = composition.columns.flatMap((c) => (c?.nearest_log_m == null ? [] : [c.nearest_log_m]));
  return all.length === 0 ? null : Math.min(...all);
}

const WGS84 = Geodesic.WGS84;
const END_POINT = Geodesic.LATITUDE | Geodesic.LONGITUDE;

/** A line through a point: its middle, its direction (degrees clockwise from north) and its
 * length in metres. */
export interface Through {
  centre: Position;
  azimuth: number;
  length: number;
}

/** The ends of a line through a point, the western one first (the southern one of a line
 * running north). */
export function endsOf({ centre, azimuth, length }: Through): [Position, Position] {
  const toward = ((azimuth % 180) + 180) % 180;
  const at = (direction: number): Position => {
    const end = WGS84.Direct(centre[1], centre[0], direction, length / 2, END_POINT);
    return [end.lon2 ?? centre[0], end.lat2 ?? centre[1]];
  };
  return [at(toward + 180), at(toward)];
}

export const COMPASS = ["n", "ne", "e", "se", "s", "sw", "w", "nw"] as const;

/** The compass point an azimuth looks to. */
export function compass(azimuth: number): (typeof COMPASS)[number] {
  return COMPASS[Math.round((((azimuth % 360) + 360) % 360) / 45) % 8] ?? "n";
}

/** The group at a depth of a column (so how water lies in it), or null where the estimate is
 * not clear; undefined past the column's bottom. */
export function groupAt(composition: Composition, column: CompositionColumn, row_m: number, depth: number): string | null | undefined {
  const at = stretchesOf(column, row_m, composition.min_right).find((s) => depth >= s.from && depth < s.to);
  return at && (at.clear ? composition.groups[at.first]?.id : null);
}
