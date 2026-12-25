// Copyright (c) 2026 Almoon-D. All rights reserved.
// The way to the answer on a phone: from a town to its parcels, a tap that chooses the whole
// parcel, the wait, where to start and why, a tap compared with the rest, and the walk to
// the first spot; what a tap does where there is no parcel, or beyond the land chosen; and
// the sheet's three heights.
import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

import { freeMap, land, openMenu, openTab } from "./support.ts";

const fixture = (name: string) => readFileSync(new URL(`fixtures/${name}`, import.meta.url), "utf-8");
const POINT = fixture("area-point-daimiel.json");
const TOWN = fixture("area-daimiel.json");
const PARCEL = fixture("area-parcel-daimiel.json");
const DONE = fixture("parcel-daimiel.json");
const QUEUED = JSON.parse(fixture("parcel-queued.json")) as { job: Record<string, unknown> };
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);

const JSON_TYPE = { contentType: "application/json" };
const NOWHERE = { status: 404, body: '{"code":"not_found","source":"sigpac-queries"}' };

test.use({ viewport: { width: 393, height: 659 }, hasTouch: true, isMobile: true });

/** The API; `finish` lets the job end, so that the wait can be seen. */
async function mockApi(page: Page, parcel: { status: number; body: string } = { status: 200, body: PARCEL }) {
  let done = false;
  const json = JSON_TYPE;
  const queued = JSON.stringify({ ...QUEUED, job: { ...QUEUED.job, poll_after_s: 0.05 } });
  await page.route("**/api/map", (route) => route.fulfill({ ...json, body: fixture("map.json") }));
  await page.route("**/api/national", (route) => route.fulfill({ status: 500, ...json, body: "{}" }));
  await page.route("**/api/legal?*", (route) => route.fulfill({ ...json, body: fixture("legal-daimiel.json") }));
  await page.route("**/api/aoi/point?*", (route) => route.fulfill({ ...json, body: POINT }));
  await page.route("**/api/aoi/parcel?*", (route) => route.fulfill({ ...parcel, ...json }));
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

async function openWith(page: Page, area: string | null): Promise<void> {
  await page.addInitScript((session) => {
    window.sessionStorage.setItem("subphora.session-areas", session);
  }, `{"areas":[${area ?? ""}],"selected":${area ? "0" : "-1"}}`);
  await page.goto("/");
  await expect(page.locator(".map")).toHaveAttribute("data-base", "pnoa");
}

const guide = (page: Page) => page.locator(".guide");
const map = (page: Page) => page.locator(".map");
const sheet = (page: Page) => page.locator(".sheet");

/** Tap the free map with a finger, off its centre. */
async function tap(page: Page, dx = 0, dy = 0): Promise<void> {
  const { x, y } = await freeMap(page, dx, dy);
  await page.touchscreen.tap(x, y);
}

test("from a town to its parcels, one tap, and where to start drilling", async ({ page }) => {
  const api = await mockApi(page);
  await openWith(page, TOWN);
  // The town's parcels are one button away: nobody has to know how close is close enough.
  await expect(guide(page)).toContainText("Estás en Daimiel");
  await guide(page).getByRole("button", { name: "Ver las parcelas de aquí" }).tap();
  await expect(guide(page)).toContainText("Toca tu parcela");
  await tap(page);
  await expect(map(page)).toHaveAttribute("data-area", "sigpac_parcel:13:39:0:0:118:70");
  await expect(page.getByRole("heading", { name: "Polígono 118, parcela 70" })).toBeInViewport();
  const start = land(page).getByRole("button", { name: "Buscar dónde perforar" });
  await expect(start).toBeInViewport({ ratio: 1 });
  await start.tap();
  await expect(land(page)).toContainText("Suele tardar un par de minutos");
  // A tap while waiting changes nothing: neither the wait nor, later, the answer.
  await tap(page, 20, 20);
  await expect(page.locator(".maplibregl-marker")).toHaveCount(1);
  await expect(land(page)).toContainText("Suele tardar un par de minutos");
  api.finish();
  await expect(land(page)).toHaveAttribute("data-next", "done");
  // Where to start and why, without touching the sheet, and what the colours mean.
  const answer = land(page).locator(".answer");
  await expect(answer.getByText("Empieza por la zona 1")).toBeInViewport({ ratio: 1 });
  await expect(answer.getByText("Su terreno es el que mejor deja pasar el agua: Areniscas")).toBeInViewport();
  await expect(answer).toContainText("Azul oscuro: agua cerca de la superficie");
  // The colours of this farm alone, one touch away on the map.
  await page.getByRole("button", { name: "Esta finca" }).tap();
  await expect(answer).toContainText("Más oscuro: terreno más bajo");
  await expect(answer).toContainText("Otro color: otro tipo de terreno");
  // Its first spot: how deep, for how much, whether it is allowed, and the walk to it.
  const first = answer.getByRole("region", { name: /El primer sitio que mirar/ });
  await expect(first).toContainText(/Agua a unos\s*\d+ m/);
  await expect(first).toContainText(/Puede estar entre \d+ y \d+ m/);
  await expect(first).toContainText("Orientación, no asesoramiento legal");
  await first.getByText("Permisos: probablemente prohibido").tap();
  await expect(first.locator(".legal-status")).toContainText("Organismo competente");
  await first.getByRole("button", { name: "Llévame hasta aquí" }).tap();
  await expect(page.getByRole("heading", { name: "Destino: punto 1" })).toBeVisible();
});

test("a tap on the finished map is compared with the rest, and there is a way back", async ({ page }) => {
  const api = await mockApi(page);
  api.finish();
  await openWith(page, POINT);
  await land(page).getByRole("button", { name: "Buscar dónde perforar" }).tap();
  await expect(land(page)).toHaveAttribute("data-next", "done");
  await tap(page, 10, 10);
  const answer = land(page).locator(".answer");
  await expect(answer).toContainText("Zona 1 de 4");
  await expect(answer).toContainText("Agua a unos");
  await land(page).getByText("Todo lo que se sabe de este sitio").tap();
  await expect(land(page).getByRole("heading", { name: "En el punto tocado" })).toBeInViewport();
  await answer.getByRole("button", { name: "Ver todo el terreno" }).tap();
  await expect(answer).toContainText("Empieza por la zona 1");
  // What lies below, in 3D, once there is a map.
  await (await openTab(page, "Debajo")).getByRole("button", { name: /^Ver el subsuelo en 3D/ }).tap();
  const block = page.getByRole("dialog", { name: "Subsuelo de la parcela en 3D" });
  await expect(block).toBeVisible();
  await block.getByRole("button", { name: "Cerrar" }).tap();
  await expect(block).toHaveCount(0);
});

test("beyond the land with its map a tap offers the parcel there, and does not leave it alone", async ({ page }) => {
  const api = await mockApi(page);
  api.finish();
  await openWith(page, POINT);
  await land(page).getByRole("button", { name: "Buscar dónde perforar" }).tap();
  await expect(land(page)).toHaveAttribute("data-next", "done");
  const { x } = await freeMap(page);
  await tap(page, 8 - x, 0);
  await expect(land(page)).toContainText("Has tocado fuera de este terreno.");
  await expect(map(page)).toHaveAttribute("data-area", /^coordinates:/);
  await land(page).getByRole("button", { name: "Elegir esta parcela" }).tap();
  await expect(map(page)).toHaveAttribute("data-area", "sigpac_parcel:13:39:0:0:118:70");
});

test("where there is no parcel the point is offered, and studied when asked", async ({ page }) => {
  const api = await mockApi(page, NOWHERE);
  api.finish();
  await openWith(page, TOWN);
  await guide(page).getByRole("button", { name: "Ver las parcelas de aquí" }).tap();
  await expect(guide(page)).toContainText("Toca tu parcela");
  await tap(page);
  await expect(guide(page)).toContainText("Aquí no hay ninguna parcela.");
  await guide(page).getByRole("button", { name: "Estudiar este punto" }).tap();
  await expect(land(page)).toHaveAttribute("data-next", "done");
});

test("a parcel service that does not answer is not a place without a parcel", async ({ page }) => {
  await mockApi(page, { status: 504, body: '{"code":"upstream_timeout","source":"sigpac-queries"}' });
  await openWith(page, TOWN);
  await guide(page).getByRole("button", { name: "Ver las parcelas de aquí" }).tap();
  await expect(guide(page)).toContainText("Toca tu parcela");
  await tap(page);
  await expect(guide(page)).toContainText("No se ha podido buscar la parcela.");
  // And a point the server refuses says why.
  await page.route("**/api/aoi/point?*", (route) => route.fulfill({ status: 422, ...JSON_TYPE, body: '{"code":"outside_country"}' }));
  await guide(page).getByRole("button", { name: "Estudiar este punto" }).tap();
  await expect(page.getByRole("alert")).toContainText("Ese lugar no está en España");
});

test("with nothing chosen it says what to do, and takes the map to where you are", async ({ page, context }) => {
  await mockApi(page);
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ longitude: -3.6115, latitude: 39.0675 });
  await openWith(page, null);
  await expect(guide(page)).toContainText("¿Dónde está tu terreno?");
  await guide(page).getByRole("button", { name: "Buscar un pueblo" }).tap();
  await expect(page.getByLabel("Buscar un lugar")).toBeFocused();
  await expect(page.getByText("Un pueblo o una dirección")).toBeVisible();
  await guide(page).getByRole("button", { name: "Ir a donde estoy" }).tap();
  await expect(guide(page)).toContainText("Toca tu parcela");
});

test("a position refused is said, also with a land chosen", async ({ page }) => {
  await mockApi(page);
  await openWith(page, PARCEL);
  await page.getByRole("button", { name: "Ir a donde estoy" }).tap();
  await expect(page.getByRole("alert")).toContainText("No hay permiso para usar tu posición");
  await expect(land(page)).toBeVisible();
});

test("asking where to drill keeps the land, though another parcel was still being looked for", async ({ page }) => {
  await mockApi(page);
  let answered = false;
  await page.route("**/api/aoi/parcel?*", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    answered = true;
    await route.fulfill({ ...JSON_TYPE, body: PARCEL });
  });
  await openWith(page, fixture("area-point-daimiel.json"));
  await expect(map(page)).toHaveAttribute("data-area", /^coordinates:/);
  const { x, y } = await freeMap(page, 60, 0);
  await page.touchscreen.tap(x, y);
  await expect(land(page).getByText("Buscando la parcela…")).toBeVisible();
  await land(page).getByRole("button", { name: "Buscar dónde perforar" }).tap();
  await expect.poll(() => answered).toBe(true);
  await expect(land(page)).toHaveAttribute("data-state", "queued");
  await expect(map(page)).toHaveAttribute("data-area", /^coordinates:/);
});

test("the sheet stops at three heights, dragged or tapped, and never covers the search", async ({ page }) => {
  await mockApi(page);
  await openWith(page, POINT);
  const height = async () => (await sheet(page).boundingBox())?.height ?? 0;
  const half = await height();
  expect(half).toBeLessThanOrEqual(659 / 2 + 1);
  await page.getByRole("button", { name: "Ampliar el panel" }).tap();
  await expect(sheet(page)).toHaveAttribute("data-snap", "full");
  const search = await page.locator(".search-bar").boundingBox();
  const full = await sheet(page).boundingBox();
  expect(search && full && full.y >= search.y + search.height).toBe(true);
  // Dragged down to its first lines: the land's name stays, the map has the screen.
  const handle = await page.getByRole("button", { name: "Reducir el panel" }).boundingBox();
  const x = (handle?.x ?? 0) + (handle?.width ?? 0) / 2;
  await page.mouse.move(x, (handle?.y ?? 0) + 10);
  await page.mouse.down();
  await page.mouse.move(x, 600, { steps: 5 });
  await page.mouse.up();
  await expect(sheet(page)).toHaveAttribute("data-snap", "peek");
  expect(await height()).toBeLessThan(half);
  await expect(page.locator("#land-heading")).toBeInViewport({ ratio: 1 });
  // A page of the menu opens whole.
  await openMenu(page, "Pozos");
  await expect(sheet(page)).toHaveAttribute("data-snap", "full");
});
