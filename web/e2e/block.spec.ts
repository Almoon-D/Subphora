// Copyright (c) 2026 Almoon-D. All rights reserved.
// The block of ground under an area (decision 0051) in a real browser against a mocked API:
// it opens over the whole screen saying it is an estimate, draws its cells in 3D (software
// WebGL) by their most probable composition or by their unit, sets the water or one material
// apart from the rest (decision 0075) with textures for how well the estimate holds (0077), cuts from the north, shows the water table "if the trend
// continues" as a scenario, explains a tapped cell, fits a phone, and says why when refused.
import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

import type { SubsurfaceBlock } from "../src/api.ts";
import { askedWhere, openTab } from "./support.ts";

const fixture = (name: string) => readFileSync(new URL(`fixtures/${name}`, import.meta.url), "utf-8");
const MAP = fixture("map.json");
const POINT = JSON.parse(fixture("area-point-daimiel.json")) as Record<string, unknown>;
const DAIMIEL = fixture("parcel-daimiel.json");
const BLOCK = fixture("block-daimiel.json");
const PARSED = JSON.parse(BLOCK) as SubsurfaceBlock;
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);

async function mockApi(page: Page, block: { status: number; body: string }): Promise<string[]> {
  const asked: string[] = [];
  await page.route("**/api/map", (route) => route.fulfill({ contentType: "application/json", body: MAP }));
  await page.route("**/api/national", (route) => route.fulfill({ status: 500, contentType: "application/json", body: "{}" }));
  await page.route("**/api/legal?*", (route) => route.fulfill({ status: 500, contentType: "application/json", body: "{}" }));
  await page.route("**/api/parcel", (route) => route.fulfill({ contentType: "application/json", body: DAIMIEL }));
  await page.route("**/api/parcel/*/layers/*", (route) => route.fulfill({ contentType: "image/png", body: PNG }));
  await page.route("**/api/parcel/*/past-water", (route) => route.fulfill({ status: 404, contentType: "application/json", body: "{}" }));
  await page.route("**/api/parcel/*/block", (route) => {
    asked.push(new URL(route.request().url()).pathname);
    return route.fulfill({ status: block.status, contentType: "application/json", body: block.body });
  });
  await page.route(/^https:\/\//, (route) => route.fulfill({ contentType: "image/png", body: PNG }));
  return asked;
}

async function openBlock(page: Page): Promise<void> {
  await page.addInitScript((session) => {
    window.sessionStorage.setItem("subphora.session-areas", session);
  }, JSON.stringify({ areas: [POINT], selected: 0 }));
  await page.goto("/");
  await askedWhere(page);
  await (await openTab(page, "Debajo")).getByRole("button", { name: "Ver el subsuelo en 3D" }).click();
}

const dialog = (page: Page) => page.getByRole("dialog", { name: "Subsuelo de la parcela en 3D" });

test("the block opens as an estimate, cuts, shows the water scenario and explains a tap", async ({ page }) => {
  const asked = await mockApi(page, { status: 200, body: BLOCK });
  await openBlock(page);
  await expect(dialog(page)).toHaveAttribute("data-state", "loaded");
  expect(new Set(asked)).toEqual(new Set([`/api/parcel/${PARSED.area_id}/block`]));
  await expect(dialog(page).getByRole("note")).toContainText("Estimación, no una medida");
  await expect(dialog(page)).toContainText("entre columnas no se rellena nada");
  await expect(dialog(page).getByRole("button", { name: "Gravas y arenas" })).toBeVisible();
  const legend = dialog(page).locator(".block-legend").last();
  await expect(legend).toContainText("Otros pozos");
  await expect(legend).toContainText("Edificio");
  const view = dialog(page).locator("[data-block-view]");
  if ((await view.getAttribute("data-block-view")) === "unavailable") {
    await expect(view).toContainText("3D no disponible");
    return;
  }
  const rows = PARSED.columns[0]?.units.length ?? 0;
  await expect(view).toHaveAttribute("data-block-cells", String(PARSED.columns.length * rows));

  // Cutting from the north leaves the southern half of the rows.
  const north = dialog(page).getByLabel("Cortar desde el norte");
  await north.fill(String(Math.floor(PARSED.rows_y / 2) - 1));
  await expect(view).toHaveAttribute("data-block-cells", String((PARSED.columns.length / 2) * rows));

  // The water table in 20 years is a scenario, said as such.
  const water = dialog(page).locator("[data-block-water]");
  await expect(water).toContainText("Estimado en");
  await dialog(page).getByLabel("En 20 años si sigue la tendencia").check();
  await expect(water).toContainText("No es una predicción");

  // And how low it would be in a drought.
  await dialog(page).getByLabel("En una sequía fuerte").check();
  await expect(water).toContainText("peor momento registrado");

  // A tap on the block picks a cell and says what it is and how deep.
  const box = await view.boundingBox();
  if (!box) {
    throw new Error("the view has no box");
  }
  await page.mouse.click(box.x + box.width / 2, box.y + box.height * 0.6);
  const picked = dialog(page).locator("[data-block-picked]");
  await expect(picked).toBeVisible();
  await expect(picked).toContainText("bajo el suelo");
  await expect(picked).toContainText("En una sequía fuerte: agua a unos");

  // Only what is known: the same cell by its unit, and the units to choose from.
  await dialog(page).getByLabel("Solo lo conocido (mapa geológico)").check();
  await expect(picked).not.toHaveAttribute("data-block-picked", "composition");
  for (const unit of PARSED.units) {
    await expect(dialog(page).getByRole("button", { name: unit.label ?? "", exact: true })).toBeVisible();
  }
  const cellsOf = async (name: string) => Number(await view.getAttribute(name));
  expect((await cellsOf("data-block-cells")) + (await cellsOf("data-block-rest"))).toBe((PARSED.columns.length / 2) * rows);

  await dialog(page).getByRole("button", { name: "Cerrar" }).click();
  await expect(dialog(page)).toHaveCount(0);
});

test("the water or one material is set apart from the rest", async ({ page }) => {
  await mockApi(page, { status: 200, body: BLOCK });
  await openBlock(page);
  const view = dialog(page).locator("[data-block-view]");
  const choose = (name: string) => dialog(page).getByRole("button", { name, exact: true });
  await choose("Gravas y arenas").click();
  await expect(choose("Gravas y arenas")).toHaveAttribute("aria-pressed", "true");
  await expect(dialog(page).locator("[data-material]")).toContainText(/suele dar agua.*Aparece entre 0\sm y \d+\sm bajo el suelo/);
  await choose("Agua").click();
  await expect(dialog(page).locator('[data-water="drawn"]')).toContainText("El agua no es una capa aparte");
  if ((await view.getAttribute("data-block-view")) === "unavailable") {
    return;
  }
  const count = async (name: string) => Number(await view.getAttribute(name));
  const now = await count("data-block-cells");
  expect(now).toBeGreaterThan(0);
  expect(await count("data-block-rest")).toBeGreaterThan(0);
  // In a drought there is less of it.
  await dialog(page).getByLabel("En una sequía fuerte").check();
  await expect.poll(() => count("data-block-cells")).toBeLessThan(now);
  // And by the map's units a material of the other list is no longer the one chosen.
  await choose("Gravas y arenas").click();
  await dialog(page).getByLabel("Solo lo conocido (mapa geológico)").check();
  await expect(choose("Todo")).toHaveAttribute("aria-pressed", "true");
});

test("what is doubtful looks so, and can be hidden", async ({ page }) => {
  // A drawing that the graphics card refuses only says so in the console.
  const refused: string[] = [];
  page.on("console", (message) => {
    if (/THREE|shader/i.test(message.text()) && message.type() === "error") {
      refused.push(message.text());
    }
  });
  await mockApi(page, { status: 200, body: BLOCK });
  await openBlock(page);
  await expect(dialog(page)).toContainText("lo liso acierta al menos el 75 % de las veces; la red, entre el 50 % y el 75 %; las rayas, menos del 50 %");
  const view = dialog(page).locator("[data-block-view]");
  const hide = dialog(page).getByLabel("Ocultar lo dudoso");
  if ((await view.getAttribute("data-block-view")) !== "unavailable") {
    const legend = dialog(page).getByRole("list", { name: "Cómo de fiable es la estimación" });
    await expect(legend).toHaveText(/Dudoso\s*Intermedio\s*Fiable/);
    const { columns, min_right } = PARSED.composition;
    const doubtful = columns.flatMap((c) => c?.right ?? []).filter((right) => right < min_right).length;
    expect(doubtful).toBeGreaterThan(0);
    await hide.check();
    await expect(view).toHaveAttribute("data-block-rest", String(doubtful));
    await hide.uncheck();
    await expect(view).toHaveAttribute("data-block-rest", "0");
  }
  expect(refused).toEqual([]);
  // The map's units are no such estimate: no texture to explain and nothing doubtful to hide.
  await dialog(page).getByLabel("Solo lo conocido (mapa geológico)").check();
  await expect(hide).toHaveCount(0);
});

test("without a water level the water is said to be unknown", async ({ page }) => {
  const dry = { ...PARSED, columns: PARSED.columns.map((c) => ({ ...c, water: { ...c.water, state: "unknown", reason: "not_imported", elevation_m: null, low_m: null, high_m: null } })) };
  await mockApi(page, { status: 200, body: JSON.stringify(dry) });
  await openBlock(page);
  await dialog(page).getByRole("button", { name: "Agua", exact: true }).click();
  await expect(dialog(page).locator('[data-water="unknown"]')).toContainText("no se sabe a qué profundidad está el agua");
});

test("on a phone the block sits above its controls", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, serviceWorkers: "block", locale: "es-ES" });
  const page = await context.newPage();
  await mockApi(page, { status: 200, body: BLOCK });
  await openBlock(page);
  await expect(dialog(page)).toHaveAttribute("data-state", "loaded");
  const stage = await dialog(page).locator(".block-stage").boundingBox();
  const side = await dialog(page).locator(".block-side").boundingBox();
  expect(stage && side && stage.width > 300 && side.y >= stage.y + stage.height - 1).toBe(true);
  await context.close();
});

test("a refused block says why and can be asked again", async ({ page }) => {
  const asked = await mockApi(page, { status: 422, body: '{"code":"too_large","detail":"too wide"}' });
  await openBlock(page);
  await expect(dialog(page)).toHaveAttribute("data-state", "failed");
  await expect(dialog(page).getByRole("alert")).toContainText("demasiado grande para el bloque");
  const before = asked.length;
  await dialog(page).getByRole("button", { name: "Volver a intentarlo" }).click();
  await expect.poll(() => asked.length).toBe(before + 1);
});
