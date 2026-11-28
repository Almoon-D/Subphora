// Copyright (c) 2026 Almoon-D. All rights reserved.
// AEMET's recent rainfall in a real browser against a mocked API: the layer switched on
// with its legend, and a tap on a station that reads its year against the normal.
import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

const fixture = (name: string) => readFileSync(new URL(`fixtures/${name}`, import.meta.url), "utf-8");
const MAP = JSON.parse(fixture("map.json")) as Record<string, unknown>;
const RAINFALL = fixture("rainfall.json");
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);
// Madrid Retiro, the compared station of rainfall.json, at the centre of the view.
const RETIRO = { longitude: -3.6778, latitude: 40.4114, zoom: 12 };

async function mockApi(page: Page, rainfall: string | null): Promise<void> {
  await page.route("**/api/map", (route) =>
    route.fulfill({ contentType: "application/json", body: JSON.stringify({ ...MAP, initial_view: RETIRO }) }),
  );
  await page.route("**/api/national", (route) => route.fulfill({ status: 500, contentType: "application/json", body: "{}" }));
  await page.route("**/api/national/rainfall", (route) =>
    rainfall === null
      ? route.fulfill({ status: 500, contentType: "application/json", body: "{}" })
      : route.fulfill({ contentType: "application/json", body: rainfall }),
  );
  await page.route(/^https:\/\//, (route) => route.fulfill({ contentType: "image/png", body: PNG }));
}

const map = (page: Page) => page.locator(".map");
const panel = (page: Page) => page.locator("fieldset.rainfall");

test("the rainfall layer switches on with its legend, and a tap reads the station", async ({ page }) => {
  await mockApi(page, RAINFALL);
  await page.goto("/");
  await expect(panel(page)).toHaveAttribute("data-built", "true");
  await expect(panel(page)).toContainText("no entra en el índice ni se interpola");
  await expect(map(page)).toHaveAttribute("data-rainfall", "");
  const item = panel(page).locator('[data-layer="rainfall-recent"]');
  await item.getByRole("checkbox").check();
  await expect(map(page)).toHaveAttribute("data-rainfall", "2");
  await expect(item.locator('[data-legend="rainfall-recent"]')).toContainText("90 – 110 %");
  await expect(item).toContainText("2 estaciones comparadas, 0 sin media propia, 0 con meses sin dato");
  await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText("© AEMET");

  const box = await map(page).boundingBox();
  if (!box) {
    throw new Error("the map has no box");
  }
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  const station = page.locator('.info [data-station="3195"]');
  await expect(station).toHaveAttribute("data-state", "compared");
  await expect(station).toContainText("MADRID, RETIRO");
  await expect(station).toContainText("460,3 mm");
  await expect(station).toContainText("416,8 mm");
  await expect(station).toContainText("Media de la estación (30 años)");
});

test("without the layer the panel says how to build it, and a failed read says so", async ({ page }) => {
  const notBuilt = JSON.stringify({ ...(JSON.parse(RAINFALL) as object), built: false, layer: null });
  await mockApi(page, notBuilt);
  await page.goto("/");
  await expect(panel(page)).toContainText("subphora national rainfall");
  await page.unroute("**/api/national/rainfall");
  await mockApi(page, null);
  await page.reload();
  await expect(panel(page)).toContainText("no se ha podido leer");
});
