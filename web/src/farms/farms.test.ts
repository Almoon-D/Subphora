// Copyright (c) 2026 Almoon-D. All rights reserved.
import { describe, expect, it } from "vitest";

import {
  deleteFarm,
  type Farm,
  farmArea,
  farmFromForm,
  fetchFarms,
  type Grouping,
  groupReferences,
  proposedFarms,
  readReferences,
  saveFarm,
  withParcel,
} from "./farms.ts";

const ID = "0b9f4c1e-6d2a-4f3b-9c8e-1a2b3c4d5e6f";
const A = "35029A03200314";
const B = "35029A03200313";

function answering(status: number, body: string, seen: Request[] = []): typeof fetch {
  return (input, init) => {
    seen.push(new Request(new URL(input instanceof Request ? input.url : input.toString(), "https://test"), init));
    return Promise.resolve(new Response(body === "" ? null : body, { status, headers: { "content-type": "application/json" } }));
  };
}

describe("references pasted as text", () => {
  it("reads one per line or separated by commas, once each, full ones as their parcel", () => {
    const pasted = `${A}\n 35029a032 00313 0000HP ;${A}, 7279701NH3477G\n\n`;
    expect(readReferences(pasted)).toEqual({ references: [A, B, "7279701NH3477G"], rejected: [] });
  });

  it("returns what is not a reference apart, as typed", () => {
    expect(readReferences(`${A}\nmi cortijo\n12345`)).toEqual({ references: [A], rejected: ["mi cortijo", "12345"] });
  });
});

describe("a farm's form", () => {
  it("makes a farm with a trimmed name", () => {
    expect(farmFromForm(ID, "  El Olivar ", `${A}\n${B}`)).toEqual({
      ok: true,
      farm: { id: ID, name: "El Olivar", references: [A, B] },
    });
  });

  it("asks for a name, then for references, and names the wrong pieces", () => {
    expect(farmFromForm(ID, " ", A)).toEqual({ ok: false, problem: "name", rejected: [] });
    expect(farmFromForm(ID, "x", "")).toEqual({ ok: false, problem: "references", rejected: [] });
    expect(farmFromForm(ID, "x", `${A}\nzzz`)).toEqual({ ok: false, problem: "references", rejected: ["zzz"] });
  });

  it("adds a parcel once", () => {
    const farm: Farm = { id: ID, name: "x", references: [A] };
    expect(withParcel(farm, B).references).toEqual([A, B]);
    expect(withParcel(farm, A)).toBe(farm);
  });
});

describe("the farms a grouping proposes", () => {
  const grouping: Grouping = {
    groups: [
      { references: [A, B], area_m2: 10, municipalities: ["TINAJO"] },
      { references: ["7279701NH3477G"], area_m2: 5, municipalities: ["SANTIAGO DE COMPOSTELA"] },
    ],
    unresolved: [],
    gap_m: 12,
    basis: "adjacency",
    owner: "not_evaluated",
  };

  it("are named in order after the names already used", () => {
    const farms = proposedFarms(grouping, ["finca 1", "Cortijo"], "Finca");
    expect(farms.map((f) => f.name)).toEqual(["Finca 2", "Finca 3"]);
    expect(farms.map((f) => f.references)).toEqual([[A, B], ["7279701NH3477G"]]);
    expect(new Set(farms.map((f) => f.id)).size).toBe(2);
  });
});

describe("the farms' calls", () => {
  it("list, save, open and delete under /api/farms", async () => {
    const seen: Request[] = [];
    const farm: Farm = { id: ID, name: "x", references: [A] };
    await fetchFarms(answering(200, '{"farms": []}', seen));
    await saveFarm(farm, answering(201, JSON.stringify({ farm, created: true }), seen));
    await farmArea(ID, answering(200, "{}", seen));
    expect(await deleteFarm(ID, answering(204, "", seen))).toEqual({ ok: true, body: undefined });
    await groupReferences([A], answering(200, "{}", seen));
    expect(seen.map((r) => `${r.method} ${new URL(r.url).pathname}`)).toEqual([
      "GET /api/farms",
      `PUT /api/farms/${ID}`,
      `GET /api/farms/${ID}/area`,
      `DELETE /api/farms/${ID}`,
      "POST /api/farms/group",
    ]);
    expect(await seen[1]?.json()).toEqual(farm);
    expect(await seen[4]?.json()).toEqual({ references: [A] });
  });

  it("say which parcel failed and why", async () => {
    const body = { code: "parcel_failed", detail: "d", reference: A, lookup: "parcel_not_found" };
    expect(await farmArea(ID, answering(404, JSON.stringify(body)))).toEqual({
      ok: false,
      failure: "parcel_failed",
      detail: "d",
      reference: A,
      lookup: "parcel_not_found",
    });
  });

  it("read an unknown code, a broken body or no network as such", async () => {
    const unknown = await fetchFarms(answering(500, '{"code": "boom"}'));
    const broken = await fetchFarms(answering(200, "not json"));
    const offline = await fetchFarms(() => Promise.reject(new Error("offline")));
    expect([unknown, broken, offline].map((a) => (a.ok ? "ok" : a.failure))).toEqual([
      "unexpected",
      "unexpected",
      "network",
    ]);
  });
});
