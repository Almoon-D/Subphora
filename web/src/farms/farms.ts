// Copyright (c) 2026 Almoon-D. All rights reserved.
// The owner's farms in the browser (decision 0050): named groups of cadastral parcels,
// the calls that read and change them, a farm's parcels as one area for the map, and the
// proposal of farms from a pasted list of references (by which parcels lie next to which,
// never by who owns them). Farms are private: asked for only from this server.
import type { AreaOfInterest } from "../api.ts";

export interface Farm {
  id: string;
  name: string;
  references: string[];
}

export interface FarmGroup {
  references: string[];
  area_m2: number;
  municipalities: string[];
}

export type LookupFailure =
  | "malformed_reference"
  | "territory_not_supported"
  | "parcel_not_found"
  | "upstream_timeout"
  | "upstream_error";

export interface Unresolved {
  reference: string;
  failure: LookupFailure;
  detail: string;
}

export interface Grouping {
  groups: FarmGroup[];
  unresolved: Unresolved[];
  gap_m: number;
  basis: "adjacency";
  owner: "not_evaluated";
}

export const FARMS_FAILURES = [
  "invalid_farm",
  "unknown_farm",
  "too_many_parcels",
  "parcel_failed",
  "store_unavailable",
  "network",
  "unexpected",
] as const;

export type FarmsFailure = (typeof FARMS_FAILURES)[number];

/** A failure; for a parcel that could not be read, which one and why. */
export interface Failed {
  ok: false;
  failure: FarmsFailure;
  detail: string | null;
  reference: string | null;
  lookup: LookupFailure | null;
}

export type Answer<T> = { ok: true; body: T } | Failed;

type Fetch = typeof fetch;

const FARMS = "/api/farms";

function failed(failure: FarmsFailure): Failed {
  return { ok: false, failure, detail: null, reference: null, lookup: null };
}

const text = (value: unknown): string | null => (typeof value === "string" ? value : null);

async function ask<T>(request: () => Promise<Response>, empty = false): Promise<Answer<T>> {
  let response: Response;
  try {
    response = await request();
  } catch {
    return failed("network");
  }
  if (response.ok && empty) {
    return { ok: true, body: undefined as T };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return failed("unexpected");
  }
  if (response.ok) {
    return { ok: true, body: body as T };
  }
  const record = typeof body === "object" && body !== null ? (body as Record<string, unknown>) : {};
  const code = record.code;
  const known = typeof code === "string" && (FARMS_FAILURES as readonly string[]).includes(code);
  return {
    ok: false,
    failure: known ? (code as FarmsFailure) : "unexpected",
    detail: text(record.detail),
    reference: text(record.reference),
    lookup: text(record.lookup) as LookupFailure | null,
  };
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { "content-type": "application/json" }, body: JSON.stringify(body), cache: "no-store" };
}

export function fetchFarms(fetchFn: Fetch = fetch): Promise<Answer<{ farms: Farm[] }>> {
  return ask(() => fetchFn(FARMS, { cache: "no-store" }));
}

export function saveFarm(farm: Farm, fetchFn: Fetch = fetch): Promise<Answer<{ farm: Farm; created: boolean }>> {
  return ask(() => fetchFn(`${FARMS}/${encodeURIComponent(farm.id)}`, json("PUT", farm)));
}

export function deleteFarm(id: string, fetchFn: Fetch = fetch): Promise<Answer<undefined>> {
  return ask(() => fetchFn(`${FARMS}/${encodeURIComponent(id)}`, { method: "DELETE" }), true);
}

/** The farm's parcels as one area of interest. */
export function farmArea(id: string, fetchFn: Fetch = fetch): Promise<Answer<AreaOfInterest>> {
  return ask(() => fetchFn(`${FARMS}/${encodeURIComponent(id)}/area`, { cache: "no-store" }));
}

export function groupReferences(references: string[], fetchFn: Fetch = fetch): Promise<Answer<Grouping>> {
  return ask(() => fetchFn(`${FARMS}/group`, json("POST", { references })));
}

export function newId(): string {
  return crypto.randomUUID();
}

// A full reference (20 characters) or its parcel part (14), letters and digits, maybe with
// spaces inside as Catastro prints them ("35029A032 00314 0000 HL").
const REFERENCE = /^[0-9A-Z]{14}(?:[0-9]{4}[A-Z]{2})?$/;

/** The parcel references in pasted text, in order and once each: one per line, or
 * separated by commas or semicolons; spaces inside one are ignored. A full reference counts
 * as its parcel. Pieces that are not a reference are returned apart, as typed. */
export function readReferences(pasted: string): { references: string[]; rejected: string[] } {
  const references: string[] = [];
  const rejected: string[] = [];
  for (const piece of pasted.split(/[\n,;\t]+/)) {
    const trimmed = piece.trim();
    if (trimmed === "") {
      continue;
    }
    const compact = trimmed.replace(/\s+/g, "").toUpperCase();
    if (!REFERENCE.test(compact)) {
      rejected.push(trimmed);
      continue;
    }
    const parcel = compact.slice(0, 14);
    if (!references.includes(parcel)) {
      references.push(parcel);
    }
  }
  return { references, rejected };
}

/** The farm a form describes, or what is wrong with it. */
export function farmFromForm(
  id: string,
  name: string,
  pasted: string,
): { ok: true; farm: Farm } | { ok: false; problem: "name" | "references"; rejected: string[] } {
  const trimmed = name.trim();
  if (trimmed === "") {
    return { ok: false, problem: "name", rejected: [] };
  }
  const { references, rejected } = readReferences(pasted);
  if (references.length === 0 || rejected.length > 0) {
    return { ok: false, problem: "references", rejected };
  }
  return { ok: true, farm: { id, name: trimmed, references } };
}

/** A farm with one more parcel (unchanged when it already has it). */
export function withParcel(farm: Farm, reference: string): Farm {
  return farm.references.includes(reference) ? farm : { ...farm, references: [...farm.references, reference] };
}

/** The farms a grouping proposes, named in order ("Finca 1", "Finca 2"…) after the names
 * already used, so that saving them never repeats one. */
export function proposedFarms(grouping: Grouping, taken: readonly string[], base: string): Farm[] {
  const used = new Set(taken.map((name) => name.toLocaleLowerCase("es")));
  let number = 1;
  return grouping.groups.map((group) => {
    while (used.has(`${base} ${String(number)}`.toLocaleLowerCase("es"))) {
      number += 1;
    }
    const name = `${base} ${String(number)}`;
    used.add(name.toLocaleLowerCase("es"));
    return { id: newId(), name, references: [...group.references] };
  });
}
