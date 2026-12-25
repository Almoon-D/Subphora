// Copyright (c) 2026 Almoon-D. All rights reserved.
// The block of ground under an area (decision 0051) in a real browser against a mocked API:
// it opens over the whole screen saying it is an estimate, draws its cells in 3D (software
// WebGL) by their most probable composition or by their unit, cuts from the north, shows the water table "if the trend continues"
// as a scenario, explains a tapped cell, fits a phone, and says why when it is refused.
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
  const legend = dialog(page).locator(".block-legend");
  await expect(legend).toContainText("Gravas y arenas");
  await expect(legend).toContainText("suele dar agua");
  await expect(dialog(page).locator(".foundation")).toContainText("sondeos reales de la zona");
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

  // A tap on the block picks a cell and says what it is, how deep and how sure.
  const box = await view.boundingBox();
  if (!box) {
    throw new Error("the view has no box");
  }
  await page.mouse.click(box.x + box.width / 2, box.y + box.height * 0.6);
  const picked = dialog(page).locator("[data-block-picked]");
  await expect(picked).toBeVisible();
  await expect(picked).toContainText("bajo el suelo");
  await expect(picked).toContainText("En una sequía fuerte: agua a unos");
  await expect(picked).toContainText(/Acierta unas \d de cada 10 veces/);

  // Only what is known: the same cell by its unit and the evidence behind it.
  await dialog(page).getByLabel("Solo lo conocido (mapa geológico)").check();
  await expect(picked).toContainText(/confianza|los datos solo llegan/);
  for (const unit of PARSED.units) {
    await expect(legend).toContainText(unit.label ?? "");
  }
  await expect(view).toHaveAttribute("data-block-cells", String((PARSED.columns.length / 2) * rows));

  await dialog(page).getByRole("button", { name: "Cerrar" }).click();
  await expect(dialog(page)).toHaveCount(0);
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
