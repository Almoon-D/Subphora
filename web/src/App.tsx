// Copyright (c) 2026 Almoon-D. All rights reserved.
// The page: the map over the whole screen, the search and its menu above it, and one sheet
// that holds what the moment asks for (decision 0062): the way to the land, the land chosen
// with its answer, a page of the menu, a drawing under way, or field mode. What lies below
// opens over them.
import { lazy, Suspense, useEffect, useRef, useState } from "react";

import {
  type AreaOfInterest,
  type AreaResult,
  type Candidate,
  drawnPoint,
  drawnPolygon,
  type ExplainResult,
  type Failed,
  fetchExplanation,
  fetchFeatureInfo,
  fetchMapConfig,
  fetchNational,
  fetchPastWater,
  fetchRainfall,
  fetchParcel,
  fetchParcelExplanation,
  fetchSoilProfile,
  fetchSection,
  type Interpretation,
  type MapConfig,
  type NationalMap,
  type ParcelExplainResult,
  parcelAt,
  type Position,
  type PastWaterResult,
  type RainfallMap,
  type SoilResult,
  resolveArea,
  searchText,
  startParcel,
} from "./api.ts";
import { FarmsPanel } from "./farms/FarmsPanel.tsx";
import { FieldPanel } from "./field/FieldPanel.tsx";
import { useFieldDb, useGeolocation, useOutbox } from "./field/hooks.ts";
import type { Target } from "./field/records.ts";
import { type FieldSession, loadFieldSession, saveFieldSession } from "./field/session.ts";
import { formatNumber, lookup, t } from "./i18n/index.ts";
import { Guide } from "./land/Guide.tsx";
import { LandView, type Tab } from "./land/LandView.tsx";
import { InfoPanel, type Tap } from "./map/InfoPanel.tsx";
import { LayerPanel } from "./map/LayerPanel.tsx";
import { initialLayers, type MapLayers, queryableOverlays } from "./map/layers.ts";
import { type Draft, type FieldDrawing, type GoTo, mapWorkerUrl, MapView, type ParcelDrawing } from "./map/MapView.tsx";
import { nationalAnswersTap } from "./map/national.ts";
import { stationAt } from "./map/rainfall.ts";
import { placeAt } from "./parcel/pastWater.ts";
import { Comparison } from "./parcel/Comparison.tsx";
import {
  analysisOf,
  comparable,
  initialParcelLayer,
  onAnalysis,
  type ParcelView,
  pollDelay,
  withParcelResult,
} from "./parcel/parcel.ts";
import { cadastreVisible } from "./map/cadastre.ts";
import { landOf, nextStep, onArea, placeBelow, type Spot } from "./map/next.ts";
import { usePacks } from "./packs/hooks.ts";
import { PacksPanel } from "./packs/PacksPanel.tsx";
import { type PackRecord, withStoredAnswers } from "./packs/store.ts";
import { registerServiceWorker } from "./sw/register.ts";
import { KNOWN_TAP_RADIUS_PX } from "./parcel/views.ts";
import { ViewSwitch } from "./parcel/Views.tsx";
import { zoneLegend } from "./parcel/zones.ts";
import { WellsPanel } from "./wells/WellsPanel.tsx";
import { endsOf, type Through } from "./section/composition.ts";
import { SectionPanel, type SectionView } from "./section/SectionPanel.tsx";
import {
  areaKey,
  landSummary,
  landTitle,
  loadSession,
  saveSession,
  selectedArea,
  type SessionAreas,
  withArea,
  withoutUnstudied,
} from "./search/areas.ts";
import { type Search, SearchBar } from "./search/SearchBar.tsx";
import { Menu, type Page, PageView } from "./shell/Menu.tsx";
import { Icon } from "./ui/Icon.tsx";
import { Sheet, type Snap } from "./ui/Sheet.tsx";

// The block's page and its 3D view load only when opened.
const BlockPanel = lazy(() => import("./block/BlockPanel.tsx").then((m) => ({ default: m.BlockPanel })));

const WEST_TO_EAST = 90;

function failureMessage({ failure, source }: Failed): string {
  switch (failure) {
    case "network":
      return t("error.network");
    case "unexpected":
      return t("error.unexpected");
    case "not_found":
    case "upstream_timeout":
    case "upstream_error":
      return t(`error.${failure}`, { service: lookup(`service.${source ?? ""}`, t("service.unknown")) });
    default:
      return t(`error.${failure}`);
  }
}

function draftHint(draft: Draft, max: number, limits: MapConfig["section"]): string {
  switch (draft.mode) {
    case "point":
      return t("draw.pointHint");
    case "polygon":
      return t("draw.polygonHint", { count: draft.vertices.length, max });
    case "line":
      return t("draw.lineHint", {
        min: `${formatNumber(limits.min_length_m)} m`,
        max: `${formatNumber(limits.max_length_m)} m`,
      });
  }
}

/** A drawing under way: what to touch, and how to end it. */
function DrawTools({
  draft,
  max,
  limits,
  busy,
  onUndo,
  onFinish,
  onCancel,
}: {
  draft: Draft;
  max: number;
  limits: MapConfig["section"];
  busy: boolean;
  onUndo: () => void;
  onFinish: () => void;
  onCancel: () => void;
}) {
  if (busy) {
    return <p className="note">{t("draw.sending")}</p>;
  }
  const count = draft.vertices.length;
  return (
    <div className="drawing" role="group" aria-label={t(`draw.${draft.mode}`)}>
      <h2>{t(`draw.${draft.mode}`)}</h2>
      <p>{draftHint(draft, max, limits)}</p>
      {draft.mode === "polygon" && count >= max && <p className="note">{t("draw.full")}</p>}
      <div className="actions">
        {draft.mode === "polygon" && (
          <>
            <button type="button" disabled={count < 3} onClick={onFinish}>
              {t("draw.finish")}
            </button>
            <button type="button" className="secondary" disabled={count === 0} onClick={onUndo}>
              {t("draw.undo")}
            </button>
          </>
        )}
        <button type="button" className="secondary" onClick={onCancel}>
          {t("draw.cancel")}
        </button>
      </div>
    </div>
  );
}

/** The lands of this session, to go back to one. */
function SessionList({ session, onSelect }: { session: SessionAreas; onSelect: (index: number) => void }) {
  // The towns on the way there are not land.
  const lands = session.areas.flatMap((area, index) => (landOf(area) ? [{ area, index }] : []));
  if (lands.length === 0) {
    return null;
  }
  return (
    <section className="session" aria-labelledby="session-heading">
      <h3 id="session-heading">{t("session.heading")}</h3>
      <ul className="rows">
        {lands.map(({ area, index }) => (
          <li key={areaKey(area)}>
            <button
              type="button"
              className="row"
              aria-current={index === session.selected ? "true" : undefined}
              onClick={() => {
                onSelect(index);
              }}
            >
              <span className="row-text">
                <strong>{landTitle(area)}</strong>
                <span className="note">{landSummary(area)}</span>
              </span>
              <Icon name="next" />
            </button>
          </li>
        ))}
      </ul>
      <p className="note">{t("session.hint")}</p>
    </section>
  );
}

// Only read while field mode is off, before the configuration is loaded.
const NO_GEOLOCATION = { high_accuracy: false, timeout_ms: 1, maximum_age_ms: 0 };

export function App() {
  const [config, setConfig] = useState<MapConfig | null>(null);
  // Null when the national map could not be read: the rest of the page works without it.
  const [national, setNational] = useState<NationalMap | null>(null);
  const [rainfall, setRainfall] = useState<RainfallMap | null>(null);
  const [configFailed, setConfigFailed] = useState(false);
  const [search, setSearch] = useState<Search>({ state: "idle" });
  const [session, setSession] = useState<SessionAreas>(() => loadSession());
  const [draft, setDraft] = useState<Draft | null>(null);
  const [sending, setSending] = useState(false);
  const [layers, setLayers] = useState<MapLayers | null>(null);
  const [zoom, setZoom] = useState(0);
  const [tapped, setTapped] = useState<Position | null>(null);
  const [tap, setTap] = useState<Tap>({ state: "idle" });
  // The last tap, with the area and the detailed map there were then: it counts until either
  // changes (a map finished since never answered it).
  const [spot, setSpot] = useState<{ at: Spot; area: string | null; map: string | null } | null>(null);
  // Each area's detailed map, by area key; and the layer of it drawn (undefined: the default).
  const [parcels, setParcels] = useState<Record<string, ParcelView>>({});
  const [parcelLayer, setParcelLayer] = useState<string | null | undefined>(undefined);
  // The places named for water around each detailed map, by its address, and whether they
  // are drawn (decision 0048).
  const [pastWaters, setPastWaters] = useState<Record<string, PastWaterResult>>({});
  const [pastWaterShown, setPastWaterShown] = useState(false);
  // The cross-section under the last drawn line, and that line.
  const [section, setSection] = useState<SectionView | null>(null);
  const [sectionLine, setSectionLine] = useState<[Position, Position] | null>(null);
  // That line's middle, direction and length when it was drawn for a tapped point.
  const [through, setThrough] = useState<Through | null>(null);
  const sectionCount = useRef(0);
  // The detailed map whose 3D block is open.
  const [blockOf, setBlockOf] = useState<string | null>(null);
  // Only the answers to the latest tap, and to the latest search, are shown.
  const tapCount = useRef(0);
  const searchCount = useRef(0);
  // Field mode: on or off and the spot walked to (kept for a reload), the device's store
  // and outbox (sending whether or not field mode is on), and the position while it is on.
  const [field, setField] = useState<FieldSession>(() => loadFieldSession());
  // What the sheet shows over the land: a page of the menu, and the land's tab; its height.
  const [page, setPage] = useState<Page | null>(null);
  const [tab, setTab] = useState<Tab>("where");
  const [snap, setSnap] = useState<Snap>("half");
  // Where the map was asked to go, by a button and not by an area.
  const [goTo, setGoTo] = useState<GoTo | null>(null);
  // The device's position asked for once, outside field mode, and why it could not be read.
  const [locating, setLocating] = useState<{ problem: string | null } | null>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const [follow, setFollow] = useState(true);
  const store = useFieldDb();
  const fieldDb = store.state === "open" ? store.db : null;
  const outbox = useOutbox(fieldDb, config?.field ?? null);
  const located = useGeolocation(config?.field.geolocation ?? NO_GEOLOCATION, field.on && config !== null);
  const packs = usePacks(config?.packs ?? null);

  // The service worker, once the settings name its network timeout: from then on the app
  // opens with no coverage, and a pack's map draws from the device.
  const networkTimeout = config?.packs.network_timeout_ms;
  useEffect(() => {
    if (networkTimeout !== undefined) {
      void registerServiceWorker(networkTimeout, [mapWorkerUrl]);
    }
  }, [networkTimeout]);

  function onOpenPack(pack: PackRecord) {
    const packArea = pack.area;
    if (!packArea) {
      return;
    }
    openArea(packArea);
  }

  /** Show an area as the land chosen: its first tab, the sheet at half height, no page. */
  function openArea(opened: AreaOfInterest) {
    setSearch({ state: "idle" });
    onWhole();
    setSession((current) => withArea(current, opened, config?.search.session_areas ?? 1));
    setPage(null);
    setTab("where");
    setSnap("half");
  }

  function openPage(opened: Page) {
    setPage(opened);
    setSnap("full");
  }

  function closePage() {
    setPage(null);
    setSnap("half");
  }

  useEffect(() => {
    saveFieldSession(field);
  }, [field]);

  useEffect(() => {
    Promise.all([fetchMapConfig(), fetchNational().catch(() => null), fetchRainfall().catch(() => null)]).then(
      ([loaded, nationalMap, rainfallMap]) => {
        setConfig(loaded);
        setNational(nationalMap);
        setRainfall(rainfallMap);
        setLayers(initialLayers(loaded, nationalMap, rainfallMap));
      },
      () => {
        setConfigFailed(true);
      },
    );
  }, []);

  useEffect(() => {
    saveSession(session);
  }, [session]);

  // Ask again for every job still queued or running, when its answer says to.
  useEffect(() => {
    const timers = Object.entries(parcels).flatMap(([key, view]) => {
      const delay = pollDelay(view);
      if (delay === null || view.state !== "answered") {
        return [];
      }
      const id = view.answer.job.id;
      return [
        setTimeout(() => {
          void fetchParcel(id).then((result) => {
            setParcels((current) => withParcelResult(current, key, result));
          });
        }, delay),
      ];
    });
    return () => {
      for (const timer of timers) {
        clearTimeout(timer);
      }
    };
  }, [parcels]);

  async function onStartParcel(target: AreaOfInterest) {
    const key = areaKey(target);
    setParcels((current) => ({ ...current, [key]: { state: "asking" } }));
    const result = await startParcel(target);
    setParcels((current) => withParcelResult(current, key, result));
  }

  // A change to the owner's wells: ask again for every finished detailed map, whose layer
  // "updated with your wells" then carries the registry's new stamp and is drawn again.
  function onWellsChanged() {
    for (const [key, view] of Object.entries(parcels)) {
      if (view.state === "answered" && view.answer.job.state === "done") {
        void fetchParcel(view.answer.job.id).then((result) => {
          setParcels((current) => withParcelResult(current, key, result));
        });
      }
    }
  }

  async function onTap(lon: number, lat: number, tapZoom: number) {
    if (!config || !layers) {
      return;
    }
    setTapped([lon, lat]);
    const near = cadastreVisible(config.cadastre, tapZoom);
    const land = landOf(area);
    const inLand = land !== null && (onArea(land.geometry, lon, lat) || onAnalysis(selectedAnalysis, lon, lat));
    // A land with its map, or on its way to one, is not left for a stray tap: its parcel is
    // offered. Nor is one while a page is open, where the tap may be a well's position.
    const choose = near && !inLand && parcelView === undefined && page === null;
    setSpot({
      at: { longitude: lon, latitude: lat, near, ...(choose ? { parcel: "looking" as const } : {}) },
      area: area ? areaKey(area) : null,
      map: selectedAnalysis?.id ?? null,
    });
    setLocating(null);
    if (page === null) {
      setTab("where");
      setSnap("half");
    }
    if (choose) {
      void chooseParcel(lon, lat);
    }
    const asked = queryableOverlays(config, layers, lon, lat, tapZoom);
    const askNational = nationalAnswersTap(national, layers, lon, lat);
    const detailed = onAnalysis(selectedAnalysis, lon, lat) ? selectedAnalysis : null;
    const station = layers.rainfall.visible ? stationAt(rainfall, lon, lat, tapZoom) : null;
    const rainfallTap = station && rainfall?.layer ? { station, layer: rainfall.layer } : null;
    const shownPlaces = drawing?.pastWater ?? null;
    const place = shownPlaces ? placeAt(shownPlaces.points, lon, lat, tapZoom, pastWaterInfo?.tap_radius_px ?? 0) : null;
    const pastWaterTap = place && shownPlaces ? { place, source: shownPlaces } : null;
    const known = placeAt(selectedAnalysis?.known_water?.places ?? [], lon, lat, tapZoom, KNOWN_TAP_RADIUS_PX);
    const count = ++tapCount.current;
    if (asked.length === 0 && !askNational && !detailed && !rainfallTap && !pastWaterTap && !known) {
      setTap({ state: "nothing" });
      return;
    }
    setTap({ state: "loading" });
    const explained: Promise<ExplainResult | null> = askNational ? fetchExplanation(lon, lat) : Promise.resolve(null);
    const parcelExplained: Promise<ParcelExplainResult | null> = detailed
      ? fetchParcelExplanation(detailed.id, lon, lat)
      : Promise.resolve(null);
    const soilRead: Promise<SoilResult | null> = detailed ? fetchSoilProfile(detailed.id, lon, lat) : Promise.resolve(null);
    const [nationalResult, parcelResult, soilResult, results] = await Promise.all([
      explained,
      parcelExplained,
      soilRead,
      Promise.all(asked.map((o) => fetchFeatureInfo(o.id, lon, lat, tapZoom))),
    ]);
    if (count === tapCount.current) {
      setTap({
        state: "done",
        results,
        national: nationalResult,
        parcel: parcelResult,
        soil: soilResult,
        rainfall: rainfallTap,
        pastWater: pastWaterTap,
        known,
      });
    }
  }

  /** The parcel under a tap becomes the land chosen; where there is none, the sheet offers
   * the point. */
  async function chooseParcel(lon: number, lat: number) {
    const count = ++searchCount.current;
    setSearch({ state: "idle" });
    setSending(true);
    const result = await parcelAt(lon, lat);
    if (count !== searchCount.current) {
      return;
    }
    setSending(false);
    if (result.ok) {
      const chosen = result.area;
      setSpot(null);
      setTapped(null);
      // A parcel tapped and not studied gives way to the next one tapped.
      setSession((current) => withArea(withoutUnstudied(current, parcels), chosen, config?.search.session_areas ?? 1));
      setTab("where");
      return;
    }
    const nothing = result.failure === "not_found" || result.failure === "outside_country";
    setSpot((current) => current && { ...current, at: { ...current.at, parcel: nothing ? "none" : "unreached" } });
  }

  /** Select the area of an answer, or say why there is none (and select nothing). */
  function settle(result: AreaResult, count: number): AreaOfInterest | null {
    if (count !== searchCount.current) {
      return null;
    }
    setSpot(null);
    setTapped(null);
    if (result.ok) {
      openArea(result.area);
      return result.area;
    }
    setSession((current) => ({ ...current, selected: -1 }));
    setSearch({ state: "failed", message: failureMessage(result) });
    return null;
  }

  async function choose(reading: Interpretation) {
    const count = ++searchCount.current;
    setSearch({ state: "searching" });
    settle(await resolveArea(reading.resolve), count);
  }

  async function onSearch(query: string) {
    setDraft(null);
    if (!query.trim()) {
      setSearch({ state: "failed", message: t("error.empty_query") });
      return;
    }
    const count = ++searchCount.current;
    // The answer to a tap still under way is not waited for any more.
    setSending(false);
    setLocating(null);
    onWhole();
    setSearch({ state: "searching" });
    const answer = await searchText(query);
    if (count !== searchCount.current) {
      return;
    }
    if (!answer.ok) {
      settle(answer, count);
      return;
    }
    const [only, ...others] = answer.interpretations;
    if (only && others.length === 0) {
      settle(await resolveArea(only.resolve), count);
    } else {
      setSearch({ state: "choosing", interpretations: answer.interpretations });
    }
  }

  async function send(request: Promise<AreaResult>): Promise<AreaOfInterest | null> {
    const count = ++searchCount.current;
    setSending(true);
    const result = await request;
    setSending(false);
    setDraft(null);
    return settle(result, count);
  }

  /** Beyond the land: its parcel becomes the land or, where there is none, the point does
   * and its detailed map starts. */
  async function onOffer(at: Spot, what: "parcel" | "point") {
    if (what === "parcel") {
      setSpot((current) => current && { ...current, at: { ...current.at, parcel: "looking" } });
      await chooseParcel(at.longitude, at.latitude);
      return;
    }
    const chosen = await send(drawnPoint(at.longitude, at.latitude));
    if (chosen) {
      await onStartParcel(chosen);
    }
  }

  /** Back from a tapped spot to the whole land; an answer to that tap still on its way is
   * not shown any more. */
  function onWhole() {
    tapCount.current += 1;
    setSpot(null);
    setTapped(null);
    setTap({ state: "idle" });
  }

  /** Come close enough to see the parcels, where the map is. */
  function onApproach() {
    if (config) {
      setGoTo({ centre: null, zoom: config.cadastre.min_zoom });
    }
  }

  /** The map goes to where the device is, once. */
  function onLocate() {
    if (!config) {
      return;
    }
    if (!("geolocation" in navigator)) {
      setLocating({ problem: t("field.problem.unsupported") });
      return;
    }
    setLocating({ problem: null });
    const { high_accuracy, timeout_ms, maximum_age_ms } = config.field.geolocation;
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(null);
        setGoTo({ centre: [coords.longitude, coords.latitude], zoom: config.point_zoom });
      },
      (error) => {
        // Asked once: a position that comes too late is not waited for.
        const problem = error.code === error.PERMISSION_DENIED ? "denied" : "unavailable";
        setLocating({ problem: t(`field.problem.${problem}`) });
      },
      { enableHighAccuracy: high_accuracy, timeout: timeout_ms, maximumAge: maximum_age_ms },
    );
  }

  /** Field mode, walking to a candidate of the detailed map. */
  function onGo(candidate: Candidate) {
    if (!selectedAnalysis) {
      return;
    }
    const { rank, longitude, latitude } = candidate;
    setDraft(null);
    setPage(null);
    setSnap("half");
    setField({ on: true, target: { area_id: selectedAnalysis.id, rank, longitude, latitude } });
  }

  async function onSection(start: Position, end: Position, around: Through | null = null) {
    const count = ++sectionCount.current;
    setDraft(null);
    setThrough(around);
    setSectionLine([start, end]);
    setSection({ state: "asking" });
    const result = await fetchSection(start, end);
    if (count === sectionCount.current) {
      setSection(result.ok ? { state: "done", section: result.section } : { state: "failed", failure: result.failure });
    }
  }

  /** The section under a line through a point, asked for or changed on its page. */
  function onThrough(line: Through) {
    const [start, end] = endsOf(line);
    void onSection(start, end, line);
  }

  function onDraw(lon: number, lat: number) {
    if (!draft || sending) {
      return;
    }
    if (draft.mode === "line") {
      const [start] = draft.vertices;
      if (start) {
        void onSection(start, [lon, lat]);
      } else {
        setDraft({ ...draft, vertices: [[lon, lat]] });
      }
      return;
    }
    if (draft.mode === "point") {
      void send(drawnPoint(lon, lat));
      return;
    }
    const max = config?.search.max_vertices ?? 0;
    if (draft.vertices.length < max) {
      setDraft({ ...draft, vertices: [...draft.vertices, [lon, lat]] });
    }
  }

  const area = selectedArea(session);
  // The detailed maps of this page, and those that complete packs bring back.
  const views = withStoredAnswers(parcels, packs.packs);
  const parcelView = area ? views[areaKey(area)] : undefined;
  const selectedAnalysis = analysisOf(parcelView);
  const parcelLayers = parcelView?.state === "answered" ? parcelView.answer.layers : [];
  const chosenLayer = parcelLayer === undefined ? initialParcelLayer(parcelLayers) : parcelLayer;
  const pastWaterInfo = parcelView?.state === "answered" && selectedAnalysis ? (parcelView.answer.past_water ?? null) : null;
  const pastWaterResult = pastWaterInfo ? (pastWaters[pastWaterInfo.url] ?? null) : null;
  const drawing: ParcelDrawing | null = selectedAnalysis
    ? {
        analysis: selectedAnalysis,
        layer: parcelLayers.find((l) => l.id === chosenLayer) ?? null,
        relief: parcelView?.state === "answered" ? (parcelView.answer.relief ?? null) : null,
        soil: tap.state === "done" && tap.soil?.ok ? tap.soil.profile : null,
        pastWater: pastWaterShown && pastWaterResult?.ok ? pastWaterResult.pastWater : null,
      }
    : null;
  // The places named for water are read once per detailed map, when it has some.
  const pastWaterUrl = pastWaterInfo?.state === "drawn" ? pastWaterInfo.url : null;
  const pastWaterRead = pastWaterUrl !== null && pastWaterUrl in pastWaters;
  useEffect(() => {
    if (pastWaterUrl === null || pastWaterRead) {
      return;
    }
    let current = true;
    void fetchPastWater(pastWaterUrl).then((result) => {
      if (current) {
        setPastWaters((known) => ({ ...known, [pastWaterUrl]: result }));
      }
    });
    return () => {
      current = false;
    };
  }, [pastWaterUrl, pastWaterRead]);
  const spotStands = spot?.area === (area ? areaKey(area) : null) && spot.map === (selectedAnalysis?.id ?? null);
  const lastSpot = spotStands ? spot.at : null;
  const next = nextStep(area, parcelView, lastSpot, config !== null && cadastreVisible(config.cadastre, zoom));
  const below = placeBelow(area, lastSpot);
  const fieldDrawing: FieldDrawing | null = field.on ? { fix: located.fix, target: field.target, follow } : null;
  const land = landOf(area);
  // The zones carry their colours only while the map shows them.
  const zones = drawing?.layer?.unit === "zone" ? zoneLegend(parcelLayers) : [];
  const backToMenu = () => {
    setPage("menu");
  };
  const pageProps = { current: page, onClose: closePage };
  const shown = field.on ? "field" : draft ? "draft" : page ? `page:${page}` : land ? areaKey(land) : "guide";
  const sessionList = (
    <SessionList
      session={session}
      onSelect={(index) => {
        const chosen = session.areas[index];
        if (chosen) {
          openArea(chosen);
        }
      }}
    />
  );
  return (
    <div className="app" data-shown={shown.split(":")[0]} data-section={section !== null}>
      <main className="map-area">
        {config && layers ? (
          <MapView
            config={config}
            national={national}
            rainfall={rainfall}
            area={area}
            parcel={drawing}
            layers={layers}
            tapped={tapped}
            draft={draft}
            section={sectionLine}
            field={fieldDrawing}
            goTo={goTo}
            onZoom={setZoom}
            onTap={(lon, lat, tapZoom) => {
              void onTap(lon, lat, tapZoom);
            }}
            onDraw={onDraw}
          />
        ) : (
          !configFailed && <p className="map-loading">{t("app.loading")}</p>
        )}
      </main>
      <header className="top" hidden={field.on || draft !== null}>
        <h1 className="visually-hidden">{t("app.title")}</h1>
        <SearchBar
          search={search}
          input={searchInput}
          unsynced={outbox.unsynced}
          onSearch={(text) => {
            void onSearch(text);
          }}
          onChoose={(reading) => {
            void choose(reading);
          }}
          onDismiss={() => {
            setSearch({ state: "idle" });
          }}
          onMenu={() => {
            openPage("menu");
          }}
        />
        {drawing && page === null && (
          <ViewSwitch layers={parcelLayers} layer={drawing.layer} analysis={drawing.analysis} onLayer={setParcelLayer} />
        )}
        {config && layers && (
          <div className="map-tools">
            <button
              type="button"
              aria-label={t("menu.layers")}
              onClick={() => {
                openPage("layers");
              }}
            >
              <Icon name="layers" />
            </button>
            <button type="button" aria-label={t("guide.locate")} aria-busy={locating?.problem === null} onClick={onLocate}>
              <Icon name="locate" />
            </button>
          </div>
        )}
        {configFailed && (
          <p className="error search-card" role="alert">
            {t("app.mapUnavailable")}
          </p>
        )}
      </header>
      <Sheet snap={snap} onSnap={setSnap} contentKey={shown}>
        {field.on && config && (
          <FieldPanel
            config={config.field}
            db={fieldDb}
            outbox={outbox}
            located={located}
            analysis={selectedAnalysis}
            target={field.target}
            follow={follow}
            onTarget={(target: Target | null) => {
              setField((current) => ({ ...current, target }));
            }}
            onFollow={setFollow}
            onExit={() => {
              setField((current) => ({ ...current, on: false }));
            }}
          />
        )}
        {!field.on && draft && config && (
          <DrawTools
            draft={draft}
            max={config.search.max_vertices}
            limits={config.section}
            busy={sending}
            onUndo={() => {
              setDraft((current) => current && { ...current, vertices: current.vertices.slice(0, -1) });
            }}
            onFinish={() => {
              void send(drawnPolygon(draft.vertices));
            }}
            onCancel={() => {
              setDraft(null);
            }}
          />
        )}
        {/* Hidden, not taken away: a well half written is there after a tap on the map. */}
        <div hidden={field.on || draft !== null}>
          <div hidden={page !== null}>
            {locating?.problem && (
              <p className="error" role="alert">
                {locating.problem}
              </p>
            )}
            {land ? (
              <LandView
                area={land}
                view={parcelView}
                next={next}
                tab={tab}
                onTab={setTab}
                tap={tap}
                zones={zones}
                layer={drawing?.layer ?? null}
                layerId={chosenLayer}
                onLayer={setParcelLayer}
                pastWater={pastWaterResult}
                pastWaterShown={pastWaterShown}
                onPastWater={setPastWaterShown}
                busy={sending}
                onStart={() => {
                  // A parcel still being looked for does not take this one's place.
                  searchCount.current += 1;
                  setSending(false);
                  onWhole();
                  void onStartParcel(land);
                }}
                onOffer={(at, what) => {
                  void onOffer(at, what);
                }}
                onWhole={onWhole}
                onGo={onGo}
                onBelow={
                  config && below
                    ? () => {
                        onThrough({ centre: below, azimuth: WEST_TO_EAST, length: config.section.from_tap.length_m });
                      }
                    : null
                }
                onBlock={
                  selectedAnalysis
                    ? () => {
                        setBlockOf(selectedAnalysis.id);
                      }
                    : null
                }
                onClose={() => {
                  onWhole();
                  setSession((current) => ({ ...current, selected: -1 }));
                }}
              />
            ) : (
              <Guide
                next={next}
                town={area?.label ?? null}
                busy={sending}
                onFind={() => {
                  searchInput.current?.focus();
                }}
                onLocate={onLocate}
                onApproach={onApproach}
                onOffer={(at) => {
                  void onOffer(at, "point");
                }}
              >
                <InfoPanel tap={tap} comparison={null} zones={zones} />
                {sessionList}
              </Guide>
            )}
          </div>
          <PageView page="menu" title={t("menu.title")} onBack={null} {...pageProps}>
            {config && (
              <Menu
                unsynced={outbox.unsynced}
                onPage={openPage}
                onField={() => {
                  closePage();
                  setField((current) => ({ ...current, on: true }));
                }}
                onDraw={(mode) => {
                  closePage();
                  onWhole();
                  setSearch({ state: "idle" });
                  setDraft({ mode, vertices: [] });
                }}
              />
            )}
          </PageView>
          <PageView page="lands" title={t("menu.lands")} onBack={backToMenu} {...pageProps}>
            {!session.areas.some((a) => landOf(a)) && <p>{t("session.none")}</p>}
            {page === "lands" && sessionList}
            <Comparison rows={comparable(session.areas, views)} />
          </PageView>
          <PageView page="farms" title={t("menu.farms")} headed onBack={backToMenu} {...pageProps}>
            <FarmsPanel
              selectedReference={area?.origin === "cadastral" ? (area.parcel?.reference ?? null) : null}
              onOpen={openArea}
            />
          </PageView>
          <PageView page="wells" title={t("menu.wells")} headed onBack={backToMenu} {...pageProps}>
            <WellsPanel tapped={tapped} onChanged={onWellsChanged} db={fieldDb} outbox={outbox} />
          </PageView>
          <PageView page="packs" title={t("menu.packs")} headed onBack={backToMenu} {...pageProps}>
            {config && (
              <PacksPanel
                config={config}
                national={national}
                area={area}
                answer={parcelView?.state === "answered" && selectedAnalysis ? parcelView.answer : null}
                packs={packs}
                onOpen={onOpenPack}
              />
            )}
          </PageView>
          <PageView page="layers" title={t("menu.layers")} headed onBack={backToMenu} {...pageProps}>
            {config && layers && (
              <LayerPanel
                config={config}
                national={national}
                rainfall={rainfall}
                layers={layers}
                zoom={zoom}
                onChange={setLayers}
              />
            )}
          </PageView>
        </div>
      </Sheet>
      {blockOf !== null && (
        <Suspense fallback={null}>
          <BlockPanel
            areaId={blockOf}
            onClose={() => {
              setBlockOf(null);
            }}
          />
        </Suspense>
      )}
      {config && section && (
        <SectionPanel
          view={section}
          limits={config.section}
          through={through}
          onLine={onThrough}
          onClose={() => {
            sectionCount.current += 1;
            setSection(null);
            setSectionLine(null);
          }}
        />
      )}
    </div>
  );
}
