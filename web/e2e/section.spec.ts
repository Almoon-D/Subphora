// Copyright (c) 2026 Almoon-D. All rights reserved.
// Drawing a cross-section's line and reading its section, in a real browser against a
// mocked API: the most probable composition with its label, what a borehole at the marked
// place would cross and a real one's log; "only what is known", with the "interpretation"
// label, the vertical exaggeration, the legend and what a tap explains; a line through a
// tapped point turned and lengthened; and a line the server refuses.
import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

import type { CrossSection } from "../src/api.ts";
import { frameOf, verticalRange } from "../src/section/section.ts";
import { openMenu, openTab, tapMap } from "./support.ts";

const fixture = (name: string) => readFileSync(new URL(`fixtures/${name}`, import.meta.url), "utf-8");
const MAP = fixture("map.json");
const SECTION = fixture("section-daimiel.json");
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);
const VIEW = { longitude: -3.61, latitude: 39.07, zoom: 13 };

interface Asked {
  lines: { start: number[]; end: number[] }[];
  taps: number;
}

async function mockEverything(page: Page, answer: { status: number; body: string } = { status: 200, body: SECTION }) {
  const asked: Asked = { lines: [], taps: 0 };
  const map = { ...(JSON.parse(MAP) as object), initial_view: VIEW };
  await page.route("**/api/map", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(map) }));
  await page.route("**/api/layers/*/info?*", (route) => {
    asked.taps += 1;
    return route.fulfill({ status: 404, contentType: "application/json", body: '{"code":"no_feature_info"}' });
  });
  await page.route("**/api/section", (route) => {
    asked.lines.push(route.request().postDataJSON() as { start: number[]; end: number[] });
    return route.fulfill({ status: answer.status, contentType: "application/json", body: answer.body });
  });
  for (const host of ["https://www.ign.es/**", "https://ovc.catastro.meh.es/**"]) {
    await page.route(host, (route) => route.fulfill({ contentType: "image/png", body: PNG }));
  }
  return asked;
}

async function drawLine(page: Page): Promise<void> {
  await expect(page.locator(".map")).toHaveAttribute("data-base", "pnoa");
  await openMenu(page, "Dibujar un corte");
  await expect(page.getByText("Toca el mapa en el inicio y en el final del corte: una línea recta de 100 m a 5.000 m.")).toBeVisible();
  await tapMap(page, -150, 0);
  await expect(page.locator(".map")).toHaveAttribute("data-draft", "line:1");
  await tapMap(page, 150, 0);
}

/** Click the section's drawing at a distance along the line and a depth below the ground
 * of the column there. */
async function clickSection(page: Page, distance: number, depth: number): Promise<void> {
  const section = JSON.parse(SECTION) as CrossSection;
  const column = section.columns.reduce((best, c) =>
    Math.abs(c.distance_m - distance) < Math.abs(best.distance_m - distance) ? c : best,
  );
  const { bottom, top } = verticalRange(section);
  const svg = page.locator(".section-svg");
  const [, , drawn] = (await svg.getAttribute("viewBox"))?.split(" ") ?? [];
  const FRAME = frameOf(Number(drawn));
  const elevation = (column.ground_m ?? 0) - depth;
  const plotW = FRAME.width - FRAME.left - FRAME.right;
  const plotH = FRAME.height - FRAME.top - FRAME.bottom;
  const x = FRAME.left + (column.distance_m / section.length_m) * plotW;
  const y = FRAME.top + ((top - elevation) / (top - bottom)) * plotH;
  await svg.scrollIntoViewIfNeeded();
  const box = await svg.boundingBox();
  if (!box) {
    throw new Error("the section has no size");
  }
  await page.mouse.click(box.x + (x / FRAME.width) * box.width, box.y + (y / FRAME.height) * box.height);
}

test("a drawn line shows its most probable composition, and what is known apart", async ({ page }) => {
  const asked = await mockEverything(page);
  await page.goto("/");
  await drawLine(page);

  const sheet = page.locator(".section-sheet");
  await expect(sheet.getByRole("heading", { name: "Qué hay debajo" })).toBeVisible();
  await expect(sheet.locator(".section-stamp")).toHaveText("ESTIMACIÓN");
  await expect(sheet.locator("[data-group]").first()).toBeAttached();
  await expect(sheet.locator('[data-logged="true"]')).toHaveCount(2);
  await expect(sheet.locator("[data-contact]")).toHaveCount(0);

  // What a borehole at the marked place would most probably cross, and how often it is so.
  const drilled = sheet.locator(".drilled");
  await expect(drilled.locator("li").first()).toContainText("Gravas y arenas");
  await expect(drilled.locator("li").first()).toContainText("suele dar agua");
  await expect(drilled.locator("li").first()).toContainText(/Acierta unas \d de cada 10 veces/);
  await expect(sheet.locator(".foundation")).toContainText("Es una estimación por tramos de 10 m, no una medida");

  // How the water usually lies in that material, and how low it would go in a drought.
  await expect(drilled).toContainText("En una sequía fuerte, a unos");
  await expect(drilled.locator("[data-flow]")).toContainText("Cómo está el agua ahí:");
  await expect(sheet.locator(".section-drought").first()).toBeAttached();
  await expect(sheet.locator(".section-legend")).toContainText("Hasta dónde bajaría el agua en una sequía fuerte");

  // A tap marks another place and the stretch it fell on; one on the borehole, its log.
  await clickSection(page, 800, 15);
  await expect(drilled.locator('[aria-current="true"]')).toContainText("Gravas y arenas");
  const well = (JSON.parse(SECTION) as CrossSection).boreholes[0];
  await clickSection(page, well?.distance_m ?? 0, 60);
  await expect(sheet.locator(".real-log")).toContainText("40 a 90 m Arcillas");

  // Only what is known: the interpretation of the map, unknown below its evidence.
  await sheet.getByRole("button", { name: "Solo lo conocido" }).click();
  await expect(sheet.locator(".section-stamp")).toHaveText("INTERPRETACIÓN");
  await expect(sheet.getByText(/Exageración vertical ×/)).toBeVisible();
  for (const unit of ["Calizas", "Margas", "Areniscas"]) {
    await expect(sheet.locator(".section-legend").getByText(unit)).toBeVisible();
  }
  await expect(sheet.locator('rect[data-state="unknown"]').first()).toBeAttached();
  await expect(sheet.locator('[data-contact="projected"]')).toHaveCount(1);
  await expect(sheet.locator("[data-fault]")).toHaveCount(1);
  await expect(sheet.locator("[data-borehole]")).toHaveCount(2);

  // The line went west to east, through the view's centre; drawing it was not a tap.
  expect(asked.lines).toHaveLength(1);
  const [line] = asked.lines;
  expect(line?.start[0]).toBeLessThan(VIEW.longitude);
  expect(line?.end[0]).toBeGreaterThan(VIEW.longitude);
  expect(asked.taps).toBe(0);
  await expect(page.locator(".map")).toHaveAttribute("data-draft", "");

  // A tap 15 m under the ground near the start: Calizas, with its confidence explained.
  await clickSection(page, 40, 15);
  const explained = sheet.locator(".section-explain");
  await expect(explained).toContainText("Calizas");
  await expect(explained).toContainText(/Confianza \d+ %/);
  await expect(explained).toContainText("Profundidad: factor");

  // A tap at the bottom of the section: unknown, not extrapolated.
  await clickSection(page, 300, 290);
  await expect(explained).toContainText("Desconocido");

  if (process.env.SECTION_SCREENSHOT) {
    await page.screenshot({ path: process.env.SECTION_SCREENSHOT, fullPage: true });
  }
  await sheet.getByRole("button", { name: "Cerrar" }).click();
  await expect(sheet).toHaveCount(0);
});

test("on a phone, a place's section takes the screen, turns and lengthens", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 393, height: 659 }, hasTouch: true, isMobile: true, serviceWorkers: "block", locale: "es-ES" });
  const page = await context.newPage();
  const asked = await mockEverything(page);
  await page.addInitScript((session) => {
    window.sessionStorage.setItem("subphora.session-areas", session);
  }, `{"areas":[${fixture("area-point-daimiel.json")}],"selected":0}`);
  await page.goto("/");
  await (await openTab(page, "Debajo")).getByRole("button", { name: /^Qué hay debajo/ }).tap();
  const sheet = page.locator(".section-sheet");
  await expect(sheet.locator(".section-svg")).toBeInViewport({ ratio: 1 });
  await expect(page.locator(".sheet")).toBeHidden();
  const long = ({ start, end }: { start: number[]; end: number[] }) => (end[0] ?? 0) - (start[0] ?? 0);
  const [first] = asked.lines;
  expect(first && first.start[1]?.toFixed(4)).toBe(first?.end[1]?.toFixed(4)); // west to east

  await sheet.getByRole("button", { name: "Más largo" }).tap();
  await expect.poll(() => asked.lines.length).toBe(2);
  await expect(sheet.locator(".section-line")).toContainText("2.000 m");
  const [, second] = asked.lines;
  expect(first && second && long(second) / long(first)).toBeCloseTo(2, 3);

  await sheet.getByRole("button", { name: "Girar" }).tap();
  await expect.poll(() => asked.lines.length).toBe(3);
  const third = asked.lines[2];
  expect(third && (third.start[1] ?? 0) - (third.end[1] ?? 0)).toBeGreaterThan(0.01); // to the south-east
  await sheet.getByRole("button", { name: "Más largo" }).tap();
  await expect(sheet.getByRole("button", { name: "Más largo" })).toBeDisabled();

  await sheet.getByRole("button", { name: "Cerrar" }).tap();
  await expect(page.locator(".sheet")).toBeVisible();
  await context.close();
});

test("a line the server refuses explains itself", async ({ page }) => {
  await mockEverything(page, { status: 422, body: '{"code":"too_long","detail":"the line is 9000 m"}' });
  await page.goto("/");
  await drawLine(page);
  await expect(page.locator(".section-sheet").getByRole("alert")).toHaveText(
    "La línea es demasiado larga: el corte admite hasta 5.000 m.",
  );
});
