// Copyright (c) 2026 Almoon-D. All rights reserved.
// The API's answers, as the server defines them (src/subphora/api/), and how to ask.

export type Position = readonly [number, number];

export interface Provenance {
  service_id: string;
  publisher: string;
  attribution: string;
  retrieved_at: string;
}

export interface Parcel {
  reference: string;
  area_m2: number;
  municipality: string;
  province: string;
  province_code: string;
  region_code: string;
  geometry: { type: "MultiPolygon"; coordinates: Position[][][] };
  bbox: readonly [number, number, number, number];
  reference_point: Position;
  reference_point_local: { crs: string; x: number; y: number };
  sources: Provenance[];
}

export interface BaseMap {
  id: string;
  service_id: string;
  tiles: string[];
  tile_size: number;
  max_zoom: number;
  attribution: string;
}

/** How detailed and recent a layer is, as its publisher states it; null: not stated. */
export interface LayerDetail {
  scale_denominator: number | null;
  cell_m: number | null;
  edition: number | null;
}

/** A regional layer of a theme: drawn and asked only inside its areas (decision 0023). */
export interface RegionalOverlay {
  id: string;
  service_id: string;
  publisher: string;
  tiles: string[];
  proxied: boolean;
  min_zoom: number;
  /** The deepest zoom its service draws; MapLibre enlarges that level beyond it. */
  max_zoom: number;
  area_ids: string[];
  /** West, south, east, north: the box enclosing its areas. */
  bounds: [number, number, number, number];
  legend_url: string | null;
  feature_info: boolean;
  attribution: string;
  detail: LayerDetail;
}

/** One map theme: its national layer (tiles from its service, or the API's relative proxy
 * route) and the regional layers drawn over it inside their areas. */
export interface Overlay {
  id: string;
  group: string;
  service_id: string;
  tiles: string[];
  proxied: boolean;
  tile_size: number;
  min_zoom: number;
  max_zoom: number;
  opacity: number;
  visible: boolean;
  /** Null: the service has no legend a person can read. */
  legend_url: string | null;
  /** Whether a tap asks the API what the national layer holds. */
  feature_info: boolean;
  attribution: string;
  publisher: string;
  detail: LayerDetail;
  regional: RegionalOverlay[];
}

/** An area's official boundary, rounded to a grid shared by every area. */
export interface AreaBoundary {
  id: string;
  kind: "region" | "district";
  bbox: [number, number, number, number];
  geometry: { type: "MultiPolygon"; coordinates: Position[][][] };
  source: Provenance;
  grid_deg: number;
}

/** Field mode's settings (config/defaults/field.yaml). */
export interface FieldConfig {
  /** A position is "at the spot" within this distance, and never with a worse accuracy. */
  at_spot_m: number;
  note_max_chars: number;
  geolocation: { high_accuracy: boolean; timeout_ms: number; maximum_age_ms: number };
  track_min_interval_s: number;
  track_min_distance_m: number;
  /** The most records a sync request carries. */
  sync_batch_size: number;
  /** How often the outbox tries again while records wait. */
  sync_retry_s: number;
  media_max_bytes: number;
  media_types: string[];
}

/** A map layer an offline pack does not carry, and why (hard rule 4). */
export interface ExcludedLayer {
  id: string;
  kind: "base_map" | "cadastre" | "overlay" | "regional";
  service_id: string;
  /** Its terms forbid storing it, were not read for that use, or packs.yaml leaves it out. */
  reason: "forbidden" | "not_evaluated" | "not_chosen";
}

/** Offline packs' settings (config/defaults/packs.yaml). */
export interface PacksConfig {
  buffer_m: number;
  min_zoom: number;
  max_zoom: number;
  max_bytes: number;
  base_maps: { id: string; tile_bytes: number }[];
  /** National tile layers, stored as tiles and as the detailed map's images. */
  layers: string[];
  national_tile_bytes: number;
  parcel_image_bytes: number;
  concurrency: number;
  retries: number;
  progress_every: number;
  network_timeout_ms: number;
  /** An area's geometry is stored only when every source of it is one of these. */
  storable_services: string[];
  excluded: ExcludedLayer[];
}

export interface MapConfig {
  initial_view: { longitude: number; latitude: number; zoom: number };
  area_padding_px: number;
  /** The zoom a selected point is shown at. */
  point_zoom: number;
  /** How long a drawn cross-section's line may be, in metres. */
  section: {
    min_length_m: number;
    max_length_m: number;
    /** The line drawn for a tapped point, and how the page changes it. */
    from_tap: { length_m: number; lengths_m: number[]; turn_deg: number };
  };
  field: FieldConfig;
  packs: PacksConfig;
  search: {
    /** The browser stops adding vertices to a drawn polygon here. */
    max_vertices: number;
    /** How many of this session's areas the panel lists. */
    session_areas: number;
  };
  /** The first is the default. */
  base_maps: BaseMap[];
  cadastre: {
    service_id: string;
    url: string;
    params: Record<string, string>;
    min_zoom: number;
    refresh_delay_ms: number;
    max_image_px: number;
    attribution: string;
    visible: boolean;
    opacity: number;
  };
  overlay_groups: string[];
  overlays: Overlay[];
}

export type FallbackReason = "no_feature" | "upstream_error" | "upstream_timeout" | "boundary_unavailable";

/** The allowed fields of one theme's features under a tapped point, from the layer that
 * answered, and the regional layers asked before it that gave no answer. */
export interface FeatureInfo {
  layer_id: string;
  features: { fields: { name: string; value: string }[] }[];
  source: Provenance;
  answered_by: {
    level: "national" | "regional";
    layer_id: string;
    publisher: string;
    detail: LayerDetail;
    area_id: string | null;
  };
  fallbacks: { layer_id: string; reason: FallbackReason }[];
}

export type AoiOrigin =
  | "cadastral"
  | "sigpac_enclosure"
  | "sigpac_parcel"
  | "municipality"
  | "place"
  | "street"
  | "address"
  | "coordinates"
  | "drawn_point"
  | "drawn_polygon"
  | "farm";

export type AoiGeometry =
  | { type: "Point"; coordinates: Position }
  | { type: "MultiPolygon"; coordinates: Position[][][] };

/** The area the rest of the app analyses, whatever found it (src/subphora/domain/aoi.py). */
export interface AreaOfInterest {
  origin: AoiOrigin;
  /** A reference, an address, typed coordinates; null for a drawn polygon. */
  label: string | null;
  geometry: AoiGeometry;
  bbox: readonly [number, number, number, number];
  centre: Position;
  centre_local: { crs: string; x: number; y: number };
  /** Null for a point. */
  area_m2: number | null;
  municipality: string | null;
  province: string;
  province_code: string;
  region_code: string;
  /** False where only the territory's box placed the point (Ceuta, Melilla). */
  land_checked: boolean;
  sources: Provenance[];
  parcel: Parcel | null;
  /** The parcels of one of the owner's farms (decision 0051); empty for any other area. An
   * area kept before farms existed has none. */
  references?: string[];
}

/** One reading of the search text; `resolve` is the API path that returns its area. */
export interface Interpretation {
  kind: "cadastral" | "sigpac" | "coordinates" | "place";
  origin: AoiOrigin;
  label: string;
  detail: string | null;
  position: Position | null;
  resolve: string;
}

/** Why a search, a choice or a drawing gave no area: the server's codes, then the two the
 * browser adds. */
export const SEARCH_FAILURES = [
  "empty_query",
  "malformed_reference",
  "malformed_sigpac",
  "malformed_coordinates",
  "wrong_utm_zone",
  "outside_country",
  "invalid_polygon",
  "territory_not_supported",
  "not_found",
  "no_match",
  "upstream_timeout",
  "upstream_error",
  "network",
  "unexpected",
] as const;

export type SearchFailure = (typeof SEARCH_FAILURES)[number];

/** A failure, and the service it came from when one is named (`catastro-wfs-parcels`…). */
export interface Failed {
  ok: false;
  failure: SearchFailure;
  source: string | null;
}

export type SearchResult = { ok: true; interpretations: Interpretation[] } | Failed;
export type AreaResult = { ok: true; area: AreaOfInterest } | Failed;

type Fetch = typeof fetch;

function isFailure(code: unknown): code is SearchFailure {
  return typeof code === "string" && (SEARCH_FAILURES as readonly string[]).includes(code);
}

/** The body of a successful answer, or the failure it reports. Never throws. */
async function ask(request: () => Promise<Response>): Promise<{ ok: true; body: unknown } | Failed> {
  let response: Response;
  try {
    response = await request();
  } catch {
    return { ok: false, failure: "network", source: null };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return { ok: false, failure: "unexpected", source: null };
  }
  if (response.ok) {
    return { ok: true, body };
  }
  const record = typeof body === "object" && body !== null ? (body as Record<string, unknown>) : {};
  const source = typeof record.source === "string" ? record.source : null;
  return { ok: false, failure: isFailure(record.code) ? record.code : "unexpected", source };
}

/** Every reading of what was typed. */
export async function searchText(text: string, fetchFn: Fetch = fetch): Promise<SearchResult> {
  const answer = await ask(() => fetchFn(`/api/search?${new URLSearchParams({ q: text.trim() }).toString()}`));
  if (!answer.ok) {
    return answer;
  }
  return { ok: true, interpretations: (answer.body as { interpretations: Interpretation[] }).interpretations };
}

/** The area an interpretation resolves to; only the API's own /api/aoi/ paths are asked. */
export async function resolveArea(path: string, fetchFn: Fetch = fetch): Promise<AreaResult> {
  if (!path.startsWith("/api/aoi/")) {
    return { ok: false, failure: "unexpected", source: null };
  }
  const answer = await ask(() => fetchFn(path));
  return answer.ok ? { ok: true, area: answer.body as AreaOfInterest } : answer;
}

/** A point clicked on the map while drawing one. */
export function drawnPoint(lon: number, lat: number, fetchFn: Fetch = fetch): Promise<AreaResult> {
  const query = new URLSearchParams({ crs: "OGC:CRS84", x: String(lon), y: String(lat), origin: "drawn_point" });
  return resolveArea(`/api/aoi/point?${query.toString()}`, fetchFn);
}

/** The whole parcel a tap falls on (SIGPAC's); "not_found" on a road, water or a town. */
export function parcelAt(lon: number, lat: number, fetchFn: Fetch = fetch): Promise<AreaResult> {
  const query = new URLSearchParams({ lon: String(lon), lat: String(lat) });
  return resolveArea(`/api/aoi/parcel?${query.toString()}`, fetchFn);
}

/** A polygon drawn on the map: its vertices, the ring closed here. */
export async function drawnPolygon(vertices: readonly Position[], fetchFn: Fetch = fetch): Promise<AreaResult> {
  const first = vertices[0];
  const ring = first ? [...vertices, first] : [];
  const answer = await ask(() =>
    fetchFn("/api/aoi/polygon", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ type: "Polygon", coordinates: [ring] }),
    }),
  );
  return answer.ok ? { ok: true, area: answer.body as AreaOfInterest } : answer;
}

export async function fetchMapConfig(fetchFn: Fetch = fetch): Promise<MapConfig> {
  const response = await fetchFn("/api/map");
  if (!response.ok) {
    throw new Error(`GET /api/map answered ${String(response.status)}`);
  }
  return (await response.json()) as MapConfig;
}

/** Why a tap on a layer got no answer: the server's codes, then the two the browser adds. */
export const INFO_FAILURES = [
  "no_feature_info",
  "upstream_timeout",
  "upstream_error",
  "network",
  "unexpected",
] as const;

export type InfoFailure = (typeof INFO_FAILURES)[number];

export type InfoResult =
  | { ok: true; layerId: string; info: FeatureInfo }
  | { ok: false; layerId: string; failure: InfoFailure };

function isInfoFailure(code: unknown): code is InfoFailure {
  return typeof code === "string" && (INFO_FAILURES as readonly string[]).includes(code);
}

/** What the layer has at (lon, lat), asked at the map's zoom. Never throws. */
export async function fetchFeatureInfo(
  layerId: string,
  lon: number,
  lat: number,
  zoom: number,
  fetchFn: Fetch = fetch,
): Promise<InfoResult> {
  const query = new URLSearchParams({ lon: lon.toFixed(6), lat: lat.toFixed(6), zoom: zoom.toFixed(2) });
  let response: Response;
  try {
    response = await fetchFn(`/api/layers/${encodeURIComponent(layerId)}/info?${query.toString()}`);
  } catch {
    return { ok: false, layerId, failure: "network" };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return { ok: false, layerId, failure: "unexpected" };
  }
  if (response.ok) {
    return { ok: true, layerId, info: body as FeatureInfo };
  }
  const code = typeof body === "object" && body !== null && "code" in body ? body.code : null;
  return { ok: false, layerId, failure: isInfoFailure(code) ? code : "unexpected" };
}

/** An area's boundary, for drawing a regional layer inside it. Throws when it cannot. */
export async function fetchArea(areaId: string, fetchFn: Fetch = fetch): Promise<AreaBoundary> {
  const response = await fetchFn(`/api/areas/${encodeURIComponent(areaId)}`);
  if (!response.ok) {
    throw new Error(`GET /api/areas/${areaId} answered ${String(response.status)}`);
  }
  return (await response.json()) as AreaBoundary;
}

/** One class of a national layer's legend: values from `min` (inclusive) to `max`. */
export interface LegendClass {
  min: number | null;
  max: number | null;
  colour: string;
}

/** A layer of the national map: PNG tiles from the API (a relative route). */
export interface NationalLayer {
  id: string;
  variable: string;
  tiles: string[];
  min_zoom: number;
  max_zoom: number;
  tile_size: number;
  opacity: number;
  visible: boolean;
  /** "index", "confidence", "deg", "m" or "twi". */
  unit: string;
  legend: LegendClass[];
}

export interface NationalRegion {
  id: string;
  name: string;
  bbox: [number, number, number, number];
  built_at: string;
}

/** The national water-potential map; `built` is false before the first build. */
export interface NationalMap {
  /** A relative potential index until the model is calibrated: never a probability. */
  kind: "index";
  built: boolean;
  rendered_at: string | null;
  bounds: [number, number, number, number] | null;
  regions: NationalRegion[];
  layers: NationalLayer[];
  attributions: string[];
}

export async function fetchNational(fetchFn: Fetch = fetch): Promise<NationalMap> {
  const response = await fetchFn("/api/national");
  if (!response.ok) {
    throw new Error(`GET /api/national answered ${String(response.status)}`);
  }
  return (await response.json()) as NationalMap;
}

/** Why a station's year is or is not compared with its normal. */
export type RainfallState = "compared" | "incomplete_year" | "no_normal";

export interface MonthTotal {
  /** The month's first day (YYYY-MM-DD). */
  month: string;
  /** Null: AEMET published no total for the month. */
  total_mm: number | null;
}

/** One AEMET station's last hydrological year against its normal: a point, never interpolated. */
export interface StationRainfall {
  station: string;
  name: string;
  province: string;
  longitude: number;
  latitude: number;
  altitude_m: number | null;
  months: MonthTotal[];
  total_mm: number | null;
  normal_mm: number | null;
  normal_years: number | null;
  percent_of_normal: number | null;
  state: RainfallState;
}

export interface RainfallLayer {
  first_month: string;
  last_month: string;
  built_at: string;
  source: Provenance;
  stations: StationRainfall[];
}

/** The recent-rainfall context layer (not a model input); `built` is false before the first build. */
export interface RainfallMap {
  built: boolean;
  layer: RainfallLayer | null;
  /** Colours by the year's total as a percentage of the normal. */
  classes: LegendClass[];
  visible: boolean;
  opacity: number;
  tap_radius_px: number;
}

export async function fetchRainfall(fetchFn: Fetch = fetch): Promise<RainfallMap> {
  const response = await fetchFn("/api/national/rainfall");
  if (!response.ok) {
    throw new Error(`GET /api/national/rainfall answered ${String(response.status)}`);
  }
  return (await response.json()) as RainfallMap;
}

/** An input's value at a cell: a number, a category, or absent (no feature there). */
export interface InputValue {
  number: number | null;
  unit: string | null;
  at_least: boolean;
  category: string | null;
  label: string | null;
  absent: boolean;
}

export interface InputSource {
  service_id: string;
  publisher: string;
  attribution: string;
  retrieved_at: string;
  detail: LayerDetail;
  resolution_m: number | null;
}

export interface Contribution {
  criterion: string;
  weight: number;
  /** The weight renormalised over the inputs present. */
  share: number;
  value: InputValue;
  suitability: number;
  contribution: number;
  source: InputSource;
}

export interface MissingInput {
  criterion: string;
  weight: number;
  /** not_admitted: a criterion that enters only where validation shows it helps, and did
   * not help in this domain; it does not lower the confidence. */
  reason: "no_dataset" | "no_data" | "not_admitted";
}

export type ConfidenceLabel = "low" | "medium" | "high";

export interface Confidence {
  value: number;
  label: ConfidenceLabel;
  components: { id: string; weight: number; value: number; measured: boolean }[];
}

export type ValidationState = "validated" | "no_better_than_chance" | "not_enough_labels" | "not_validated";

export interface AucInterval {
  value: number;
  low: number;
  high: number;
  level: number;
}

/** How well the model discriminates known wells in one hydrogeological domain. */
export interface DomainValidation {
  /** A groundwater body's code, or "none" outside every body. */
  domain: string;
  label: string;
  state: ValidationState;
  design: "presence_absence" | "presence_background" | null;
  productive: number;
  dry: number;
  background: number;
  blocks: number;
  auc: AucInterval | null;
  calibration: { intercept: number; slope: number; level: number; brier_out_of_fold: number } | null;
  no_calibration: "not_validated" | "no_dry_labels" | "too_few_labels" | null;
  excluded_criteria: string[];
  labels_source: string;
  validated_at: string | null;
  /** The criteria that enter only where they improve the validation: how each fared here. */
  trials: CriterionTrial[];
}

/** A domain's validation with and without one criterion, and the gain's interval. */
export interface CriterionTrial {
  criterion: string;
  outcome: "improves" | "no_gain" | "not_measured";
  auc_without: AucInterval | null;
  auc_with: AucInterval | null;
  gain: number | null;
  gain_low: number | null;
  gain_high: number | null;
}

/** The calibrated probability of a productive well, only where the domain is calibrated. */
export interface Probability {
  value: number;
  low: number;
  high: number;
  level: number;
  domain: string;
}

export interface PotentialEstimate {
  /** "probability" only where the cell's domain is calibrated; the score stays the index. */
  kind: "index" | "probability";
  /** Null where no input is present: no estimate there. */
  score: number | null;
  confidence: Confidence;
  contributions: Contribution[];
  missing: MissingInput[];
  validation: DomainValidation;
  probability: Probability | null;
}

export interface CellExplanation {
  longitude: number;
  latitude: number;
  grid: string;
  region_id: string;
  region_name: string;
  cell_m: number;
  built_at: string;
  estimate: PotentialEstimate;
}

export const EXPLAIN_FAILURES = ["not_built", "outside_built_area", "unreadable", "network", "unexpected"] as const;

export type ExplainFailure = (typeof EXPLAIN_FAILURES)[number];

export type ExplainResult = { ok: true; explanation: CellExplanation } | { ok: false; failure: ExplainFailure };

/** The national map's estimate at (lon, lat), explained. Never throws. */
export async function fetchExplanation(lon: number, lat: number, fetchFn: Fetch = fetch): Promise<ExplainResult> {
  const query = new URLSearchParams({ lon: lon.toFixed(6), lat: lat.toFixed(6) });
  let response: Response;
  try {
    response = await fetchFn(`/api/national/explain?${query.toString()}`);
  } catch {
    return { ok: false, failure: "network" };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return { ok: false, failure: "unexpected" };
  }
  if (response.ok) {
    return { ok: true, explanation: body as CellExplanation };
  }
  const code = typeof body === "object" && body !== null && "code" in body ? body.code : null;
  const known = typeof code === "string" && (EXPLAIN_FAILURES as readonly string[]).includes(code);
  return { ok: false, failure: known ? (code as ExplainFailure) : "unexpected" };
}

// ── The legal filter (GET /api/legal, and every candidate) ─────────────────────────────

export type LegalState = "not_evaluated" | "probably_not_allowed" | "conditions_apply" | "no_blocking_rule" | "rules_not_loaded";

export type Outcome = "blocks" | "authorisation" | "check" | "notice" | "clear" | "not_applicable";

/** A text in every language the server speaks, by language code ("en" always). */
export type Translated = Readonly<Record<string, string>>;

export interface RuleSource {
  name: string;
  url: string;
  article: string;
  published: string;
  checked: string;
}

/** One rule evaluated at a place: `message` names its text (`legal.message.<message>`). */
export interface Finding {
  rule_id: string;
  area: string;
  title: Translated;
  source: RuleSource;
  outcome: Outcome;
  message: string;
  values: Readonly<Record<string, string | number>>;
  uncertain: Translated | null;
}

export interface NotLoaded {
  scope: "basin_plan" | "regional_law" | "district";
  area: string | null;
  reason: Translated;
}

export interface Authority {
  district: string;
  district_name: string;
  name: string;
  level: "state" | "regional";
  note: Translated | null;
}

export interface BodyStatus {
  code: string;
  name: string;
  quantitative_status: string | null;
  /** Null when the at-risk layer could not be read. */
  declared_at_risk: boolean | null;
  declaration: string | null;
}

/** The legal status of a place or a candidate: never blank (hard rule 2). */
export interface LegalStatus {
  state: LegalState;
  source: string;
  assessed_at: string;
  disclaimer: string;
  reason: string | null;
  region: string | null;
  authority: Authority | null;
  body: BodyStatus | null;
  findings: Finding[];
  not_loaded: NotLoaded[];
  permits: Translated[];
}

export interface SiteDistance {
  metres: number | null;
  reach_m: number;
}

/** What the legal filter measured at a candidate. */
export interface Site {
  water_point: SiteDistance;
  channel: SiteDistance | null;
}

export type LegalResult = { ok: true; status: LegalStatus } | { ok: false; failure: "network" | "unexpected" };

/** The API's path of the legal status at a point of a region. */
export function legalPath(lon: number, lat: number, region: string): string {
  const query = new URLSearchParams({ lon: lon.toFixed(7), lat: lat.toFixed(7), region });
  return `/api/legal?${query.toString()}`;
}

/** The legal status at a point of a region (an area's legal panel). Never throws. */
export async function fetchLegal(lon: number, lat: number, region: string, fetchFn: Fetch = fetch): Promise<LegalResult> {
  let response: Response;
  try {
    response = await fetchFn(legalPath(lon, lat, region));
  } catch {
    return { ok: false, failure: "network" };
  }
  if (!response.ok) {
    return { ok: false, failure: "unexpected" };
  }
  try {
    return { ok: true, status: (await response.json()) as LegalStatus };
  } catch {
    return { ok: false, failure: "unexpected" };
  }
}

export type DepthUnknown = "not_imported" | "outside_bodies" | "no_piezometer_nearby" | "no_ground_elevation";

export interface WaterTable {
  elevation_m: number;
  low_m: number;
  high_m: number;
  body: string;
  body_label: string;
  piezometers: number;
  nearest_m: number;
}

/** The depth to water at a spot: estimated with its range and source, or unknown and why. */
export interface DepthEstimate {
  state: "estimated" | "unknown";
  reason: DepthUnknown | null;
  ground_m: number | null;
  water_table: WaterTable | null;
  depth_m: number | null;
  low_m: number | null;
  high_m: number | null;
  /** Carbonate rock (possible karst): the depth is unreliable. */
  karst: boolean;
  /** The sources of the piezometers' levels used, national first; empty when unknown. */
  sources: LevelsSource[];
  /** The owner's wells used as private levels, nearest first (only in a tap's depth with
   * the wells; the area's candidates keep the public depth). */
  own_levels: OwnLevel[];
  /** The inventory's old wells it rests on where no piezometer is near enough; absent from
      a pack saved on the device before they were used. */
  old_wells?: OldWellsUsed | null;
}

/** The old wells behind a depth: how many, how near, and the years of their last readings
 * (decision 0064). The water table then counts 0 piezometers. */
export interface OldWellsUsed {
  wells: number;
  nearest_m: number;
  first_year: number;
  last_year: number;
  provenance: Provenance;
}

/** One of the owner's wells as a private level of the water table (session 17). */
export interface OwnLevel {
  well_id: string;
  distance_m: number;
  ground_m: number;
  level_m: number;
  low_m: number;
  high_m: number;
  readings: number;
  first: string;
  last: string;
  /** What shows its readings were at rest: today only the time since the pump stopped. */
  rest: RestCheck;
}

export type RestCheck = "time_only";

export type LevelLeftOut =
  | "pumping"
  | "pump_unknown"
  | "rest_unstated"
  | "recovering"
  | "not_checked_stable"
  | "too_old"
  | "outside_area"
  | "no_ground_elevation"
  | "outside_bodies";

/** The depth at a tapped point: public, and with the owner's readings at rest. */
export interface DepthWithWells {
  public: DepthEstimate;
  with_wells: DepthEstimate;
  left_out: Partial<Record<LevelLeftOut, number>>;
  /** The minutes with the pump stopped before a reading counts as at rest (settings). */
  min_stopped_minutes: number;
  /** Whether the public depth's water lasts through a drought. */
  drought?: DroughtOutlook;
}

export type LevelCourse = "falling" | "not_falling" | "unclear";
export type RainMemory = "recent" | "years" | "not_rain";

/** Whether the water at a spot lasts through a drought, from the piezometers around it
 * (decisions 0071 and 0072); every share is how often it held on piezometers left out. */
export interface DroughtOutlook {
  state: "estimated" | "unknown";
  reason: "not_computed" | "no_body" | "no_record_nearby" | null;
  /** Metres below its usual level in the worst month since from_year, with its range. */
  drop_m: number | null;
  drop_low_m: number | null;
  drop_high_m: number | null;
  range_holds: number | null;
  /** Metres between the highest and the lowest month of an ordinary year. */
  yearly_m: number | null;
  /** A well this deep stays in the water; null where the depth cannot tell. */
  safe_depth_m: number | null;
  safe_holds: number | null;
  course: LevelCourse | null;
  course_right: number | null;
  /** The rain the level follows; null where the piezometers around do not agree. */
  rain: RainMemory | null;
  rain_right: number | null;
  from_year: number | null;
  piezometers: number;
  nearest_m: number | null;
  worst_years: number[];
}

export interface LevelsSource {
  service_id: string;
  attribution: string;
  file_name: string;
  imported_at: string;
  levels_from: string;
  levels_to: string;
}

/** The drilling cost range in euros; amounts are decimal strings. */
export interface DrillingCost {
  currency: "EUR";
  low: string;
  high: string;
  drilled_low_m: string;
  drilled_high_m: string;
  per_metre_low: string;
  per_metre_high: string;
  fixed_low: string;
  fixed_high: string;
  source: string;
  priced_on: string;
}

/** How often the better ground did better, between boreholes near each other. */
export interface GroundTested {
  pairs: number;
  within_m: number;
  right: number;
  low: number;
  high: number;
}

/** A spot of the area worth a closer look, with everything that explains its score. */
/** What the geological map says of an area's ground, compared with itself. */
export interface GroundComparison {
  state: "differs" | "alike" | "unknown" | "unavailable";
  /** How the order of the grounds did on old pumping tests: in how many pairs of boreholes
   * near each other the better ground gave more water. Null where the ground orders nothing,
   * absent on a map made before it was tested. */
  tested?: GroundTested | null;
  /** The same for finding water at all: where only one of the pair found it, how often it
   * was the one on the better ground. */
  found?: GroundTested | null;
  /** Why the map was not read. */
  detail: string | null;
  units: {
    /** The map's own words; null where it says nothing. */
    text: string | null;
    materials: string[];
    /** How easily that ground gives water (0-1, an expert default); null without a material. */
    water_class: number | null;
    /** 1 for the ground that gives water most easily here; null when not compared. */
    group: number | null;
    area_m2: number;
  }[];
  source: InputSource | null;
}

/** The depth to water from one spot to another, by the height of the ground. */
export interface WaterComparison {
  state: "differs" | "flat";
  relief_m: number;
  /** Metres deeper to the water per metre the ground rises. */
  metres_per_metre: number;
  /** The share of piezometer pairs where the lower one had the shallower water; null when flat. */
  agreement: number | null;
  /** Whether the area lies in one groundwater body, the only case measured. */
  measured_here: boolean;
  source: InputSource;
}

/** A part of the area nothing tells apart, 1 the first to look at. */
export interface Zone {
  rank: number;
  area_m2: number;
  ground_group: number;
  ground: string[];
  /** Metres above the lowest part of the same ground; null where it is too flat to split. */
  above_low_m: number | null;
  above_high_m: number | null;
  /** The metres its ground rises in all; null when flat. */
  ground_relief_m: number | null;
}

/** An area's spots compared with each other: an order with its reasons, never a score. */
export interface AreaComparison {
  /** Empty when nothing tells the spots apart. */
  zones: Zone[];
  ground: GroundComparison;
  water: WaterComparison;
  not_compared_m2: number;
}

/** A spot against the rest of its area. */
export interface SpotComparison {
  /** Null where it is not compared. */
  zone: number | null;
  zones: number;
  ground: string | null;
  above_m: number | null;
}

export interface Candidate {
  rank: number;
  longitude: number;
  latitude: number;
  local: { crs: string; x: number; y: number };
  estimate: PotentialEstimate;
  legal: LegalStatus;
  site: Site;
  depth: DepthEstimate;
  /** Exactly when the depth is estimated. */
  cost: DrillingCost | null;
  /** The depth "if the trend continues": context beside the depth, never a forecast. */
  scenario: DepthScenario;
  /** Absent on a map made before it existed. */
  drought?: DroughtOutlook;
  /** Absent on a map made before spots were compared. */
  spot?: SpotComparison | null;
}

export type ScenarioUnknown = "not_computed" | "depth_unknown" | "not_enough_years";

/** The depth at a horizon if the trend continues, with its range (m below ground). */
export interface ScenarioHorizon {
  years: number;
  depth_m: number;
  low_m: number;
  high_m: number;
}

/** A spot's depth in 10 and 20 years "if the last N years' trend continues" (decision
 * 0049): its piezometers' trends weighted as the depth weights them; or why there is none. */
export interface DepthScenario {
  state: "scenario" | "unknown";
  reason: ScenarioUnknown | null;
  window_years: number | null;
  min_years: number | null;
  /** The public piezometers the depth uses, and those of them with a trend. */
  piezometers: number;
  with_trend: number;
  /** Metres per year; positive rises. */
  slope_m_per_year: number | null;
  slope_low: number | null;
  slope_high: number | null;
  shortest_years: number | null;
  longest_years: number | null;
  first: string | null;
  last: string | null;
  confidence: number | null;
  horizons: ScenarioHorizon[];
}

export interface CriterionSummary {
  criterion: string;
  weight: number;
  mean_share: number;
  mean_contribution: number;
  /** The share of the scored cells where the input is present. */
  present_share: number;
  source: InputSource;
}

/** The area's mean index and confidence, and what forms them. */
export interface AreaSummary {
  kind: "index";
  cells: number;
  scored_cells: number;
  mean_index: number | null;
  mean_confidence: Confidence | null;
  contributions: CriterionSummary[];
  missing: MissingInput[];
  /** The validation of each hydrogeological domain with a cell in the area. */
  validation: DomainValidation[];
}

export interface CandidateTie {
  /** Candidates 1 to this one are tied. */
  candidates: number;
  /** The part of the area in their zone or, without zones, with that same index. */
  area_m2: number;
}

export interface AreaAnalysis {
  id: string;
  label: string | null;
  crs: string;
  cell_m: number;
  /** West, south, east, north: where the layers' images lie. */
  bbox: [number, number, number, number];
  area_m2: number;
  built_at: string;
  layers: string[];
  summary: AreaSummary;
  candidates: Candidate[];
  no_candidates: "no_score" | "low_confidence" | null;
  /** Nothing tells the first candidates apart; absent when the first stands alone. */
  tie?: CandidateTie | null;
  /** Absent on a map made before spots were compared. */
  comparison?: AreaComparison | null;
  sources: Record<string, InputSource>;
  terrain_model: string;
  /** The context layers (soil water, surface water) and what became of each. */
  context?: ContextLayer[];
  /** The soil profile at the area's centre (for the report). */
  soil?: SoilProfile | null;
  /** Absent on a map made before they were read. */
  old_boreholes?: OldBoreholes | null;
  /** Absent on a map made before they were read. */
  registered_wells?: RegisteredWells | null;
  /** What the views on one scale for every area hold here: null where nothing is known,
   * absent on a map made before them. */
  depth_range?: DepthRange | null;
  chance?: AreaChance | null;
  known_water?: KnownWater | null;
  /** Absent on a map made before it was counted. */
  recharge?: AreaRecharge;
}

export type RechargeUnknown = "not_computed" | "outside_aquifers" | "no_data";

/** The rain that soaks down to the aquifer under the area (decision 0076), in cubic metres a
 * year; or why it is unknown, and then every figure is null. */
export interface AreaRecharge {
  state: "estimated" | "unknown";
  reason: RechargeUnknown | null;
  mean_m3: number | null;
  /** In a dry year: `dry_share` of the years were as dry or drier. */
  dry_m3: number | null;
  dry_share: number | null;
  /** The share of the years that reach the mean. */
  good_share: number | null;
  /** The mean over the part of the area the model counts, and that part. */
  mean_mm: number | null;
  counted_share: number | null;
  from_year: number | null;
  to_year: number | null;
  /** Two versions of the model agree within `factor` times at `holds` of the places. */
  margin: { factor: number; holds: number } | null;
  source: InputSource | null;
}

/** A well with a water right, from the basin authority's public register. */
export interface RegisteredWell {
  longitude: number;
  latitude: number;
  distance_m: number;
  depth_m: number | null;
  /** What the right allows a year. */
  volume_m3: number | null;
}

export interface RegisteredWells {
  searched_m: number;
  /** Whether a register that can be read has wells in this part of Spain. */
  published: boolean;
  /** False when a register did not answer. */
  complete: boolean;
  count: number;
  /** How deep the nearest go; ``holds`` is how often such a range held a well left out. */
  depth: { wells: number; low_m: number; central_m: number; high_m: number; holds: number } | null;
  wells: RegisteredWell[];
  provenance: Provenance[];
}

/** The depth to the water over the area. */
export interface DepthRange {
  low_m: number;
  high_m: number;
  /** Half the range of the estimate at a cell, the middle one. */
  margin_m: number;
  known_share: number;
}

/** Of the old State boreholes on a kind of ground, the share that found water. */
export interface Chance {
  /** Over a groundwater body on ground that gives water easily, over one on any other
   * ground, or outside every body. */
  kind: "easy" | "other" | "outside";
  share: number;
  low: number;
  high: number;
  boreholes: number;
}

export interface AreaChance {
  parts: { chance: Chance; area_m2: number }[];
  unknown_m2: number;
}

/** A place where someone has seen whether there is water below, or holds a right to take it. */
export interface KnownPlace {
  kind: "piezometer" | "old_well" | "borehole" | "registered";
  longitude: number;
  latitude: number;
  distance_m: number;
  position_m: number;
  /** null where nobody told: a well known by its right alone. */
  water: boolean | null;
  year: number | null;
  level_m: number | null;
  flow_l_s: number | null;
  depth_m: number | null;
}

export interface KnownWater {
  within_m: number;
  places: KnownPlace[];
}

/** An old public borehole near the land and what the archive says of it. */
export interface OldBorehole {
  id: string;
  place: string | null;
  distance_m: number;
  depth_m: number;
  year: number | null;
  /** The drillers' words. */
  remark: string | null;
  /** What it found, as its sheet tells it; absent on a map made before it was read. */
  outcome?: "found" | "not_found" | "unclear";
  test: { flow_l_s: number; drawdown_m: number; year: number | null } | null;
}

export interface OldBoreholes {
  searched_m: number;
  /** False when the archive did not answer for all of them. */
  complete: boolean;
  provenance: Provenance | null;
  boreholes: OldBorehole[];
}

/** A context layer of the detailed map: drawn beside the index, never an input of it. */
export interface ContextLayer {
  layer_id: string;
  state: "drawn" | "empty" | "unavailable";
  detail: string | null;
}

/** A value with SoilGrids' 5 % and 95 % quantiles around its median. */
export interface SoilQuantiles {
  low: number;
  central: number;
  high: number;
}

export const SOIL_PROPERTIES = ["clay", "sand", "silt", "soc", "bdod", "cfvo"] as const;
export type SoilProperty = (typeof SOIL_PROPERTIES)[number];

export interface SoilLayerWater {
  mm: number;
  low_mm: number;
  high_mm: number;
  density_limited: boolean;
  outside_range: boolean;
}

export interface SoilLayer {
  top_cm: number;
  bottom_cm: number;
  values: Record<SoilProperty, SoilQuantiles> | null;
  water: SoilLayerWater | null;
}

export interface BelowProfile {
  state: "mapped" | "not_mapped" | "unavailable";
  label: string | null;
  source: InputSource | null;
  detail: string | null;
}

/** The soil to 2 m at a point (decision 0047): context beside the index. */
export interface SoilProfile {
  longitude: number;
  latitude: number;
  cell_longitude: number;
  cell_latitude: number;
  cell_m: number;
  state: "complete" | "partial" | "no_soil";
  layers: SoilLayer[];
  water: { mm: number; low_mm: number; high_mm: number; top_cm: number; bottom_cm: number } | null;
  units: Record<SoilProperty, string>;
  source: InputSource;
  method: string;
  below: BelowProfile | null;
}

export type JobState = "queued" | "running" | "done" | "failed";

export const PARCEL_FAILURES = [
  "invalid_area",
  "too_large",
  "outside_coverage",
  "unknown_job",
  "not_ready",
  "outside_grid",
  "unknown_layer",
  "upstream_error",
  "upstream_timeout",
  "computing_failed",
  "unreadable",
  "context_unavailable",
  "network",
  "unexpected",
] as const;

export type ParcelFailure = (typeof PARCEL_FAILURES)[number];

export interface ParcelJob {
  id: string;
  state: JobState;
  failure: ParcelFailure | null;
  detail: string | null;
  /** When to ask again while the job is queued or running. */
  poll_after_s: number;
  analysis: AreaAnalysis | null;
}

/** A layer of the detailed map: one image over the area (a relative route). */
/** A value of a scale that is the same for every area, and its colour. */
export interface ScaleStop {
  at: number;
  colour: string;
}

export interface ParcelLayer {
  id: string;
  variable: string;
  image: string;
  opacity: number;
  visible: boolean;
  unit: string;
  legend: LegendClass[];
  /** Of a layer on one scale for every area: the values to write under it. */
  stops?: ScaleStop[];
}

/** The 3D view of a finished detailed map: Terrarium elevation tiles of its window, how
 * much to exaggerate and tilt them, and the soil column drawn at a tapped point. */
export interface ParcelRelief {
  tiles: string;
  encoding: "terrarium";
  tile_size: number;
  min_zoom: number;
  max_zoom: number;
  exaggeration: number;
  pitch_deg: number;
  column: { height_per_m: number; side_m: number; rock_m: number };
}

/** The places named for water around a finished detailed map (decision 0048). */
export interface ParcelPastWater {
  layer_id: string;
  state: "drawn" | "empty" | "unavailable";
  detail: string | null;
  url: string;
  tap_radius_px: number;
}

export interface ParcelAnswer {
  job: ParcelJob;
  layers: ParcelLayer[];
  relief?: ParcelRelief | null;
  past_water?: ParcelPastWater | null;
}

export type ParcelResult = { ok: true; answer: ParcelAnswer } | { ok: false; failure: ParcelFailure };

/** A known well that moved the value at a point, and its weight there. */
export interface WellEvidence {
  well_id: string;
  outcome: "productive" | "dry";
  distance_m: number;
  weight: number;
}

/** The estimate's value updated with the owner's wells (decision 0040): an index stays an
 * index; a probability only where the domain is calibrated. */
export interface WellUpdate {
  kind: "index" | "probability";
  prior: number;
  value: number;
  low: number;
  high: number;
  level: number;
  prior_strength: number;
  half_weight_m: number;
  range_m: number;
  evidence: WellEvidence[];
}

export interface ParcelExplanation {
  longitude: number;
  latitude: number;
  area_id: string;
  cell_m: number;
  built_at: string;
  estimate: PotentialEstimate;
  updated: WellUpdate | null;
  depth: DepthWithWells | null;
  /** Absent on a map made before spots were compared. */
  spot?: SpotComparison | null;
  /** How often boreholes on ground like the point's found water; null where not told. */
  chance?: Chance | null;
}

export type ParcelExplainResult = { ok: true; explanation: ParcelExplanation } | { ok: false; failure: ParcelFailure };

/** The body of an answer of /api/parcel, or its failure code. Never throws. */
async function askParcel(request: () => Promise<Response>): Promise<{ ok: true; body: unknown } | { ok: false; failure: ParcelFailure }> {
  let response: Response;
  try {
    response = await request();
  } catch {
    return { ok: false, failure: "network" };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return { ok: false, failure: "unexpected" };
  }
  if (response.ok) {
    return { ok: true, body };
  }
  const code = typeof body === "object" && body !== null && "code" in body ? body.code : null;
  const known = typeof code === "string" && (PARCEL_FAILURES as readonly string[]).includes(code);
  return { ok: false, failure: known ? (code as ParcelFailure) : "unexpected" };
}

/** Start (or find) the detailed map of an area. */
export async function startParcel(area: AreaOfInterest, fetchFn: Fetch = fetch): Promise<ParcelResult> {
  const answer = await askParcel(() =>
    fetchFn("/api/parcel", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(area),
    }),
  );
  return answer.ok ? { ok: true, answer: answer.body as ParcelAnswer } : answer;
}

/** The job of a detailed map, as it stands. */
/** The API's path of an area's detailed-map job. */
export function parcelPath(id: string): string {
  return `/api/parcel/${encodeURIComponent(id)}`;
}

/** The API's paths of an area's PDF report and of its export pack (with or without the
 * field photos and voice memos). Both are downloads the browser saves. */
export function reportPath(id: string): string {
  return `${parcelPath(id)}/report.pdf`;
}

export function packPath(id: string, media: boolean, wells = false): string {
  return `${parcelPath(id)}/pack.zip?media=${String(media)}&wells=${String(wells)}`;
}

export async function fetchParcel(id: string, fetchFn: Fetch = fetch): Promise<ParcelResult> {
  const answer = await askParcel(() => fetchFn(parcelPath(id)));
  return answer.ok ? { ok: true, answer: answer.body as ParcelAnswer } : answer;
}

/** The detailed map's estimate at (lon, lat), explained. */
export async function fetchParcelExplanation(
  id: string,
  lon: number,
  lat: number,
  fetchFn: Fetch = fetch,
): Promise<ParcelExplainResult> {
  const query = new URLSearchParams({ lon: lon.toFixed(7), lat: lat.toFixed(7) });
  const answer = await askParcel(() => fetchFn(`/api/parcel/${encodeURIComponent(id)}/explain?${query.toString()}`));
  return answer.ok ? { ok: true, explanation: answer.body as ParcelExplanation } : answer;
}

export type SoilResult = { ok: true; profile: SoilProfile } | { ok: false; failure: ParcelFailure };

/** The soil profile at (lon, lat) of a finished detailed map. */
export async function fetchSoilProfile(id: string, lon: number, lat: number, fetchFn: Fetch = fetch): Promise<SoilResult> {
  const query = new URLSearchParams({ lon: lon.toFixed(7), lat: lat.toFixed(7) });
  const answer = await askParcel(() => fetchFn(`/api/parcel/${encodeURIComponent(id)}/soil?${query.toString()}`));
  return answer.ok ? { ok: true, profile: answer.body as SoilProfile } : answer;
}

// ── The most probable composition of the ground (decision 0061) ────────────────────────

/** A stretch a borehole crossed, as the public inventory describes it. */
export interface LogStretch {
  top_m: number;
  bottom_m: number;
  text: string;
  age: string | null;
  /** The groups its text names (CompositionGroup.index). */
  groups: number[];
}

export interface CompositionGroup {
  index: number;
  id: string;
  /** Whether such ground usually gives water. */
  water: "usual" | "variable" | "rare";
}

/** Every list has a value per row below the ground, top first. */
export interface CompositionColumn {
  first: number[];
  first_share: number[];
  second: number[];
  second_share: number[];
  /** Boreholes whose log reaches the row. */
  logs: number[];
  /** How often such an estimate was right on boreholes left out of it (0 to 1). */
  right: number[];
  nearest_log_m: number | null;
}

/** An estimate, column by column of the section or block; null: no ground there. */
export interface Composition {
  label: "estimate";
  groups: CompositionGroup[];
  /** Below this `right`, a row is said to be unclear. */
  min_right: number;
  /** From this frequency up the estimate is drawn as sure. */
  sure_right: number;
  logs_used: number;
  logs_asked: number;
  check: { wells: number; rows: number; right: number; map_right: number; surface_right: number; commonest_right: number };
  columns: (CompositionColumn | null)[];
}

// ── The block of ground under an area (GET /api/parcel/{id}/block, decision 0051) ─────

/** The water table under a column now, and its piezometers' trend where they have one. */
export interface BlockWater {
  state: "estimated" | "unknown";
  reason: DepthUnknown | null;
  elevation_m: number | null;
  low_m: number | null;
  high_m: number | null;
  body_label: string | null;
  /** Metres per year, positive rises; null with trend_reason. */
  slope_m_per_year: number | null;
  slope_low: number | null;
  slope_high: number | null;
  trend_reason: ScenarioUnknown | null;
  /** Metres it would fall in a drought, with the range; null where it cannot be told. */
  drought_drop_m?: number | null;
  drought_drop_low_m?: number | null;
  drought_drop_high_m?: number | null;
}

/** One column of the block; units[k] and confidence[k] are the row from k × row_m to
 * (k + 1) × row_m below the ground; both null: unknown there. */
export interface BlockColumn {
  row: number;
  column: number;
  x: number;
  y: number;
  inside: boolean;
  ground_m: number | null;
  evidence: "bedding" | null;
  evidence_m: number | null;
  reach_m: number;
  units: (number | null)[];
  confidence: (number | null)[];
  water: BlockWater;
}

export interface BlockBorehole {
  x: number;
  y: number;
  kind: string;
  depth_m: number;
  ground_m: number | null;
  log: LogStretch[];
}

/** What stands on the block's ground on the IGN's map: its outer ring, then its holes. The map
 * gives no height. */
export interface BlockConstruction {
  kind: "building" | "tank" | "pond";
  rings: [number, number][][];
}

/** A well in the block that is not among its public boreholes. */
export interface BlockWell {
  kind: "own" | "piezometer" | "registered" | "old_well";
  x: number;
  y: number;
  /** How deep it goes, and how deep its water was, where its source says. */
  depth_m: number | null;
  level_m: number | null;
}

/** The interpretive block under a detailed map: its cross-sections on west-to-east lines,
 * column by column (row-major, south-west first). */
export interface SubsurfaceBlock {
  label: "interpretation";
  area_id: string;
  crs: string;
  built_at: string;
  bounds: [number, number, number, number];
  spacing_m: number;
  row_m: number;
  depth_m: number;
  columns_x: number;
  rows_y: number;
  units: { index: number; label: string | null }[];
  columns: BlockColumn[];
  boreholes: BlockBorehole[];
  wells: BlockWell[];
  constructions: BlockConstruction[];
  outline: [number, number][][];
  /** Confidence labels: medium from the first, high from the second. */
  thresholds: [number, number];
  horizons_years: number[];
  window_years: number;
  min_years: number;
  trend_interval: number;
  soil: SoilProfile | null;
  sources: Record<string, InputSource>;
  levels: LevelsSource[];
  gaps: string[];
  composition: Composition;
}

export type BlockResult = { ok: true; block: SubsurfaceBlock } | { ok: false; failure: ParcelFailure };

/** The block of ground under a finished detailed map. */
export async function fetchBlock(id: string, fetchFn: Fetch = fetch): Promise<BlockResult> {
  const answer = await askParcel(() => fetchFn(`/api/parcel/${encodeURIComponent(id)}/block`));
  return answer.ok ? { ok: true, block: answer.body as SubsurfaceBlock } : answer;
}

/** A place whose name in IGN's Nomenclátor speaks of water (decision 0048): evidence that
 * water was found there once, never that it is there today. */
export interface PastWaterPoint {
  id: string;
  name: string;
  /** The word the name holds ("fuente"). */
  word: string;
  /** The Nomenclátor's kind of place ("Hidrónimo puntual", "Edificación"). */
  kind: string;
  /** Where the name was taken from ("MITMA.IGN.BTN25"); empty when not given. */
  name_source: string;
  longitude: number;
  latitude: number;
  /** When the Nomenclátor's record began (ISO date); null when not given. */
  recorded: string | null;
}

/** The places named for water around a detailed map, with where they came from. */
export interface PastWater {
  area_id: string;
  points: PastWaterPoint[];
  publisher: string;
  attribution: string;
  retrieved_at: string;
  words: string[];
}

export type PastWaterResult = { ok: true; pastWater: PastWater } | { ok: false; failure: ParcelFailure };

/** The places named for water around a finished detailed map, at the address its answer
 * gives. */
export async function fetchPastWater(url: string, fetchFn: Fetch = fetch): Promise<PastWaterResult> {
  const answer = await askParcel(() => fetchFn(url));
  return answer.ok ? { ok: true, pastWater: answer.body as PastWater } : answer;
}

// ── The interpretive cross-section (POST /api/section) ─────────────────────────────────

export const SECTION_FAILURES = [
  "invalid_line",
  "too_short",
  "too_long",
  "outside_territory",
  "outside_coverage",
  "upstream_error",
  "upstream_timeout",
  "network",
  "unexpected",
] as const;

export type SectionFailure = (typeof SECTION_FAILURES)[number];

export type SectionGap =
  | "no_units"
  | "no_bedding"
  | "no_boreholes"
  | "no_borehole_logs"
  | "logs_incomplete"
  | "no_water_table"
  | "ground_incomplete";

export interface ProfilePoint {
  distance_m: number;
  ground_m: number | null;
}

export interface SurfaceUnit {
  index: number;
  from_m: number;
  to_m: number;
  label: string | null;
}

export interface BeddingMeasurement {
  distance_m: number;
  offset_m: number;
  dip_deg: number;
  direction_deg: number | null;
  kind: string;
}

export type ContactState = "projected" | "not_projected" | "unresolved" | "at_fault";

export interface Contact {
  distance_m: number;
  ground_m: number | null;
  before: number;
  after: number;
  state: ContactState;
  apparent_dip_deg: number | null;
  measurement: BeddingMeasurement | null;
  measurement_m: number | null;
}

export interface FaultCrossing {
  distance_m: number;
  kind: string;
}

export interface Borehole {
  distance_m: number;
  offset_m: number;
  kind: string;
  depth_m: number;
  ground_m: number | null;
  log: LogStretch[];
}

export interface WaterTablePoint {
  distance_m: number;
  state: "estimated" | "unknown";
  reason: DepthUnknown | null;
  water_table: WaterTable | null;
  drought?: DroughtOutlook | null;
}

export interface SectionCell {
  top_m: number;
  state: "interpreted" | "unknown";
  unit: number | null;
  depth_factor: number | null;
  confidence: number | null;
  label: ConfidenceLabel | null;
}

export interface SectionColumn {
  distance_m: number;
  ground_m: number | null;
  evidence: "bedding" | null;
  evidence_m: number | null;
  evidence_factor: number;
  fault_factor: number;
  reach_m: number;
  cells: SectionCell[];
}

export interface CrossSection {
  label: "interpretation";
  start: Position;
  end: Position;
  crs: string;
  length_m: number;
  azimuth_deg: number;
  built_at: string;
  column_m: number;
  row_m: number;
  depth_m: number;
  profile: ProfilePoint[];
  units: SurfaceUnit[];
  contacts: Contact[];
  faults: FaultCrossing[];
  bedding: BeddingMeasurement[];
  boreholes: Borehole[];
  water_table: WaterTablePoint[];
  columns: SectionColumn[];
  sources: Record<string, InputSource>;
  levels: LevelsSource[];
  gaps: SectionGap[];
  composition: Composition;
}

export type SectionResult = { ok: true; section: CrossSection } | { ok: false; failure: SectionFailure };

/** The interpretive section under a straight line from `start` to `end`. Never throws. */
export async function fetchSection(start: Position, end: Position, fetchFn: Fetch = fetch): Promise<SectionResult> {
  let response: Response;
  try {
    response = await fetchFn("/api/section", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ start, end }),
    });
  } catch {
    return { ok: false, failure: "network" };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return { ok: false, failure: "unexpected" };
  }
  if (response.ok) {
    return { ok: true, section: body as CrossSection };
  }
  const code = typeof body === "object" && body !== null && "code" in body ? body.code : null;
  const known = typeof code === "string" && (SECTION_FAILURES as readonly string[]).includes(code);
  return { ok: false, failure: known ? (code as SectionFailure) : "unexpected" };
}
