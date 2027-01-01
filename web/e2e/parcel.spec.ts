// Copyright (c) 2026 Almoon-D. All rights reserved.
// The detailed map of an area in a real browser against a mocked API: the job while it
// runs, the area's mean, its layers drawn as one image, its candidates with their legal
// status, a tap that explains a cell (with the depth to water public and with the owner's
// readings), the failures, and two areas compared.
import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

import type { ParcelAnswer } from "../src/api.ts";
import { askWhere, land as panel, openPage, openTab, tapMap } from "./support.ts";

const fixture = (name: string) => readFileSync(new URL(`fixtures/${name}`, import.meta.url), "utf-8");
const MAP = fixture("map.json");
const POINT = JSON.parse(fixture("area-point-daimiel.json")) as Record<string, unknown>;
const CAMPOS = JSON.parse(fixture("area-sigpac-campos.json")) as Record<string, unknown>;
const QUEUED = JSON.parse(fixture("parcel-queued.json")) as { job: Record<string, unknown> };
const DAIMIEL = fixture("parcel-daimiel.json");
const CAMPOS_DONE = fixture("parcel-campos.json");
const EXPLAIN = fixture("explain-parcel-daimiel.json");
const LEGAL = fixture("legal-daimiel.json");
const LEGAL_NOT_LOADED = fixture("legal-rules-not-loaded.json");
const SOIL = fixture("soil-daimiel.json");
const PAST_WATER = fixture("past-water-daimiel.json");
const DAIMIEL_ID = (JSON.parse(DAIMIEL) as { job: { id: string } }).job.id;
const CAMPOS_ID = (JSON.parse(CAMPOS_DONE) as { job: { id: string } }).job.id;
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);
// Ask again at once: the test need not wait the configured seconds.
const QUEUED_NOW = JSON.stringify({ ...QUEUED, job: { ...QUEUED.job, poll_after_s: 0.05 } });

interface Answer {
  status: number;
  body: string;
}

interface Mocks {
  posted: unknown[];
  polled: string[];
  images: string[];
  explained: URL[];
  soil: URL[];
  elevation: string[];
}

/** The API: /api/parcel answers ``start`` to a POST (by the area's label), then ``done``. */
async function mockApi(page: Page, start: (label: string) => Answer, done: Record<string, string>): Promise<Mocks> {
  const mocks: Mocks = { posted: [], polled: [], images: [], explained: [], soil: [], elevation: [] };
  await page.route("**/api/map", (route) => route.fulfill({ contentType: "application/json", body: MAP }));
  await page.route("**/api/national", (route) => route.fulfill({ status: 500, contentType: "application/json", body: "{}" }));
  await page.route("**/api/legal?*", (route) => route.fulfill({ contentType: "application/json", body: LEGAL }));
  await page.route("**/api/parcel", (route) => {
    const area = route.request().postDataJSON() as { label: string };
    mocks.posted.push(area);
    const answer = start(area.label);
    return route.fulfill({ status: answer.status, contentType: "application/json", body: answer.body });
  });
  await page.route(/\/api\/parcel\/[0-9a-f]{16}$/, (route) => {
    const id = new URL(route.request().url()).pathname.split("/").pop() ?? "";
    mocks.polled.push(id);
    return route.fulfill({ contentType: "application/json", body: done[id] ?? '{"code":"unknown_job"}' });
  });
  await page.route("**/api/parcel/*/layers/*", (route) => {
    mocks.images.push(new URL(route.request().url()).pathname);
    return route.fulfill({ contentType: "image/png", body: PNG });
  });
  await page.route("**/api/parcel/*/explain?*", (route) => {
    mocks.explained.push(new URL(route.request().url()));
    return route.fulfill({ contentType: "application/json", body: EXPLAIN });
  });
  await page.route("**/api/parcel/*/soil?*", (route) => {
    mocks.soil.push(new URL(route.request().url()));
    return route.fulfill({ contentType: "application/json", body: SOIL });
  });
  await page.route("**/api/parcel/*/past-water", (route) =>
    route.fulfill({ contentType: "application/json", body: PAST_WATER }),
  );
  await page.route("**/api/parcel/*/elevation/**", (route) => {
    mocks.elevation.push(new URL(route.request().url()).pathname);
    return route.fulfill({ contentType: "image/png", body: PNG });
  });
  await page.route(/^https:\/\//, (route) => route.fulfill({ contentType: "image/png", body: PNG }));
  return mocks;
}

/** Open the page with the session's areas already selected (this tab's storage). */
async function openWith(page: Page, areas: Record<string, unknown>[]): Promise<void> {
  await page.addInitScript((session) => {
    window.sessionStorage.setItem("subphora.session-areas", session);
  }, JSON.stringify({ areas, selected: 0 }));
  await page.goto("/");
}

const map = (page: Page) => page.locator(".map");

test("an area's detailed map runs, then shows its mean, layer and candidates", async ({ page }) => {
  const mocks = await mockApi(page, () => ({ status: 202, body: QUEUED_NOW }), { [DAIMIEL_ID]: DAIMIEL });
  await openWith(page, [POINT]);
  // The area's legal panel comes first, before anything is computed.
  const legalPanel = page.locator("section.legal-panel");
  await expect(legalPanel.locator(".legal-status")).toHaveAttribute("data-legal", "conditions_apply");
  await expect(legalPanel).toContainText("Masa de agua subterránea: Synthetic body (ES030MSBT000)");
  await expect(legalPanel).toContainText("Licencia municipal de obras");
  await expect(panel(page)).toHaveAttribute("data-state", "idle");
  await askWhere(page);
  await expect(panel(page)).toHaveAttribute("data-state", "done");
  expect(mocks.posted).toHaveLength(1);
  expect(mocks.polled).toContain(DAIMIEL_ID);
  // The mean, always with its confidence, and named an index.
  const mean = page.locator("#panel-data .score").first();
  await expect(mean).toContainText("Índice 0,70");
  await expect(mean).toContainText("Confianza");
  await expect(panel(page)).toContainText("No es una probabilidad");
  await expect(panel(page)).toContainText("MDT05");
  // Candidates: ranked, each with its legal status and the disclaimer.
  const candidates = panel(page).locator(".candidate");
  await expect(candidates).toHaveCount(5);
  const legal = candidates.first().locator(".legal-status");
  // The synthetic borehole is closer than the basin plan allows.
  await expect(legal).toHaveAttribute("data-legal", "probably_not_allowed");
  await expect(legal).toContainText("Probablemente no permitido");
  await expect(legal).toContainText("Organismo competente: Confederación Hidrográfica del Tajo");
  await panel(page).getByText("Los 5 sitios marcados en el mapa").click();
  await legal.getByText(/Normas evaluadas/).click();
  await expect(legal.locator('[data-rule="pht-22-distance"]')).toContainText("el mínimo es 250 m");
  await expect(legal.locator('[data-rule="rdph-87-2-distance"] a')).toContainText("art. 87.2");
  await expect(candidates.first()).toContainText("Orientación, no asesoramiento legal");
  // They lie in the first zone, where their order says nothing: it is said.
  await expect(candidates.first()).toContainText("Zona 1 de 4");
  await expect(panel(page).locator('[data-tie="5"]')).toContainText("están en la misma zona");
  // Where to look first and why, each zone, and how far that was tested.
  const zones = panel(page).locator(".zones");
  await expect(zones).toHaveAttribute("data-zones", "4");
  const answer = panel(page).locator(".answer");
  await expect(answer).toContainText("Empieza por la zona 1");
  await expect(answer).toContainText("Su terreno es el que mejor deja pasar el agua: Areniscas");
  await expect(zones.locator("li")).toHaveCount(4);
  // The colours of this farm alone, chosen on the map. Their key: a bar per ground, and what
  // a darker shade does not say.
  await page.locator('[data-view="zone"]').click();
  const key = answer.locator(".zones-key");
  await expect(key.locator("[data-ground]")).toHaveCount(2);
  await expect(key).toContainText("1.º Areniscas");
  await expect(key).toContainText("No dice cuánta agua hay");
  await expect(key.locator(".ramp").first()).toHaveCSS("background-image", /linear-gradient/);
  await expect(key).toContainText("Colores solo de esta finca");
  await page.locator('[data-view="depth"]').click();
  await expect(zones).toContainText("no está demostrado");
  await expect(zones).toContainText("en el 89 % de las parejas");
  // The old public boreholes near, as facts of their places.
  await panel(page).getByText("Sondeos antiguos cerca").click();
  const old = panel(page).locator(".old-boreholes");
  await expect(old.locator('[data-old-borehole="iryda-1202"]')).toContainText("dio 15,5 litros por segundo");
  await expect(old).toContainText("en tu terreno puede ser muy distinto");
  // The wells with a right around: how many, how deep, and that they promise nothing here.
  await panel(page).getByText("Pozos con permiso alrededor").click();
  const registered = panel(page).locator(".registered-wells");
  await expect(registered).toContainText("a menos de 3 km: 8");
  await expect(registered).toContainText("8 de cada 10 veces");
  await expect(registered).toContainText("40 m de hondo · hasta 9.000 m³ al año");
  await expect(registered).toContainText("ni que en tu terreno la haya");
  // Each candidate has its depth to water and its drilling cost, and the area its validation.
  await expect(candidates.first().locator(".depth")).toHaveAttribute("data-depth", "estimated");
  await expect(candidates.first()).toContainText("Profundidad del agua: unos");
  await expect(candidates.first()).toContainText("posible karst");
  await expect(candidates.first().locator('[data-levels-source="miteco-piezometry-db"]')).toContainText("Niveles del");
  await expect(candidates.first()).toContainText("Coste de perforación: entre");
  // Beside the depth, the depth in 10 and 20 years if the trend continues: no forecast.
  const scenario = candidates.first().locator('[data-scenario="scenario"]');
  await expect(scenario).toContainText("Si la tendencia sigue (escenario, no previsión)");
  await expect(scenario).toContainText("-0,40 m al año (baja");
  await expect(scenario.locator('[data-horizon="10"]')).toContainText("En 10 años: unos");
  await expect(scenario.locator('[data-horizon="20"]')).toContainText("En 20 años: unos");
  await expect(scenario).toContainText("De 1 de 2 piezómetro(s)");
  await expect(scenario).toContainText("No es una previsión");
  // Whether the water lasts through a drought, in the answer and beside each candidate.
  for (const drought of [answer.locator('[data-drought="estimated"]'), candidates.first().locator('[data-drought="estimated"]')]) {
    await expect(drought).toContainText("¿Aguanta la sequía?");
    await expect(drought).toContainText("Probablemente sí, con un pozo de más de");
    await expect(drought).toContainText("Es una reserva de años");
  }
  // The rain that soaks down under the land, with its margin and never as a permit.
  const recharge = answer.locator('[data-recharge="estimated"]');
  await expect(recharge).toContainText("se filtran unos 12.000 m³ de lluvia al año de media");
  await expect(recharge).toContainText("entre 6.200 y 25.000 m³");
  await expect(recharge).toContainText("no un permiso ni una garantía");
  await expect(panel(page).locator('[data-validation="validated"]').first()).toContainText("AUC");
  await expect(page.locator(".candidate-marker")).toHaveCount(5);
  // The report and the pack are downloads; the pack takes the photos only when ticked.
  await openTab(page, "Datos");
  const downloads = panel(page).locator(`[data-downloads="${DAIMIEL_ID}"]`);
  await expect(downloads.locator('[data-download="report"]')).toHaveAttribute("href", `/api/parcel/${DAIMIEL_ID}/report.pdf`);
  const pack = downloads.locator('[data-download="pack"]');
  await expect(pack).toHaveAttribute("href", `/api/parcel/${DAIMIEL_ID}/pack.zip?media=false&wells=false`);
  await downloads.getByLabel("Incluir en el paquete las fotos y notas de voz de campo").check();
  await expect(pack).toHaveAttribute("href", `/api/parcel/${DAIMIEL_ID}/pack.zip?media=true&wells=false`);
  // The depth to the water is drawn first; another layer replaces it.
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:water-depth:5`);
  await expect.poll(() => mocks.images).toContain(`/api/parcel/${DAIMIEL_ID}/layers/water-depth`);
  await panel(page).locator('[data-parcel-layer="terrain-slope"] input').check();
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:terrain-slope:5`);
  await expect.poll(() => mocks.images).toContain(`/api/parcel/${DAIMIEL_ID}/layers/terrain-slope`);
  await expect(panel(page).locator('[data-legend="parcel-terrain-slope"]')).toContainText("≥ 30°");
});

test("a switch on the map changes its view, each with a scale that says what it measures", async ({ page }) => {
  await mockApi(page, () => ({ status: 200, body: DAIMIEL }), {});
  await openWith(page, [POINT]);
  await expect(page.locator(".map-views")).toHaveCount(0);
  await askWhere(page);
  const views = page.locator(".map-views");
  const answer = page.locator(".answer");
  // The depth first, on the whole scale: it does not stretch to what this farm holds.
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:water-depth:5`);
  await expect(views.locator('[data-view="depth"]')).toHaveAttribute("aria-pressed", "true");
  await expect(views.locator(".held-text")).toHaveText("Aquí, el agua a unos 33 a 55 m");
  await expect(views.locator(".stops li")).toHaveText(["0", "10", "20", "40", "80", "150+"]);
  await expect(answer).toContainText("lo mismo en cualquier finca");
  await expect(answer).toContainText("m arriba o abajo");
  // The chance: boreholes counted, with their margin and what they do not say.
  await views.getByRole("button", { name: "¿Habrá agua?" }).click();
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:water-chance:5`);
  await expect(views.locator(".held-text")).toContainText(/^De cada 100 sondeos, \d+ dieron agua$/);
  await expect(views.locator(".stops li")).toHaveText(["0", "25", "50", "75", "100"]);
  await expect(answer.locator('[data-chance="other"]')).toContainText("el margen va de");
  await expect(answer).toContainText("No dice cuánta agua hay");
  // This farm alone: no number that could be compared with another.
  await views.getByRole("button", { name: "Esta finca" }).click();
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:farm-comparison:5`);
  await expect(views).toContainText("no la compares con otra");
  await expect(views.locator(".fixed-scale")).toHaveCount(0);
  // A layer that is no view leaves the switch without any pressed.
  await openTab(page, "Datos");
  await panel(page).locator('[data-parcel-layer="terrain-slope"] input').check();
  await expect(views.locator('[aria-pressed="true"]')).toHaveCount(0);
});

test("the places where water is known lie over any view, and a tap tells what was seen", async ({ page }) => {
  const done = JSON.parse(DAIMIEL) as ParcelAnswer;
  const analysis = done.job.analysis;
  const known = analysis?.known_water;
  const wet = known?.places.find((place) => place.water);
  if (!known || !wet) {
    throw new Error("the fixture has no known place");
  }
  // One at the middle of the map, where the tap falls, and a dry one beside the land.
  const [west, south, east, north] = analysis.bbox;
  const middle = { longitude: (west + east) / 2, latitude: (south + north) / 2, distance_m: 0 };
  known.places = [
    { ...wet, ...middle },
    { ...wet, water: false, distance_m: 900, longitude: west, level_m: null, flow_l_s: null },
    { ...wet, kind: "registered", water: null, distance_m: 950, longitude: east, level_m: null, flow_l_s: null },
  ];
  await mockApi(page, () => ({ status: 200, body: JSON.stringify(done) }), {});
  await openWith(page, [POINT]);
  await askWhere(page);
  await expect(map(page)).toHaveAttribute("data-known-water", "3");
  const key = page.locator(".known-water");
  await expect(key).toHaveAttribute("data-known-water", "1");
  await expect(key).toHaveAttribute("data-known-dry", "1");
  await expect(key).toHaveAttribute("data-known-rights", "1");
  await expect(key).toContainText("nadie dice cuánta queda");
  await expect(key).toContainText("el más cercano, dentro de la finca");
  await expect(key).toContainText("Cada punto habla solo de su sitio");
  await tapMap(page);
  // Told first, without opening anything.
  const place = page.locator(".known-place");
  await expect(place).toContainText("Aquí hubo agua");
  await expect(place).toContainText("Su posición puede fallar hasta");
});

test("an area whose spots nothing tells apart says so, and what would", async ({ page }) => {
  const flat = JSON.parse(DAIMIEL) as ParcelAnswer;
  const analysis = flat.job.analysis;
  if (!analysis?.comparison) {
    throw new Error("the fixture has no comparison");
  }
  const { ground, water } = analysis.comparison;
  analysis.comparison = {
    zones: [],
    ground: { ...ground, state: "alike" },
    water: { ...water, state: "flat", relief_m: 2, agreement: null },
    not_compared_m2: 0,
  };
  flat.layers = flat.layers.filter((l) => l.unit !== "zone" && !l.stops?.length).map((l) => ({ ...l, visible: l.id === "potential-index" }));
  await mockApi(page, () => ({ status: 200, body: JSON.stringify(flat) }), {});
  await openWith(page, [POINT]);
  await askWhere(page);
  // The index is drawn instead; the answer says that no spot stands out.
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:potential-index:5`);
  await expect(page.locator(".answer")).toContainText("ningún sitio destaca");
  await expect(page.locator(".answer .score")).toContainText("Confianza");
  await expect(panel(page).locator(".zones")).toContainText("como mucho 2 m");
  await expect(panel(page).locator(".zones")).toContainText("sondeos eléctricos");
});

test("rules that were not read are said, never a blank", async ({ page }) => {
  await mockApi(page, () => ({ status: 202, body: QUEUED_NOW }), { [DAIMIEL_ID]: DAIMIEL });
  await page.route("**/api/legal?*", (route) => route.fulfill({ contentType: "application/json", body: LEGAL_NOT_LOADED }));
  await openWith(page, [POINT]);
  const legal = page.locator("section.legal-panel .legal-status");
  await expect(legal).toHaveAttribute("data-legal", "rules_not_loaded");
  await expect(legal).toContainText("Normas no cargadas");
  await expect(legal).toContainText("Ley autonómica ES-CM");
  await expect(legal.locator('[data-scope="basin_plan"]')).toContainText("No se leyó la parte normativa");
});

test("a tap on the detailed map explains its cell", async ({ page }) => {
  const mocks = await mockApi(page, () => ({ status: 200, body: DAIMIEL }), {});
  await openWith(page, [POINT]);
  await askWhere(page);
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:water-depth:5`);
  // The free map is centred on the area, inside the detailed map.
  await tapMap(page);
  const explanation = page.locator(".parcel-explanation");
  await panel(page).getByText("Todo lo que se sabe de este sitio").click();
  // Its place in the area, before the index and what forms it.
  await expect(explanation.locator(".spot-zone")).toContainText("Zona 1 de 4");
  await expect(explanation.locator(".score")).toContainText("Índice");
  await expect(explanation.locator('[data-criterion="slope"]')).toBeVisible();
  await expect(explanation).toContainText("Celda de 5 m del mapa detallado");
  // Beside the map's own index, the value updated with the owner's wells and the well that moved it.
  const updated = explanation.locator(".updated-with-wells");
  await expect(updated).toContainText("Actualizado con tus pozos: índice 0,82");
  await expect(updated).toContainText("antes 0,75");
  await expect(updated).toContainText("Confianza");
  await expect(updated).toContainText("Productivo a 40 m");
  await expect(updated).toContainText("sigue siendo un índice");
  // The depth to water here: the public one, and with the well's reading at rest beside it.
  const depth = explanation.locator(".depth-here");
  await expect(depth.locator('[data-depth-kind="public"]')).toContainText("Profundidad del agua: unos 45 m");
  const withWells = depth.locator('[data-depth-kind="with-wells"]');
  await expect(withWells).toContainText("Profundidad del agua: unos 28 m");
  await expect(withWells).toContainText("de 2 piezómetro(s)");
  await expect(withWells).toContainText("Tu pozo a 40 m: agua a 29,50 m bajo el suelo (1 lectura(s), del 20 de noviembre de 2026");
  // Time alone is not taken for a level that stopped moving: the level says so.
  await expect(withWells.locator('[data-rest-check="time_only"]')).toContainText(
    "no se ha comprobado que el nivel se haya estabilizado",
  );
  expect(mocks.explained[0]?.pathname).toBe(`/api/parcel/${DAIMIEL_ID}/explain`);
});

test("a tap shows the soil profile to 2 m, and the map tilts in 3D with its layers draped", async ({ page }) => {
  const mocks = await mockApi(page, () => ({ status: 200, body: DAIMIEL }), {});
  await openWith(page, [POINT]);
  await askWhere(page);
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:water-depth:5`);
  await tapMap(page);
  const soil = page.locator(".soil-profile");
  await expect(soil).toHaveAttribute("data-soil", "complete");
  await expect(soil.locator("[data-soil-bars]")).toHaveAttribute("data-soil-bars", "6");
  await expect(soil.locator(".soil-water")).toContainText("Agua útil:");
  await expect(soil.locator(".soil-water")).toContainText("mm (entre");
  await expect(soil).toContainText("100-200 cm");
  await expect(soil.locator("[data-below]")).toHaveAttribute("data-below", "mapped");
  await expect(soil).toContainText("no entran en el índice");
  expect(mocks.soil[0]?.pathname).toBe(`/api/parcel/${DAIMIEL_ID}/soil`);
  // The 3D view: where the browser has WebGL2 the map tilts over the area's terrain, with
  // the soil column at the tapped point; without it, it says so and stays in 2D.
  const relief = await map(page).getAttribute("data-relief");
  if (relief === "unavailable") {
    await expect(page.locator("[data-relief-control]")).toContainText("3D no disponible");
    return;
  }
  expect(relief).toBe("off");
  await page.getByRole("button", { name: "Ver en 3D" }).click();
  await expect(map(page)).toHaveAttribute("data-relief", "on");
  await expect(map(page)).toHaveAttribute("data-column", "6");
  await expect(map(page)).not.toHaveAttribute("data-pitch", "0");
  // The 3D note stays on the map, not over the panel beside it or off the screen.
  const note = await page.locator("[data-relief-control] .map-hint").boundingBox();
  const mapBox = await map(page).boundingBox();
  expect(note && mapBox && note.x >= mapBox.x && note.x + note.width <= mapBox.x + mapBox.width).toBe(true);
  // The detailed map's layer stays drawn over the tilted terrain.
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:water-depth:5`);
  await expect.poll(() => mocks.elevation.length).toBeGreaterThan(0);
  expect(mocks.elevation[0]).toMatch(new RegExp(`^/api/parcel/${DAIMIEL_ID}/elevation/\\d+/\\d+/\\d+\\.png$`));
  await page.getByRole("button", { name: "Volver a 2D" }).click();
  await expect(map(page)).toHaveAttribute("data-relief", "off");
});

test("the places named for water are drawn on the detailed map when asked for", async ({ page }) => {
  await mockApi(page, () => ({ status: 200, body: DAIMIEL }), {});
  await openWith(page, [POINT]);
  await askWhere(page);
  await expect(map(page)).toHaveAttribute("data-parcel", `${DAIMIEL_ID}:water-depth:5`);
  await openTab(page, "Datos");
  const section = panel(page).locator(".past-water");
  await expect(section).toHaveAttribute("data-past-water-state", "drawn");
  await expect(section).toContainText("no dice que la haya hoy");
  // Off until asked for; then its one place is drawn, and the words are counted.
  await expect(map(page)).toHaveAttribute("data-past-water", "");
  await section.locator("[data-past-water-toggle]").check();
  await expect(map(page)).toHaveAttribute("data-past-water", "1");
  await expect(section.locator("[data-past-water-words]")).toHaveText("pozo: 1");
  await section.locator("[data-past-water-toggle]").uncheck();
  await expect(map(page)).toHaveAttribute("data-past-water", "");
});

test("a refused area and a failed job say why and can be asked again", async ({ page }) => {
  const failed = JSON.stringify({
    job: { ...QUEUED.job, state: "failed", failure: "upstream_timeout", detail: "IGN: timed out" },
    layers: [],
  });
  let posts = 0;
  await mockApi(
    page,
    () => (++posts === 1 ? { status: 422, body: '{"code":"too_large"}' } : { status: 200, body: failed }),
    {},
  );
  await openWith(page, [POINT]);
  await askWhere(page);
  await expect(panel(page).locator('[data-failure="too_large"]')).toContainText("demasiado grande");
  await panel(page).getByRole("button", { name: "Volver a intentarlo" }).click();
  await expect(panel(page).locator('[data-failure="upstream_timeout"]')).toContainText("no ha respondido a tiempo");
  await expect(panel(page).getByRole("button", { name: "Volver a intentarlo" })).toBeVisible();
});

test("two areas with their detailed maps are compared side by side", async ({ page }) => {
  const byLabel: Record<string, string> = { [String(POINT.label)]: DAIMIEL, [String(CAMPOS.label)]: CAMPOS_DONE };
  await mockApi(page, (label) => ({ status: 200, body: byLabel[label] ?? "{}" }), {});
  await openWith(page, [POINT, CAMPOS]);
  await askWhere(page);
  await expect(panel(page)).toHaveAttribute("data-state", "done");
  await expect(page.locator("section.comparison")).toHaveCount(0);
  await (await openPage(page, "lands")).locator(".session").getByRole("button").nth(1).click();
  await askWhere(page);
  await expect(map(page)).toHaveAttribute("data-parcel", `${CAMPOS_ID}:water-chance:5`);
  await expect(panel(page).locator(".zones")).toHaveAttribute("data-zones", "4");
  const rows = page.locator("section.comparison tbody tr");
  await expect(rows).toHaveCount(2);
  await expect(rows.first()).toHaveAttribute("data-compare", DAIMIEL_ID);
  await expect(rows.nth(1)).toHaveAttribute("data-compare", CAMPOS_ID);
  await expect(rows.first().locator(".score").first()).toContainText("Confianza");
  await expect(rows.first().locator("td").nth(1).locator(".score")).toHaveCount(3);
  // A domain with no national map says so in Spanish, without the server's command.
  await expect(panel(page).locator('[data-validation="not_validated"]').first()).toContainText(
    "sin validar (aún no hay mapa nacional de esta zona con el que medir el acierto)",
  );
  await expect(panel(page)).not.toContainText("national build");
});

test("a depth from old wells says how many, how near and how old", async ({ page }) => {
  const done = JSON.parse(CAMPOS_DONE) as { job: { analysis: { candidates: { depth: object }[] } } };
  const [first, second] = done.job.analysis.candidates;
  if (first === undefined || second === undefined) {
    throw new Error("the fixture has candidates");
  }
  const depth = {
    state: "estimated",
    reason: null,
    ground_m: 800,
    water_table: { elevation_m: 779, low_m: 767, high_m: 791, body: "ES020", body_label: "Campos", piezometers: 0, nearest_m: 1300 },
    depth_m: 21,
    low_m: 9,
    high_m: 33,
    karst: false,
    sources: [],
    own_levels: [],
    old_wells: {
      wells: 5,
      nearest_m: 1300,
      first_year: 1972,
      last_year: 1984,
      provenance: { service_id: "igme-boreholes", publisher: "IGME", attribution: "© IGME", retrieved_at: "2026-12-25T00:00:00Z" },
    },
  };
  first.depth = depth;
  // A pack saved before old wells were used names none.
  second.depth = { state: "unknown", reason: "no_piezometer_nearby", karst: false, water_table: null, depth_m: null, sources: [], own_levels: [] };
  await mockApi(page, () => ({ status: 200, body: JSON.stringify(done) }), {});
  await openWith(page, [CAMPOS]);
  await askWhere(page);
  // The answer says it beside the figure, before any detail is opened.
  await expect(page.locator(".old-wells").first()).toContainText("Según 5 pozos antiguos, medidos entre 1972 y 1984");
  await panel(page).getByText("Los 5 sitios marcados en el mapa").click();
  const depths = panel(page).locator(".candidates .depth");
  await expect(depths.first()).toContainText("unos 21 m");
  await expect(depths.first()).toContainText("5 pozos antiguos");
  await expect(depths.first()).toContainText("entre 1972 y 1984");
  await expect(depths.first()).toContainText("a 1,3 km");
  await expect(depths.first().locator('[data-old-wells="5"]')).toContainText("© IGME");
  await expect(depths.nth(1)).toHaveAttribute("data-reason", "no_piezometer_nearby");
});

test("an input missing from a sliver of the area never reads as present in all of it", async ({ page }) => {
  const sliver = DAIMIEL.replace('"present_share": 1.0', '"present_share": 0.998');
  await mockApi(page, () => ({ status: 200, body: sliver }), {});
  await openWith(page, [POINT]);
  await askWhere(page);
  await expect(panel(page)).toHaveAttribute("data-state", "done");
  await expect(panel(page).locator("[data-partial]")).toContainText("solo hay dato en el 99 % del área");
});
