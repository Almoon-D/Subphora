// Copyright (c) 2026 Almoon-D. All rights reserved.
// The way to the water map on a phone, by the bar under the map alone and without scrolling
// the panel: a tapped point is offered, its map runs, its result shows with its confidence,
// a tap on the colours is answered there, and the details open. A refused point says why.
import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

const fixture = (name: string) => readFileSync(new URL(`fixtures/${name}`, import.meta.url), "utf-8");
const POINT = fixture("area-point-daimiel.json");
const TOWN = fixture("area-daimiel.json");
const DONE = fixture("parcel-daimiel.json");
const QUEUED = JSON.parse(fixture("parcel-queued.json")) as { job: Record<string, unknown> };
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);

test.use({ viewport: { width: 393, height: 659 }, hasTouch: true, isMobile: true });

/** The API; `finish` lets the job end, so that the wait can be seen. */
async function mockApi(page: Page, point: { status: number; body: string }) {
  let done = false;
  const json = { contentType: "application/json" };
  const queued = JSON.stringify({ ...QUEUED, job: { ...QUEUED.job, poll_after_s: 0.05 } });
  await page.route("**/api/map", (route) => route.fulfill({ ...json, body: fixture("map.json") }));
  await page.route("**/api/national", (route) => route.fulfill({ status: 500, ...json, body: "{}" }));
  await page.route("**/api/legal?*", (route) => route.fulfill({ ...json, body: fixture("legal-daimiel.json") }));
  await page.route("**/api/aoi/point?*", (route) => route.fulfill({ ...point, ...json }));
  await page.route("**/api/parcel", (route) => route.fulfill({ status: 202, ...json, body: queued }));
  await page.route(/\/api\/parcel\/[0-9a-f]{16}$/, (route) => route.fulfill({ ...json, body: done ? DONE : queued }));
  await page.route("**/api/parcel/*/layers/*", (route) => route.fulfill({ contentType: "image/png", body: PNG }));
  await page.route("**/api/parcel/*/explain?*", (route) =>
    route.fulfill({ ...json, body: fixture("explain-parcel-daimiel.json") }),
  );
  await page.route("**/api/parcel/*/soil?*", (route) => route.fulfill({ ...json, body: fixture("soil-daimiel.json") }));
  await page.route("**/api/parcel/*/block", (route) => route.fulfill({ ...json, body: fixture("block-daimiel.json") }));
  await page.route("**/api/parcel/*/past-water", (route) =>
    route.fulfill({ ...json, body: fixture("past-water-daimiel.json") }),
  );
  await page.route(/^https:\/\//, (route) => route.fulfill({ contentType: "image/png", body: PNG }));
  return {
    finish: () => {
      done = true;
    },
  };
}

async function openWith(page: Page, area: string): Promise<void> {
  await page.addInitScript((session) => {
    window.sessionStorage.setItem("subphora.session-areas", session);
  }, `{"areas":[${area}],"selected":0}`);
  await page.goto("/");
}

const bar = (page: Page) => page.locator(".next-step");

/** Tap a point beside the selected one, until the map has loaded and takes it. */
async function tapBeside(page: Page): Promise<void> {
  await expect(async () => {
    await tapMap(page, 60, 30);
    await expect(bar(page).getByRole("button", { name: "Estudiar el agua aquí" })).toBeVisible({ timeout: 1000 });
  }).toPass();
  await bar(page).getByRole("button", { name: "Estudiar el agua aquí" }).tap();
}

/** Tap the map off its centre, where the selected point is marked. */
async function tapMap(page: Page, dx: number, dy: number): Promise<void> {
  const box = await page.locator(".map").boundingBox();
  if (!box) {
    throw new Error("the map is not drawn");
  }
  await page.touchscreen.tap(box.x + box.width / 2 + dx, box.y + box.height / 2 + dy);
}

test("the bar under the map leads from a tap to the water map", async ({ page }) => {
  const api = await mockApi(page, { status: 200, body: POINT });
  await openWith(page, POINT);
  // A chosen point can be studied at once; another one tapped is offered instead.
  await expect(bar(page).getByRole("button", { name: "Estudiar el agua de esta zona" })).toBeInViewport();
  await tapBeside(page);
  await expect(bar(page)).toContainText("Suele tardar unos minutos");
  // A tap while waiting changes nothing: neither the wait nor, later, the result.
  await tapMap(page, 20, 20);
  await expect(bar(page)).toContainText("Suele tardar unos minutos");
  api.finish();
  await expect(bar(page)).toHaveAttribute("data-next", "done");
  // The index never without its confidence, nor its colours without what they mean.
  await expect(bar(page).locator(".score")).toContainText("Índice 0,70");
  await expect(bar(page).locator(".score")).toContainText("Confianza");
  await expect(bar(page)).toContainText("Peor");
  await expect(bar(page)).toContainText("Mejor");
  await expect(bar(page)).toContainText("Toca los colores");
  await expect(bar(page)).toBeInViewport({ ratio: 1 });
  await tapMap(page, 20, 20);
  await expect(bar(page)).toContainText("Profundidad del agua: unos");
  await expect(bar(page).locator(".score")).toContainText("Confianza");
  // The 3D block is there too, once there is a map.
  await bar(page).getByRole("button", { name: "Debajo en 3D" }).tap();
  const block = page.getByRole("dialog", { name: "Subsuelo de la parcela en 3D" });
  await expect(block).toBeVisible();
  await block.getByRole("button", { name: "Cerrar" }).tap();
  await expect(block).toHaveCount(0);
  await bar(page).getByRole("button", { name: "Ver detalles" }).tap();
  await expect(page.getByRole("heading", { name: "En el punto tocado" })).toBeInViewport();
});

test("a town is the way there: the bar asks to come closer and tap", async ({ page }) => {
  await mockApi(page, { status: 200, body: POINT });
  await openWith(page, TOWN);
  await expect(bar(page)).toContainText("acerca el mapa hasta ver tu parcela");
  await expect(bar(page).getByRole("button")).toHaveCount(0);
});

test("a tapped point that cannot be studied says why, in view", async ({ page }) => {
  await mockApi(page, { status: 422, body: '{"code":"outside_country"}' });
  await openWith(page, POINT);
  await tapBeside(page);
  await expect(page.getByRole("alert")).toBeInViewport();
  await expect(bar(page).getByRole("button")).toHaveCount(0);
});
