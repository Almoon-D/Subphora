// Copyright (c) 2026 Almoon-D. All rights reserved.
// The map: a base map (PNOA or the IGN maps), the official layers as tiles (each theme's
// regional layers clipped to their areas over its national one), Catastro's parcels as one
// image per view, the selected area's detailed map (one image of its chosen layer, and its
// numbered candidate spots), the selected area on top (an outline or a point), and what is
// being drawn.
import type { Feature, FeatureCollection } from "geojson";
import {
  addProtocol,
  AttributionControl,
  type GeoJSONSource,
  type ImageSource,
  type LayerSpecification,
  LngLatBounds,
  type RasterSourceSpecification,
  type StyleSpecification,
  Map as MaplibreMap,
  Marker,
  MercatorCoordinate,
  NavigationControl,
  removeProtocol,
  setWorkerUrl,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { useEffect, useMemo, useRef, useState } from "react";

import {
  type AreaAnalysis,
  type AreaBoundary,
  type AreaOfInterest,
  fetchArea,
  type MapConfig,
  type NationalMap,
  type ParcelLayer,
  type ParcelRelief,
  type PastWater,
  type SoilProfile,
  type Position,
  type RainfallMap,
  type KnownWater,
} from "../api.ts";
import { lookup, t } from "../i18n/index.ts";
import { describeParcel } from "../parcel/parcel.ts";
import { pastWaterFeatures } from "../parcel/pastWater.ts";
import { knownFeatures } from "../parcel/views.ts";
import { areaHeading } from "../search/areas.ts";
import { cadastreImageUrl, cadastreVisible, imageSize, type MercatorBox } from "./cadastre.ts";
import { CLIP_PROTOCOL, clipHandler, clipTemplate } from "./clip.ts";
import { describeOverlays, describeRegional, type MapLayers, overlayTiles } from "./layers.ts";
import { isBlocked } from "../legal/legal.ts";
import { describeNational } from "./national.ts";
import { landOf } from "./next.ts";
import { rainfallFeatures } from "./rainfall.ts";
import { circle } from "../field/geodesy.ts";
import { columnFeatures, hasWebGl2 } from "../parcel/soil.ts";
import type { Fix, Target } from "../field/records.ts";

// MapLibre finds its worker next to its own module, which bundling moves: name it.
setWorkerUrl(workerUrl);
/** The map's worker script, which the service worker keeps for use with no coverage. */
export const mapWorkerUrl: string = workerUrl;

// Half the width of the EPSG:3857 world, in metres: MapLibre's mercator units are 0…1.
const WEB_MERCATOR_HALF_EXTENT_M = 20037508.342789244;
const baseId = (id: string) => `base-${id}`;
const overlayId = (id: string) => `overlay-${id}`;
const regionalId = (id: string) => `regional-${id}`;
const nationalId = (id: string) => `national-${id}`;
// The share of the map a section's page covers (styles.css .section-sheet).
const SECTION_SHEET = 0.7;
const CADASTRE = "cadastre";
const AREA = "area";
const AREA_COLOUR = "#ffd400";
const AREA_TINT = 0.15;
const PARCEL = "parcel";
const DRAFT = "draft";
const DRAFT_COLOUR = "#ff3b30";
const FIELD = "field";
const FIELD_COLOUR = "#00a2ff";
const RELIEF = "relief";
const COLUMN = "soil-column";
const PAST_WATER = "past-water";
const PAST_WATER_RADIUS_PX = 5;
const PAST_WATER_COLOUR = "#1f78b4";
const KNOWN = "known-water";
// Colours no view's scale has (styles.css .known-mark).
const KNOWN_WATER_COLOUR = "#e6007e";
const KNOWN_DRY_COLOUR = "#1a1a1a";
const KNOWN_RADIUS_PX = 5;
const RAINFALL = "rainfall";
const RAINFALL_RADIUS_PX = 6;
const RAINFALL_STROKE = "#333333";
// A sheet at least this share of the map's width lies under it, not beside it.
const WHOLE_WIDTH = 0.8;
// Above this share of the map's height covered, the sheet is not counted.
const MOST_COVERED = 0.85;
// A second click within this time makes a double click, which zooms and is not a tap.
const DOUBLE_CLICK_MS = 250;
// Half the side, in degrees, of the box that stands for a point when bringing it into view.
const POINT_BOX_DEG = 1e-5;
// The least distance, in pixels, between the numbers of two candidates drawn.
const MARKER_GAP_PX = 26;
// The accuracy circle's vertices.
const CIRCLE_VERTICES = 64;

/** What is being drawn: a point (the next click), a polygon's vertices so far, or a
 * cross-section's line (its start, then its end). */
export interface Draft {
  mode: "point" | "polygon" | "line";
  vertices: Position[];
}

/** Field mode on the map: the device's position with its accuracy, the spot walked to,
 * and whether the map follows the position. */
export interface FieldDrawing {
  fix: Fix | null;
  target: Target | null;
  follow: boolean;
}

/** The selected area's detailed map: its analysis and the layer drawn (none: null); its
 * 3D view, and the soil profile last tapped on it (drawn as a column in 3D). */
export interface ParcelDrawing {
  analysis: AreaAnalysis;
  layer: ParcelLayer | null;
  relief?: ParcelRelief | null;
  /** The places named for water around it, when shown (decision 0048). */
  pastWater?: PastWater | null;
  soil?: SoilProfile | null;
}

/** Where a button asks the map to go: the zoom, and the place (null: where it is). A new
 * object is a new request. */
export interface GoTo {
  centre: Position | null;
  zoom: number;
}

interface Props {
  config: MapConfig;
  /** The national map; its layers are drawn only once it is built. */
  national: NationalMap | null;
  /** AEMET's recent rainfall at its stations; drawn only once built. */
  rainfall: RainfallMap | null;
  area: AreaOfInterest | null;
  parcel: ParcelDrawing | null;
  layers: MapLayers;
  /** The last tapped point, marked on the map. */
  tapped: Position | null;
  /** While drawing, a click on the map belongs to the drawing, not to the tap. */
  draft: Draft | null;
  /** The line of the cross-section shown, drawn while no drawing is under way. */
  section: readonly Position[] | null;
  /** Field mode's position and spot; null outside field mode. */
  field: FieldDrawing | null;
  goTo: GoTo | null;
  onZoom: (zoom: number) => void;
  onTap: (lon: number, lat: number, zoom: number) => void;
  onDraw: (lon: number, lat: number) => void;
}

const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };

/** The drawing so far: its vertices, the line through them, and the closing side. */
function draftFeatures(draft: Draft | null): FeatureCollection {
  if (!draft || draft.vertices.length === 0) {
    return EMPTY;
  }
  const vertices = draft.vertices.map((v): [number, number] => [v[0], v[1]]);
  const features: Feature[] = vertices.map((coordinates) => ({
    type: "Feature",
    properties: {},
    geometry: { type: "Point", coordinates },
  }));
  const first = vertices[0];
  if (vertices.length > 1 && first) {
    const line = draft.mode === "polygon" && vertices.length > 2 ? [...vertices, first] : vertices;
    features.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: line } });
  }
  return { type: "FeatureCollection", features };
}

function areaFeature(area: AreaOfInterest | null): FeatureCollection {
  if (!area) {
    return EMPTY;
  }
  const geometry =
    area.geometry.type === "Point"
      ? { type: "Point" as const, coordinates: [area.geometry.coordinates[0], area.geometry.coordinates[1]] }
      : {
          type: "MultiPolygon" as const,
          coordinates: area.geometry.coordinates.map((polygon) => polygon.map((ring) => ring.map((p) => [p[0], p[1]]))),
        };
  return { type: "FeatureCollection", features: [{ type: "Feature", properties: {}, geometry }] };
}

/** The accuracy circle, the position, and the line from it to the spot walked to. */
function fieldFeatures(field: FieldDrawing | null): FeatureCollection {
  const fix = field?.fix;
  if (!fix) {
    return EMPTY;
  }
  const here: [number, number] = [fix.longitude, fix.latitude];
  const ring = circle(here, fix.accuracy_m, CIRCLE_VERTICES).map((p): [number, number] => [p[0], p[1]]);
  const features: Feature[] = [
    { type: "Feature", properties: { part: "accuracy" }, geometry: { type: "Polygon", coordinates: [ring] } },
    { type: "Feature", properties: { part: "position" }, geometry: { type: "Point", coordinates: here } },
  ];
  const target = field.target;
  if (target) {
    features.push({
      type: "Feature",
      properties: { part: "leg" },
      geometry: { type: "LineString", coordinates: [here, [target.longitude, target.latitude]] },
    });
  }
  return { type: "FeatureCollection", features };
}

/** What field mode draws, for the browser tests: the fix and the spot. */
function describeField(field: FieldDrawing | null): string {
  if (!field) {
    return "";
  }
  const fix = field.fix ? `fix:${field.fix.longitude.toFixed(5)},${field.fix.latitude.toFixed(5)},${String(field.fix.accuracy_m)}` : "nofix";
  return field.target ? `${fix}|target:${String(field.target.rank)}` : fix;
}

const AREA_LAYERS = [`${AREA}-fill`, `${AREA}-line`, `${AREA}-point`];

/** Show the selected area, its source credited in the map's attribution. A GeoJSON source
 * takes its attribution only when added, so the area's source is replaced each time; its
 * layers go back above the cadastre and below the drawing. */
function showArea(map: MaplibreMap, area: AreaOfInterest | null): void {
  for (const id of AREA_LAYERS) {
    if (map.getLayer(id)) {
      map.removeLayer(id);
    }
  }
  if (map.getSource(AREA)) {
    map.removeSource(AREA);
  }
  const attribution = area ? [...new Set(area.sources.map((s) => s.attribution))].join(", ") : "";
  map.addSource(AREA, { type: "geojson", data: areaFeature(area), ...(attribution ? { attribution } : {}) });
  const below = map.getLayer(`${DRAFT}-line`) ? `${DRAFT}-line` : undefined;
  map.addLayer(
    {
      id: `${AREA}-fill`,
      type: "fill",
      source: AREA,
      filter: ["==", ["geometry-type"], "Polygon"],
      paint: { "fill-color": AREA_COLOUR, "fill-opacity": AREA_TINT },
    },
    below,
  );
  map.addLayer(
    {
      id: `${AREA}-line`,
      type: "line",
      source: AREA,
      filter: ["==", ["geometry-type"], "Polygon"],
      paint: { "line-color": AREA_COLOUR, "line-width": 3 },
    },
    below,
  );
  map.addLayer(
    {
      id: `${AREA}-point`,
      type: "circle",
      source: AREA,
      filter: ["==", ["geometry-type"], "Point"],
      paint: { "circle-radius": 8, "circle-color": AREA_COLOUR, "circle-stroke-color": "#000", "circle-stroke-width": 2 },
    },
    below,
  );
}

/** The rainfall stations as points: a filled circle coloured by the year against the
 * normal, a grey ring where there is no comparison. */
function addRainfall(map: MaplibreMap, rainfall: RainfallMap | null, state: MapLayers["rainfall"]): void {
  const attribution = rainfall?.layer?.source.attribution ?? "";
  map.addSource(RAINFALL, { type: "geojson", data: rainfallFeatures(rainfall), ...(attribution ? { attribution } : {}) });
  map.addLayer({
    id: RAINFALL,
    type: "circle",
    source: RAINFALL,
    layout: { visibility: visibility(state.visible && rainfall?.built === true) },
    paint: {
      "circle-radius": RAINFALL_RADIUS_PX,
      "circle-color": ["get", "colour"],
      "circle-opacity": ["case", ["get", "compared"], state.opacity, 0],
      "circle-stroke-color": ["case", ["get", "compared"], RAINFALL_STROKE, ["get", "colour"]],
      "circle-stroke-width": 2,
      "circle-stroke-opacity": state.opacity,
    },
  });
}

/** The selected area (none yet), the drawing and field mode, on top of every raster layer. */
function addVectorLayers(map: MaplibreMap, rainfall: RainfallMap | null, state: MapLayers["rainfall"]): void {
  addRainfall(map, rainfall, state);
  showArea(map, null);
  map.addSource(FIELD, { type: "geojson", data: EMPTY });
  map.addLayer({
    id: `${FIELD}-accuracy`,
    type: "fill",
    source: FIELD,
    filter: ["==", ["get", "part"], "accuracy"],
    paint: { "fill-color": FIELD_COLOUR, "fill-opacity": 0.2, "fill-outline-color": FIELD_COLOUR },
  });
  map.addLayer({
    id: `${FIELD}-leg`,
    type: "line",
    source: FIELD,
    filter: ["==", ["get", "part"], "leg"],
    paint: { "line-color": "#ffffff", "line-width": 3, "line-dasharray": [2, 1] },
  });
  map.addLayer({
    id: `${FIELD}-position`,
    type: "circle",
    source: FIELD,
    filter: ["==", ["get", "part"], "position"],
    paint: { "circle-radius": 9, "circle-color": FIELD_COLOUR, "circle-stroke-color": "#ffffff", "circle-stroke-width": 3 },
  });
  map.addSource(DRAFT, { type: "geojson", data: EMPTY });
  map.addLayer({
    id: `${DRAFT}-line`,
    type: "line",
    source: DRAFT,
    filter: ["==", ["geometry-type"], "LineString"],
    paint: { "line-color": DRAFT_COLOUR, "line-width": 2, "line-dasharray": [2, 1] },
  });
  map.addLayer({
    id: `${DRAFT}-vertex`,
    type: "circle",
    source: DRAFT,
    filter: ["==", ["geometry-type"], "Point"],
    paint: { "circle-radius": 5, "circle-color": DRAFT_COLOUR, "circle-stroke-color": "#fff", "circle-stroke-width": 2 },
  });
}

function mercatorBox(map: MaplibreMap): MercatorBox {
  const bounds = map.getBounds();
  const southWest = MercatorCoordinate.fromLngLat(bounds.getSouthWest());
  const northEast = MercatorCoordinate.fromLngLat(bounds.getNorthEast());
  const toMetres = (unit: number) => (unit - 0.5) * 2 * WEB_MERCATOR_HALF_EXTENT_M;
  return [toMetres(southWest.x), -toMetres(southWest.y), toMetres(northEast.x), -toMetres(northEast.y)];
}

function viewCorners(map: MaplibreMap): [[number, number], [number, number], [number, number], [number, number]] {
  const bounds = map.getBounds();
  const [west, south, east, north] = [bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()];
  return [
    [west, north],
    [east, north],
    [east, south],
    [west, south],
  ];
}

/** How much of the map the search above and the sheet cover, in pixels at each side: what
 * the map brings into view goes in the part left free. */
function covered(map: MaplibreMap): { top: number; right: number; bottom: number; left: number } {
  const free = { top: 0, right: 0, bottom: 0, left: 0 };
  const box = map.getContainer().getBoundingClientRect();
  const app = map.getContainer().closest(".app");
  const search = app?.querySelector(".search-bar")?.getBoundingClientRect();
  const views = app?.querySelector(".map-views")?.getBoundingClientRect();
  const tools = app?.querySelector(".map-tools")?.getBoundingClientRect();
  const sheet = app?.querySelector(".sheet")?.getBoundingClientRect();
  if (sheet && sheet.height > 0) {
    // A sheet as wide as the map lies under it; a narrower one, at its left.
    if (sheet.width > box.width * WHOLE_WIDTH) {
      free.bottom = Math.max(0, box.bottom - sheet.top);
    } else {
      free.left = Math.max(0, sheet.right - box.left);
    }
  }
  if (tools && tools.width > 0) {
    free.right = Math.max(0, box.right - tools.left);
  }
  if (search && search.height > 0 && free.left === 0) {
    free.top = Math.max(0, (views && views.height > 0 ? views.bottom : search.bottom) - box.top);
  }
  // A sheet drawn all the way up leaves no room worth filling.
  return free.top + free.bottom < box.height * MOST_COVERED ? free : { ...free, bottom: 0 };
}

const visibility = (visible: boolean): "visible" | "none" => (visible ? "visible" : "none");

/** Draw the chosen layer of a detailed map as one image over its box, under the area's
 * outline; none removes it. */
function showParcelLayer(map: MaplibreMap, analysis: AreaAnalysis | null, layer: ParcelLayer | null): void {
  if (map.getLayer(PARCEL)) {
    map.removeLayer(PARCEL);
  }
  if (map.getSource(PARCEL)) {
    map.removeSource(PARCEL);
  }
  // The outline's own tint would change the colours the legend explains.
  if (map.getLayer(`${AREA}-fill`)) {
    map.setPaintProperty(`${AREA}-fill`, "fill-opacity", analysis && layer ? 0 : AREA_TINT);
  }
  if (!analysis || !layer) {
    return;
  }
  const [west, south, east, north] = analysis.bbox;
  map.addSource(PARCEL, {
    type: "image",
    url: `${window.location.origin}${layer.image}`,
    coordinates: [
      [west, north],
      [east, north],
      [east, south],
      [west, south],
    ],
  });
  map.addLayer(
    {
      id: PARCEL,
      type: "raster",
      source: PARCEL,
      paint: { "raster-opacity": layer.opacity, "raster-resampling": "nearest", "raster-fade-duration": 0 },
    },
    map.getLayer(`${AREA}-fill`) ? `${AREA}-fill` : undefined,
  );
}

/** The 3D view: the area's elevation tiles as MapLibre's terrain (the layers drape on
 * it), or none. A new area's tiles replace the previous area's. */
function showRelief(map: MaplibreMap, relief: ParcelRelief | null): void {
  const tiles = relief ? `${window.location.origin}${relief.tiles}` : null;
  const source = map.getSource(RELIEF);
  const current = source && "tiles" in source ? (source.tiles as string[] | undefined)?.[0] : undefined;
  if (source && current !== tiles) {
    map.setTerrain(null);
    map.removeSource(RELIEF);
  }
  if (!relief || !tiles) {
    if (map.getTerrain()) {
      map.setTerrain(null);
    }
    return;
  }
  if (!map.getSource(RELIEF)) {
    map.addSource(RELIEF, {
      type: "raster-dem",
      tiles: [tiles],
      tileSize: relief.tile_size,
      encoding: "terrarium",
      minzoom: relief.min_zoom,
      maxzoom: relief.max_zoom,
    });
  }
  map.setTerrain({ source: RELIEF, exaggeration: relief.exaggeration });
}

/** The soil column at the tapped point in 3D: the geological unit (paler) under the soil
 * layers, each extruded between its base and top; none removes it. */
/** The places named for water as rings over the detailed map; none removes them. */
function showPastWater(map: MaplibreMap, pastWater: PastWater | null): void {
  if (map.getLayer(PAST_WATER)) {
    map.removeLayer(PAST_WATER);
  }
  if (map.getSource(PAST_WATER)) {
    map.removeSource(PAST_WATER);
  }
  if (!pastWater) {
    return;
  }
  map.addSource(PAST_WATER, { type: "geojson", data: pastWaterFeatures(pastWater), attribution: pastWater.attribution });
  map.addLayer({
    id: PAST_WATER,
    type: "circle",
    source: PAST_WATER,
    paint: {
      "circle-radius": PAST_WATER_RADIUS_PX,
      "circle-color": "#ffffff",
      "circle-opacity": 0.6,
      "circle-stroke-color": PAST_WATER_COLOUR,
      "circle-stroke-width": 2,
    },
  });
}

function showColumn(map: MaplibreMap, features: FeatureCollection | null): void {
  for (const id of [`${COLUMN}-rock`, `${COLUMN}-soil`]) {
    if (map.getLayer(id)) {
      map.removeLayer(id);
    }
  }
  if (map.getSource(COLUMN)) {
    map.removeSource(COLUMN);
  }
  if (!features) {
    return;
  }
  map.addSource(COLUMN, { type: "geojson", data: features });
  for (const [part, opacity] of [
    ["rock", 0.5],
    ["soil", 0.95],
  ] as const) {
    map.addLayer({
      id: `${COLUMN}-${part}`,
      type: "fill-extrusion",
      source: COLUMN,
      filter: ["==", ["get", "part"], part],
      paint: {
        "fill-extrusion-color": ["get", "colour"],
        "fill-extrusion-base": ["get", "base"],
        "fill-extrusion-height": ["get", "height"],
        "fill-extrusion-opacity": opacity,
      },
    });
  }
}

/** A numbered marker per candidate spot. */
/** The places where water was seen (a filled dot) or looked for in vain (a white one with a
 * dark ring), and the wells with a right to it (a hollow one). Dots alone: a circle around one would read as water reaching that far. */
function showKnownWater(map: MaplibreMap, known: KnownWater | null): void {
  if (map.getLayer(KNOWN)) {
    map.removeLayer(KNOWN);
  }
  if (map.getSource(KNOWN)) {
    map.removeSource(KNOWN);
  }
  if (!known || known.places.length === 0) {
    return;
  }
  map.addSource(KNOWN, { type: "geojson", data: knownFeatures(known) });
  map.addLayer({
    id: KNOWN,
    type: "circle",
    source: KNOWN,
    paint: {
      "circle-radius": KNOWN_RADIUS_PX,
      "circle-color": ["match", ["get", "mark"], "wet", KNOWN_WATER_COLOUR, "#ffffff"],
      "circle-stroke-color": ["match", ["get", "mark"], "wet", "#ffffff", "right", KNOWN_WATER_COLOUR, KNOWN_DRY_COLOUR],
      "circle-stroke-width": 2,
    },
  });
}

function candidateMarkers(map: MaplibreMap, analysis: AreaAnalysis | null): Marker[] {
  return (analysis?.candidates ?? []).map((candidate) => {
    const element = document.createElement("div");
    const blocked = isBlocked(candidate.legal);
    element.className = blocked ? "candidate-marker blocked" : "candidate-marker";
    element.textContent = String(candidate.rank);
    element.title = blocked
      ? `${t("detailed.candidate", { rank: candidate.rank })} · ${t("detailed.blocked")}`
      : t("detailed.candidate", { rank: candidate.rank });
    return new Marker({ element }).setLngLat([candidate.longitude, candidate.latitude]).addTo(map);
  });
}

/** Hide each candidate's number that would cover a better one's; coming closer shows it. */
function keepApart(map: MaplibreMap, markers: readonly Marker[]): void {
  const shown: { x: number; y: number }[] = [];
  for (const marker of markers) {
    const at = map.project(marker.getLngLat());
    const free = shown.every((other) => Math.hypot(other.x - at.x, other.y - at.y) >= MARKER_GAP_PX);
    marker.getElement().classList.toggle("covered", !free);
    if (free) {
      shown.push(at);
    }
  }
}

/** Ask for one cadastral image of the current view, or hide the layer when off or zoomed out. */
function refreshCadastre(map: MaplibreMap, cadastre: MapConfig["cadastre"], layers: MapLayers): void {
  const visible = cadastreVisible(cadastre, map.getZoom()) && layers.cadastre.visible;
  if (map.getLayer(CADASTRE)) {
    map.setLayoutProperty(CADASTRE, "visibility", visibility(visible));
    map.setPaintProperty(CADASTRE, "raster-opacity", layers.cadastre.opacity);
  }
  if (!visible) {
    return;
  }
  const canvas = map.getCanvas();
  const size = imageSize(canvas.clientWidth, canvas.clientHeight, window.devicePixelRatio, cadastre.max_image_px);
  const url = cadastreImageUrl(cadastre, mercatorBox(map), size);
  const coordinates = viewCorners(map);
  const source = map.getSource<ImageSource>(CADASTRE);
  if (source) {
    source.updateImage({ url, coordinates });
  } else {
    map.addSource(CADASTRE, { type: "image", url, coordinates });
    map.addLayer(
      {
        id: CADASTRE,
        type: "raster",
        source: CADASTRE,
        paint: { "raster-fade-duration": 0, "raster-opacity": layers.cadastre.opacity },
      },
      map.getLayer(`${AREA}-fill`) ? `${AREA}-fill` : undefined,
    );
  }
}

/** The national layers drawn by the map: none until the map is built. */
function drawnNational(national: NationalMap | null): NationalMap["layers"] {
  return national?.built ? national.layers : [];
}

/** Apply the panel's choices to the map's layers. */
function applyLayers(
  map: MaplibreMap,
  config: MapConfig,
  national: NationalMap | null,
  rainfall: RainfallMap | null,
  layers: MapLayers,
): void {
  if (map.getLayer(RAINFALL)) {
    const { visible, opacity } = layers.rainfall;
    map.setLayoutProperty(RAINFALL, "visibility", visibility(visible && rainfall?.built === true));
    map.setPaintProperty(RAINFALL, "circle-opacity", ["case", ["get", "compared"], opacity, 0]);
    map.setPaintProperty(RAINFALL, "circle-stroke-opacity", opacity);
  }
  for (const layer of drawnNational(national)) {
    const state = layers.national[layer.id];
    map.setLayoutProperty(nationalId(layer.id), "visibility", visibility(state?.visible === true));
    map.setPaintProperty(nationalId(layer.id), "raster-opacity", state?.opacity ?? layer.opacity);
  }
  for (const base of config.base_maps) {
    map.setLayoutProperty(baseId(base.id), "visibility", visibility(base.id === layers.base));
  }
  for (const overlay of config.overlays) {
    const state = layers.overlays[overlay.id];
    for (const id of [overlayId(overlay.id), ...overlay.regional.map((r) => regionalId(r.id))]) {
      map.setLayoutProperty(id, "visibility", visibility(state?.visible === true));
      map.setPaintProperty(id, "raster-opacity", state?.opacity ?? overlay.opacity);
    }
  }
  if (map.getLayer(CADASTRE)) {
    map.setPaintProperty(CADASTRE, "raster-opacity", layers.cadastre.opacity);
  }
}

function initialStyle(config: MapConfig, national: NationalMap | null, layers: MapLayers): StyleSpecification {
  const origin = window.location.origin;
  const sources: Record<string, RasterSourceSpecification> = {};
  const nationalAttribution = national ? national.attributions.join(", ") : "";
  for (const layer of drawnNational(national)) {
    sources[nationalId(layer.id)] = {
      type: "raster",
      tiles: overlayTiles(layer, origin),
      tileSize: layer.tile_size,
      minzoom: layer.min_zoom,
      maxzoom: layer.max_zoom,
      // Tiles outside the regions built are never requested.
      ...(national?.bounds ? { bounds: national.bounds } : {}),
      attribution: nationalAttribution,
    };
  }
  for (const base of config.base_maps) {
    sources[baseId(base.id)] = {
      type: "raster",
      tiles: base.tiles,
      tileSize: base.tile_size,
      maxzoom: base.max_zoom,
      attribution: base.attribution,
    };
  }
  for (const overlay of config.overlays) {
    sources[overlayId(overlay.id)] = {
      type: "raster",
      tiles: overlayTiles(overlay, origin),
      tileSize: overlay.tile_size,
      minzoom: overlay.min_zoom,
      maxzoom: overlay.max_zoom,
      attribution: overlay.attribution,
    };
    for (const regional of overlay.regional) {
      sources[regionalId(regional.id)] = {
        type: "raster",
        tiles: overlayTiles(regional, origin).map((tile) => clipTemplate(regional.area_ids, overlay.tile_size, tile)),
        tileSize: overlay.tile_size,
        minzoom: regional.min_zoom,
        maxzoom: regional.max_zoom,
        // Tiles outside the areas' box are never requested.
        bounds: regional.bounds,
        attribution: regional.attribution,
      };
    }
  }
  const styleLayers: LayerSpecification[] = [
    ...config.base_maps.map(
      (base): LayerSpecification => ({
        id: baseId(base.id),
        type: "raster",
        source: baseId(base.id),
        layout: { visibility: visibility(base.id === layers.base) },
      }),
    ),
    // The national map over the base map and under the official layers.
    ...drawnNational(national).map(
      (layer): LayerSpecification => ({
        id: nationalId(layer.id),
        type: "raster",
        source: nationalId(layer.id),
        layout: { visibility: visibility(layers.national[layer.id]?.visible === true) },
        paint: { "raster-opacity": layers.national[layer.id]?.opacity ?? layer.opacity, "raster-resampling": "nearest" },
      }),
    ),
    ...config.overlays.flatMap((overlay): LayerSpecification[] => {
      const state = layers.overlays[overlay.id];
      const layout = { visibility: visibility(state?.visible === true) };
      const paint = { "raster-opacity": state?.opacity ?? overlay.opacity };
      // The national layer, then its regional layers right above it.
      return [
        { id: overlayId(overlay.id), type: "raster", source: overlayId(overlay.id), minzoom: overlay.min_zoom, layout, paint },
        ...overlay.regional.map(
          (r): LayerSpecification => ({
            id: regionalId(r.id),
            type: "raster",
            source: regionalId(r.id),
            minzoom: r.min_zoom,
            layout,
            paint,
          }),
        ),
      ];
    }),
  ];
  return { version: 8, sources, layers: styleLayers };
}

export function MapView({
  config,
  national,
  rainfall,
  area,
  parcel,
  layers,
  tapped,
  draft,
  section,
  field,
  goTo,
  onZoom,
  onTap,
  onDraw,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MaplibreMap | null>(null);
  const markerRef = useRef<Marker | null>(null);
  const candidatesRef = useRef<Marker[]>([]);
  // The handlers registered once read the latest choices and callbacks through these.
  const layersRef = useRef(layers);
  const onZoomRef = useRef(onZoom);
  const onTapRef = useRef(onTap);
  const onDrawRef = useRef(onDraw);
  const drawingRef = useRef(draft !== null);
  const [loaded, setLoaded] = useState(false);
  // Areas whose boundary could not be read: their regional layers are not drawn.
  const [missingAreas, setMissingAreas] = useState<string[]>([]);

  // Regional tiles are clipped to their areas; each boundary is read once per page, and a
  // boundary that failed is not asked again for every tile (a reload asks again).
  useEffect(() => {
    const boundaries = new Map<string, Promise<AreaBoundary>>();
    const loadArea = (areaId: string): Promise<AreaBoundary> => {
      let boundary = boundaries.get(areaId);
      if (!boundary) {
        boundary = fetchArea(areaId).catch((error: unknown) => {
          setMissingAreas((areas) => (areas.includes(areaId) ? areas : [...areas, areaId]));
          throw error;
        });
        boundaries.set(areaId, boundary);
      }
      return boundary;
    };
    addProtocol(CLIP_PROTOCOL, clipHandler(loadArea));
    return () => {
      removeProtocol(CLIP_PROTOCOL);
    };
  }, []);

  useEffect(() => {
    layersRef.current = layers;
    onZoomRef.current = onZoom;
    onTapRef.current = onTap;
    onDrawRef.current = onDraw;
    drawingRef.current = draft !== null;
  });

  useEffect(() => {
    if (!container.current) {
      return;
    }
    const { cadastre, initial_view: view } = config;
    const map = new MaplibreMap({
      container: container.current,
      center: [view.longitude, view.latitude],
      zoom: view.zoom,
      // An untiled image is drawn north-up: no rotation or tilt.
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
      // An image source carries no attribution of its own: the control names Catastro.
      // Compact: every layer switched on adds its source, and the full list would cover a
      // phone's map; the "i" button opens it.
      attributionControl: false,
      style: initialStyle(config, national, layersRef.current),
    });
    // At the left, clear of the thumb's buttons; the sheet pushes it up (styles.css).
    map.addControl(new AttributionControl({ compact: true, customAttribution: cadastre.attribution }), "bottom-left");
    // MapLibre opens a compact list when it is first drawn; it starts folded instead.
    container.current.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
    map.touchZoomRotate.disableRotation();
    map.keyboard.disableRotation();
    map.addControl(new NavigationControl({ showCompass: false }), "bottom-right");
    mapRef.current = map;

    let timer: ReturnType<typeof setTimeout> | undefined;
    map.on("movestart", () => {
      clearTimeout(timer);
    });
    map.on("moveend", () => {
      clearTimeout(timer);
      onZoomRef.current(map.getZoom());
      timer = setTimeout(() => {
        refreshCadastre(map, cadastre, layersRef.current);
      }, cadastre.refresh_delay_ms);
    });
    let click: ReturnType<typeof setTimeout> | undefined;
    map.on("click", (event) => {
      clearTimeout(click);
      const { lng, lat } = event.lngLat;
      if (drawingRef.current) {
        onDrawRef.current(lng, lat);
        return;
      }
      const at = map.getZoom();
      click = setTimeout(() => {
        onTapRef.current(lng, lat, at);
      }, DOUBLE_CLICK_MS);
    });
    map.on("dblclick", () => {
      clearTimeout(click);
    });
    map.on("load", () => {
      addVectorLayers(map, rainfall, layersRef.current.rainfall);
      // The first view was asked for the whole map: into the part left free.
      const sides = covered(map);
      map.panBy([(sides.right - sides.left) / 2, (sides.bottom - sides.top) / 2], { animate: false });
      setLoaded(true);
      onZoomRef.current(map.getZoom());
      refreshCadastre(map, cadastre, layersRef.current);
    });
    return () => {
      clearTimeout(timer);
      clearTimeout(click);
      mapRef.current = null;
      map.remove();
    };
  }, [config, national, rainfall]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    applyLayers(map, config, national, rainfall, layers);
  }, [layers, loaded, config, national, rainfall]);

  // Only switching the cadastre on or off asks Catastro for an image; opacity does not.
  const cadastreOn = layers.cadastre.visible;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    refreshCadastre(map, config.cadastre, layersRef.current);
  }, [cadastreOn, loaded, config]);

  useEffect(() => {
    const map = mapRef.current;
    markerRef.current?.remove();
    markerRef.current = map && tapped ? new Marker().setLngLat([tapped[0], tapped[1]]).addTo(map) : null;
  }, [tapped, loaded]);

  // The drawing: its vertices on the map, a crosshair, and no zoom on a double click.
  const drawing = draft !== null;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    const shown = draft ?? (section ? { mode: "line" as const, vertices: [...section] } : null);
    void map.getSource<GeoJSONSource>(DRAFT)?.setData(draftFeatures(shown));
    map.getCanvas().style.cursor = drawing ? "crosshair" : "";
    if (drawing) {
      map.doubleClickZoom.disable();
    } else {
      map.doubleClickZoom.enable();
    }
  }, [draft, section, drawing, loaded]);

  // The section's line, brought into the strip of map its page leaves uncovered.
  useEffect(() => {
    const map = mapRef.current;
    const [start, end] = section ?? [];
    if (!map || !loaded || !start || !end) {
      return;
    }
    map.resize();
    const bounds = new LngLatBounds([start[0], start[1]], [start[0], start[1]]).extend([end[0], end[1]]);
    const sheet = map.getContainer().clientHeight * SECTION_SHEET;
    map.fitBounds(bounds, { padding: { top: 20, left: 40, right: 40, bottom: sheet + 20 }, animate: false });
  }, [section, loaded]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    // A failed search or a cleared selection leaves no outline the card no longer shows.
    showArea(map, area);
  }, [area, loaded]);

  // The land fills what the sheet leaves free: once chosen, again once its answer, which
  // needs more of the screen, is there, and back from a section, which showed its line. A
  // town is not gone back to: the map has moved on to its parcels.
  const analysisId = parcel?.analysis.id ?? null;
  const sectionShown = section !== null;
  const wasSection = useRef(false);
  useEffect(() => {
    const map = mapRef.current;
    const back = wasSection.current;
    wasSection.current = sectionShown;
    if (!map || !loaded || !area || sectionShown || (back && !landOf(area))) {
      return;
    }
    const point = area.geometry.type === "Point" && analysisId === null;
    const [lon, lat] = area.centre;
    const [west, south, east, north] = point
      ? [lon - POINT_BOX_DEG, lat - POINT_BOX_DEG, lon + POINT_BOX_DEG, lat + POINT_BOX_DEG]
      : (parcel?.analysis.bbox ?? area.bbox);
    const maxZoom = Math.max(...config.base_maps.map((b) => b.max_zoom));
    const sides = covered(map);
    const margin = config.area_padding_px;
    map.fitBounds(
      [
        [west, south],
        [east, north],
      ],
      {
        padding: { top: sides.top + margin, right: sides.right + margin, bottom: sides.bottom + margin, left: sides.left + margin },
        maxZoom: point ? Math.min(config.point_zoom, maxZoom) : maxZoom,
        animate: false,
      },
    );
    // Only a new area or a new analysis moves the map, not another layer of the same one.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [area, analysisId, sectionShown, loaded, config]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded || !goTo) {
      return;
    }
    const sides = covered(map);
    const offset: [number, number] = [(sides.left - sides.right) / 2, (sides.top - sides.bottom) / 2];
    const zoom = Math.max(map.getZoom(), goTo.zoom);
    map.easeTo(goTo.centre ? { center: [goTo.centre[0], goTo.centre[1]], zoom, offset } : { zoom });
  }, [goTo, loaded]);

  // The detailed map drawn: redrawn only when its analysis or its layer changes.
  const analysis = parcel?.analysis ?? null;
  const parcelLayer = parcel?.layer ?? null;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    showParcelLayer(map, analysis, parcelLayer);
  }, [analysis, parcelLayer, loaded]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    candidatesRef.current = candidateMarkers(map, analysis);
    const apart = () => {
      keepApart(map, candidatesRef.current);
    };
    apart();
    map.on("move", apart);
    return () => {
      map.off("move", apart);
      for (const marker of candidatesRef.current) {
        marker.remove();
      }
      candidatesRef.current = [];
    };
  }, [analysis, loaded]);

  const known = analysis?.known_water ?? null;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    showKnownWater(map, known);
  }, [known, loaded]);

  const pastWater = parcel?.pastWater ?? null;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    showPastWater(map, pastWater);
  }, [pastWater, loaded]);

  // The 3D view: off until asked for, and only where WebGL2 can draw it.
  const relief = parcel?.relief ?? null;
  const soil = parcel?.soil ?? null;
  const webGl2 = useMemo(() => hasWebGl2(), []);
  const [threeD, setThreeD] = useState(false);
  const [pitch, setPitch] = useState(0);
  const shown3d = threeD && relief !== null && webGl2;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    showRelief(map, shown3d ? relief : null);
    if (shown3d) {
      map.touchPitch.enable();
    } else {
      map.touchPitch.disable();
      // Only back from a tilt: a needless move would make every overlay ask again.
      if (map.getPitch() !== 0) {
        map.easeTo({ pitch: 0 });
      }
    }
  }, [shown3d, relief, loaded]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    showColumn(map, shown3d && soil ? columnFeatures(soil, relief) : null);
  }, [shown3d, relief, soil, loaded]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    const follow = () => {
      setPitch(Math.round(map.getPitch()));
    };
    map.on("pitchend", follow);
    return () => {
      map.off("pitchend", follow);
    };
  }, [loaded]);
  function onThreeD() {
    const map = mapRef.current;
    const next = !threeD;
    setThreeD(next);
    if (map && next && relief) {
      map.easeTo({ pitch: Math.min(relief.pitch_deg, map.getMaxPitch()) });
    }
  }

  // Field mode: the position, its accuracy and the leg to the spot; an arrow for the
  // heading while moving; the spot's marker; and the map kept on the position if following.
  const fix = field?.fix ?? null;
  const target = field?.target ?? null;
  const follow = field?.follow ?? false;
  const headingRef = useRef<Marker | null>(null);
  const targetRef = useRef<Marker | null>(null);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded) {
      return;
    }
    void map.getSource<GeoJSONSource>(FIELD)?.setData(fieldFeatures(field));
  }, [field, loaded]);
  useEffect(() => {
    const map = mapRef.current;
    headingRef.current?.remove();
    headingRef.current = null;
    if (!map || !loaded || fix?.heading_deg == null) {
      return;
    }
    const element = document.createElement("div");
    element.className = "heading-marker";
    element.setAttribute("aria-hidden", "true");
    headingRef.current = new Marker({ element, rotation: fix.heading_deg, rotationAlignment: "map" })
      .setLngLat([fix.longitude, fix.latitude])
      .addTo(map);
  }, [fix, loaded]);
  useEffect(() => {
    const map = mapRef.current;
    targetRef.current?.remove();
    targetRef.current = null;
    if (!map || !loaded || !target) {
      return;
    }
    const element = document.createElement("div");
    element.className = "target-marker";
    element.title = t("field.targetHeading", { rank: target.rank });
    targetRef.current = new Marker({ element }).setLngLat([target.longitude, target.latitude]).addTo(map);
  }, [target, loaded]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loaded || !fix || !follow) {
      return;
    }
    const maxZoom = Math.max(...config.base_maps.map((b) => b.max_zoom));
    map.jumpTo({ center: [fix.longitude, fix.latitude], zoom: Math.max(map.getZoom(), Math.min(config.point_zoom, maxZoom)) });
  }, [fix, follow, loaded, config]);

  const label = area ? areaHeading(area) : t("app.tagline");
  return (
    <div className="map-wrapper">
      <div
        ref={container}
        className="map"
        role="region"
        aria-label={label}
        data-area={area ? `${area.origin}:${area.label ?? ""}` : ""}
        data-draft={draft ? `${draft.mode}:${String(draft.vertices.length)}` : ""}
        data-base={loaded ? layers.base : ""}
        data-overlays={loaded ? describeOverlays(config, layers) : ""}
        data-regional={loaded ? describeRegional(config, layers) : ""}
        data-national={loaded ? describeNational(national, layers) : ""}
        data-rainfall={loaded && layers.rainfall.visible && rainfall?.built ? String(rainfall.layer?.stations.length ?? 0) : ""}
        data-parcel={loaded ? describeParcel(analysis, parcelLayer?.id ?? null) : ""}
        data-field={loaded ? describeField(field) : ""}
        data-known-water={loaded && known ? String(known.places.length) : ""}
        data-past-water={loaded && pastWater ? String(pastWater.points.length) : ""}
        data-relief={relief ? (webGl2 ? (shown3d ? "on" : "off") : "unavailable") : ""}
        data-pitch={String(pitch)}
        data-column={shown3d && soil ? String(soil.layers.length) : ""}
      />
      {loaded && relief && (
        <div className="relief-control" data-relief-control="">
          {webGl2 ? (
            <>
              <button type="button" aria-label={shown3d ? t("relief.off") : t("relief.toggle")} aria-pressed={shown3d} onClick={onThreeD}>
                3D
              </button>
              {shown3d && (
                <label>
                  {t("relief.pitch")}
                  <input
                    type="range"
                    min={0}
                    max={relief.pitch_deg}
                    value={pitch}
                    onChange={(event) => {
                      const value = Number(event.target.value);
                      setPitch(value);
                      mapRef.current?.setPitch(value);
                    }}
                  />
                </label>
              )}
              {shown3d && (
                <p className="map-hint">
                  {t("relief.note", { exaggeration: relief.exaggeration, scale: relief.column.height_per_m })}
                </p>
              )}
            </>
          ) : (
            <p className="map-hint">{t("relief.noWebGl")}</p>
          )}
        </div>
      )}
      {missingAreas.length > 0 && <p className="map-hint">{t("map.areaMissing", { areas: missingAreas.map((id) => lookup(`area.${id}`, id)).join(", ") })}</p>}
    </div>
  );
}
