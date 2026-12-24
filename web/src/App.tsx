// Copyright (c) 2026 Almoon-D. All rights reserved.
// The page: one search box (with an explicit choice when the text reads several ways), the
// drawing tools, the selected area with its detailed map and this session's others, their
// comparison, the layer panel, what a tap found, the map, and the cross-section under a
// drawn line.
import { lazy, Suspense, useEffect, useRef, useState, type SubmitEvent } from "react";

import {
  type AreaOfInterest,
  type AreaResult,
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
import { formatArea, formatDate, formatNumber, lookup, t } from "./i18n/index.ts";
import { InfoPanel, type Tap } from "./map/InfoPanel.tsx";
import { LayerPanel } from "./map/LayerPanel.tsx";
import { initialLayers, type MapLayers, queryableOverlays } from "./map/layers.ts";
import { type Draft, type FieldDrawing, mapWorkerUrl, MapView, type ParcelDrawing } from "./map/MapView.tsx";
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
import { LegalPanel } from "./legal/LegalPanel.tsx";
import { cadastreVisible } from "./map/cadastre.ts";
import { nextStep, placeBelow, type Spot } from "./map/next.ts";
import { NextStepBar } from "./map/NextStepBar.tsx";
import { usePacks } from "./packs/hooks.ts";
import { PacksPanel } from "./packs/PacksPanel.tsx";
import { type PackRecord, withStoredAnswers } from "./packs/store.ts";
import { registerServiceWorker } from "./sw/register.ts";
import { ParcelPanel } from "./parcel/ParcelPanel.tsx";
import { zoneLegend } from "./parcel/zones.ts";
import { WellsPanel } from "./wells/WellsPanel.tsx";
import { endsOf, type Through } from "./section/composition.ts";
import { SectionPanel, type SectionView } from "./section/SectionPanel.tsx";
import {
  areaHeading,
  areaKey,
  interpretationText,
  loadSession,
  saveSession,
  selectedArea,
  type SessionAreas,
  withArea,
} from "./search/areas.ts";

// The block's page and its 3D view load only when opened.
const BlockPanel = lazy(() => import("./block/BlockPanel.tsx").then((m) => ({ default: m.BlockPanel })));

const WEST_TO_EAST = 90;

type Search =
  | { state: "idle" }
  | { state: "searching" }
  | { state: "choosing"; interpretations: Interpretation[] }
  | { state: "failed"; message: string };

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

function Sources({ area }: { area: AreaOfInterest }) {
  if (area.sources.length === 0) {
    return <p className="note">{t("aoi.noSource")}</p>;
  }
  const sources = [...new Set(area.sources.map((s) => s.attribution))].join(", ");
  const oldest = area.sources.map((s) => s.retrieved_at).sort()[0] ?? "";
  return <p className="note">{t("parcel.sources", { sources, date: formatDate(oldest) })}</p>;
}

// On a phone the panel is short: what a search answers must come into view.
function bringIntoView(element: HTMLElement | null): void {
  element?.scrollIntoView({ block: "nearest" });
}

function AreaCard({ area }: { area: AreaOfInterest }) {
  const local = area.centre_local;
  const coordinates = { crs: local.crs, x: formatNumber(local.x), y: formatNumber(local.y) };
  const parcel = area.parcel;
  let size: string | null = null;
  if (area.area_m2 !== null) {
    const key = parcel
      ? "parcel.area"
      : area.origin === "farm"
        ? "farms.area"
        : area.origin.startsWith("sigpac")
          ? "aoi.sigpacArea"
          : "aoi.area";
    size = t(key, { area: formatArea(area.area_m2) });
  }
  const place = area.municipality
    ? t("parcel.place", { municipality: area.municipality, province: area.province })
    : t("aoi.province", { province: area.province });
  const centreKey = parcel ? "parcel.point" : area.geometry.type === "Point" ? "aoi.point" : "aoi.centre";
  return (
    <section className="area" aria-live="polite" ref={bringIntoView}>
      <h2>{areaHeading(area)}</h2>
      <p>{place}</p>
      {size && <p>{size}</p>}
      {area.references && area.references.length > 0 && (
        <p className="note references">{t("farms.areaParcels", { references: area.references.join(" · ") })}</p>
      )}
      <p>{t(centreKey, coordinates)}</p>
      {parcel && <p className="note">{t("parcel.precision")}</p>}
      {!area.land_checked && <p className="note">{t("aoi.notChecked")}</p>}
      <Sources area={area} />
    </section>
  );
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

function DrawTools({
  draft,
  max,
  limits,
  busy,
  onStart,
  onUndo,
  onFinish,
  onCancel,
}: {
  draft: Draft | null;
  max: number;
  limits: MapConfig["section"];
  busy: boolean;
  onStart: (mode: Draft["mode"]) => void;
  onUndo: () => void;
  onFinish: () => void;
  onCancel: () => void;
}) {
  if (busy) {
    return <p className="note">{t("draw.sending")}</p>;
  }
  if (!draft) {
    return (
      <div className="draw-row">
        <button
          type="button"
          className="secondary"
          onClick={() => {
            onStart("point");
          }}
        >
          {t("draw.point")}
        </button>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            onStart("polygon");
          }}
        >
          {t("draw.polygon")}
        </button>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            onStart("line");
          }}
        >
          {t("draw.line")}
        </button>
      </div>
    );
  }
  const count = draft.vertices.length;
  return (
    <div className="drawing" role="group" aria-label={t(`draw.${draft.mode}`)}>
      <p className="note">{draftHint(draft, max, limits)}</p>
      {draft.mode === "polygon" && count >= max && <p className="note">{t("draw.full")}</p>}
      <div className="draw-row">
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

function SessionList({ session, onSelect }: { session: SessionAreas; onSelect: (index: number) => void }) {
  if (session.areas.length < 2) {
    return null;
  }
  return (
    <section className="session">
      <h2>{t("session.heading")}</h2>
      <ul>
        {session.areas.map((area, index) => (
          <li key={areaKey(area)}>
            <button
              type="button"
              className="link"
              aria-current={index === session.selected ? "true" : undefined}
              onClick={() => {
                onSelect(index);
              }}
            >
              {areaHeading(area)}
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
  const [query, setQuery] = useState("");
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
  // The detailed map whose 3D block is open, from the bar under the map.
  const [blockOf, setBlockOf] = useState<string | null>(null);
  // Only the answers to the latest tap, and to the latest search, are shown.
  const tapCount = useRef(0);
  const searchCount = useRef(0);
  // Field mode: on or off and the spot walked to (kept for a reload), the device's store
  // and outbox (sending whether or not field mode is on), and the position while it is on.
  const [field, setField] = useState<FieldSession>(() => loadFieldSession());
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
    setSearch({ state: "idle" });
    setSession((current) => withArea(current, packArea, config?.search.session_areas ?? 1));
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
    setSpot({
      at: { longitude: lon, latitude: lat, near: cadastreVisible(config.cadastre, tapZoom) },
      area: area ? areaKey(area) : null,
      map: selectedAnalysis?.id ?? null,
    });
    const asked = queryableOverlays(config, layers, lon, lat, tapZoom);
    const askNational = nationalAnswersTap(national, layers, lon, lat);
    const detailed = onAnalysis(selectedAnalysis, lon, lat) ? selectedAnalysis : null;
    const station = layers.rainfall.visible ? stationAt(rainfall, lon, lat, tapZoom) : null;
    const rainfallTap = station && rainfall?.layer ? { station, layer: rainfall.layer } : null;
    const shownPlaces = drawing?.pastWater ?? null;
    const place = shownPlaces ? placeAt(shownPlaces, lon, lat, tapZoom, pastWaterInfo?.tap_radius_px ?? 0) : null;
    const pastWaterTap = place && shownPlaces ? { place, source: shownPlaces } : null;
    const count = ++tapCount.current;
    if (asked.length === 0 && !askNational && !detailed && !rainfallTap && !pastWaterTap) {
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
      });
    }
  }

  /** Select the area of an answer, or say why there is none (and select nothing). */
  function settle(result: AreaResult, count: number): AreaOfInterest | null {
    if (count !== searchCount.current) {
      return null;
    }
    setSpot(null);
    if (result.ok) {
      setSession((current) => withArea(current, result.area, config?.search.session_areas ?? 1));
      setSearch({ state: "idle" });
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

  async function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setDraft(null);
    if (!query.trim()) {
      setSearch({ state: "failed", message: t("error.empty_query") });
      return;
    }
    const count = ++searchCount.current;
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

  /** "Estudiar el agua aquí": the tapped point becomes the area, and its detailed map starts. */
  async function onOffer(lon: number, lat: number) {
    const chosen = await send(drawnPoint(lon, lat));
    if (chosen) {
      await onStartParcel(chosen);
    }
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
  const searching = search.state === "searching";
  const spotStands = spot?.area === (area ? areaKey(area) : null) && spot.map === (selectedAnalysis?.id ?? null);
  const lastSpot = spotStands ? spot.at : null;
  const next = nextStep(area, parcelView, lastSpot, config !== null && cadastreVisible(config.cadastre, zoom));
  const below = placeBelow(area, lastSpot);
  const fieldDrawing: FieldDrawing | null = field.on ? { fix: located.fix, target: field.target, follow } : null;
  return (
    <div className="app">
      <aside className={field.on ? "panel field" : "panel"}>
        {field.on && config ? (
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
        ) : (
          <>
        <div className="title-row">
          <h1>{t("app.title")}</h1>
          {config && (
            <button
              type="button"
              className="secondary"
              data-unsynced={outbox.unsynced}
              onClick={() => {
                setDraft(null);
                setField((current) => ({ ...current, on: true }));
              }}
            >
              {outbox.unsynced > 0 ? t("field.enterUnsynced", { count: outbox.unsynced }) : t("field.enter")}
            </button>
          )}
        </div>
        <form
          role="search"
          onSubmit={(event) => {
            void onSubmit(event);
          }}
        >
          <label htmlFor="search">{t("search.label")}</label>
          <div className="search-row">
            <input
              id="search"
              name="search"
              autoComplete="off"
              spellCheck={false}
              placeholder={t("search.placeholder")}
              aria-describedby="search-hint"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
              }}
            />
            <button type="submit" disabled={searching}>
              {searching ? t("search.searching") : t("search.submit")}
            </button>
          </div>
          <p id="search-hint" className="note">
            {t("search.hint")}
          </p>
        </form>
        {config && (
          <DrawTools
            draft={draft}
            max={config.search.max_vertices}
            limits={config.section}
            busy={sending}
            onStart={(mode) => {
              setSearch({ state: "idle" });
              setDraft({ mode, vertices: [] });
            }}
            onUndo={() => {
              setDraft((current) => current && { ...current, vertices: current.vertices.slice(0, -1) });
            }}
            onFinish={() => {
              if (draft) {
                void send(drawnPolygon(draft.vertices));
              }
            }}
            onCancel={() => {
              setDraft(null);
            }}
          />
        )}
        {search.state === "choosing" && (
          <section className="choices" aria-labelledby="choices-heading" ref={bringIntoView}>
            <h2 id="choices-heading">{t("choice.heading")}</h2>
            <p className="note">{t("choice.hint")}</p>
            <ul>
              {search.interpretations.map((reading) => (
                <li key={reading.resolve}>
                  <button
                    type="button"
                    className="link"
                    onClick={() => {
                      void choose(reading);
                    }}
                  >
                    {interpretationText(reading)}
                  </button>
                </li>
              ))}
            </ul>
            <button
              type="button"
              className="secondary"
              onClick={() => {
                setSearch({ state: "idle" });
              }}
            >
              {t("choice.cancel")}
            </button>
          </section>
        )}
        {search.state === "failed" && (
          <p className="error" role="alert" ref={bringIntoView}>
            {search.message}
          </p>
        )}
        {area && <AreaCard key={areaKey(area)} area={area} />}
        {area && <LegalPanel area={area} />}
        {area && (
          <ParcelPanel
            view={parcelView}
            layer={chosenLayer}
            onStart={() => {
              void onStartParcel(area);
            }}
            onLayer={setParcelLayer}
            pastWater={pastWaterResult}
            pastWaterShown={pastWaterShown}
            onPastWater={setPastWaterShown}
          />
        )}
        <FarmsPanel
          selectedReference={area?.origin === "cadastral" ? (area.parcel?.reference ?? null) : null}
          onOpen={(farmArea) => {
            setSearch({ state: "idle" });
            setSession((current) => withArea(current, farmArea, config?.search.session_areas ?? 1));
          }}
        />
        <WellsPanel tapped={tapped} onChanged={onWellsChanged} db={fieldDb} outbox={outbox} />
        <SessionList
          session={session}
          onSelect={(index) => {
            setSearch({ state: "idle" });
            setSession((current) => ({ ...current, selected: index }));
          }}
        />
        <Comparison rows={comparable(session.areas, views)} />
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
        {config && layers && (
          <>
            <InfoPanel tap={tap} water={selectedAnalysis?.comparison?.water ?? null} zones={zoneLegend(parcelLayers)} />
            <LayerPanel
              config={config}
              national={national}
              rainfall={rainfall}
              layers={layers}
              zoom={zoom}
              onChange={setLayers}
            />
          </>
        )}
        {configFailed && (
          <p className="error" role="alert">
            {t("app.mapUnavailable")}
          </p>
        )}
          </>
        )}
      </aside>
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
            onZoom={setZoom}
            onTap={(lon, lat, tapZoom) => {
              void onTap(lon, lat, tapZoom);
            }}
            onDraw={onDraw}
          />
        ) : (
          !configFailed && <p>{t("app.loading")}</p>
        )}
        {config && layers && !field.on && !draft && !section && (
          <NextStepBar
            next={next}
            analysis={selectedAnalysis}
            layer={drawing?.layer ?? null}
            zones={zoneLegend(parcelLayers)}
            explained={tap.state === "done" ? tap.parcel : null}
            busy={sending}
            onOffer={(lon, lat) => {
              void onOffer(lon, lat);
            }}
            onStart={() => {
              if (area) {
                void onStartParcel(area);
              }
            }}
            onDetails={(what) => {
              document.querySelector(what === "tap" ? ".panel .info" : ".panel .parcel")?.scrollIntoView({ block: "start" });
            }}
            onBelow={
              below &&
              (() => {
                onThrough({ centre: below, azimuth: WEST_TO_EAST, length: config.section.from_tap.length_m });
              })
            }
            onBlock={
              selectedAnalysis &&
              (() => {
                setBlockOf(selectedAnalysis.id);
              })
            }
          />
        )}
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
      </main>
    </div>
  );
}
