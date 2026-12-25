// Copyright (c) 2026 Almoon-D. All rights reserved.
// The page's furniture, for every browser test: its menu, the land's tabs, and the part of
// the map that the search, its buttons and the sheet leave free, where whatever is chosen
// is centred.
import { expect, type Locator, type Page } from "@playwright/test";

/** The land chosen, with its answer. */
export const land = (page: Page): Locator => page.locator("section.land");

const PAGES = {
  lands: "Mis terrenos",
  farms: "Fincas",
  wells: "Pozos",
  packs: "Sin cobertura",
  layers: "Capas del mapa",
} as const;

/** Open the menu and press the row that starts with `row`. */
export async function openMenu(page: Page, row: string): Promise<void> {
  await page.getByRole("button", { name: "Menú", exact: true }).click();
  await page.locator('[data-page="menu"]').getByRole("button", { name: new RegExp(`^${row}`) }).click();
}

export async function openPage(page: Page, id: keyof typeof PAGES): Promise<Locator> {
  await openMenu(page, PAGES[id]);
  const opened = page.locator(`[data-page="${id}"]`);
  await expect(opened).toBeVisible();
  return opened;
}

/** Leave the menu's page for the land, or for the way to it. */
export async function closePage(page: Page): Promise<void> {
  await page.locator(".page:visible").getByRole("button", { name: "Cerrar", exact: true }).click();
}

export async function openTab(page: Page, name: "Dónde" | "Debajo" | "Permisos" | "Datos"): Promise<Locator> {
  await page.getByRole("tab", { name }).click();
  return page.getByRole("tabpanel", { name });
}

/** Ask where to drill in the land chosen. */
export async function askWhere(page: Page): Promise<void> {
  await land(page).getByRole("button", { name: "Buscar dónde perforar" }).click();
}

/** Ask it, and wait for the answer. */
export async function askedWhere(page: Page): Promise<void> {
  await askWhere(page);
  await expect(land(page)).toHaveAttribute("data-state", "done");
}

/** The centre of the map left free, moved by some pixels. */
export async function freeMap(page: Page, dx = 0, dy = 0): Promise<{ x: number; y: number }> {
  const box = async (selector: string) => (await page.locator(selector).boundingBox()) ?? { x: 0, y: 0, width: 0, height: 0 };
  const [map, sheet, search, tools] = [
    await box(".map"),
    await box(".sheet"),
    await box(".search-bar"),
    await box(".map-tools"),
  ];
  if (map.width === 0) {
    throw new Error("the map is not drawn");
  }
  // The switch of views lies under the search once the detailed map is there.
  const views = (await page.locator(".map-views").count()) > 0 ? await box(".map-views") : search;
  const beside = sheet.width < map.width / 2;
  const left = beside ? sheet.x + sheet.width : map.x;
  const right = tools.width > 0 ? tools.x : map.x + map.width;
  const top = beside ? map.y : views.y + views.height;
  const bottom = beside ? map.y + map.height : sheet.y;
  return { x: (left + right) / 2 + dx, y: (top + bottom) / 2 + dy };
}

/** Click the free map; the page waits a moment more, in case it was a double click. */
export async function tapMap(page: Page, dx = 0, dy = 0): Promise<void> {
  const { x, y } = await freeMap(page, dx, dy);
  await page.mouse.click(x, y);
}
