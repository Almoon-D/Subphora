// Copyright (c) 2026 Almoon-D. All rights reserved.
// The land chosen, in four tabs: where to drill (the button that asks, the wait, the answer
// and what it rests on), what lies below, the permits, and the data behind it all. The tabs
// not shown stay in the page, so that nothing read is asked again.
import { type ReactNode, useEffect, useState } from "react";

import type { AreaOfInterest, Candidate, LegendClass, ParcelLayer, PastWaterResult } from "../api.ts";
import { formatNumber, lookup, t } from "../i18n/index.ts";
import { LegalPanel, useLegal } from "../legal/LegalPanel.tsx";
import { InfoPanel, type Tap } from "../map/InfoPanel.tsx";
import type { NextStep, Spot } from "../map/next.ts";
import { OldBoreholesSection } from "../parcel/OldBoreholes.tsx";
import { RegisteredWellsSection } from "../parcel/RegisteredWells.tsx";
import { AreaData, Candidates } from "../parcel/ParcelPanel.tsx";
import { analysisOf, type ParcelView } from "../parcel/parcel.ts";
import { KnownPlaceView } from "../parcel/Views.tsx";
import { ZonesSection } from "../parcel/Zones.tsx";
import { landSummary, landTitle } from "../search/areas.ts";
import { Icon } from "../ui/Icon.tsx";
import { AreaAnswer, SpotAnswer } from "./Answer.tsx";
import { AreaCard } from "./AreaCard.tsx";

export const TABS = ["where", "below", "legal", "data"] as const;
export type Tab = (typeof TABS)[number];

interface Props {
  area: AreaOfInterest;
  view: ParcelView | undefined;
  next: NextStep;
  tab: Tab;
  onTab: (tab: Tab) => void;
  tap: Tap;
  /** The colours of the area's zones. */
  zones: LegendClass[];
  /** The layer of the detailed map drawn, and its id. */
  layer: ParcelLayer | null;
  layerId: string | null;
  onLayer: (id: string | null) => void;
  pastWater: PastWaterResult | null;
  pastWaterShown: boolean;
  onPastWater: (shown: boolean) => void;
  busy: boolean;
  onStart: () => void;
  onOffer: (spot: Spot, what: "parcel" | "point") => void;
  /** Back from a tapped spot to the whole land. */
  onWhole: () => void;
  onGo: (candidate: Candidate) => void;
  /** The section under the chosen place; null where there is none. */
  onBelow: (() => void) | null;
  /** The 3D block; null until the detailed map is drawn. */
  onBlock: (() => void) | null;
  onClose: () => void;
}

const SECOND_MS = 1000;
const MINUTE_S = 60;

/** The wait, with the time it has taken: the server says no more than that it works. */
function Waiting({ queued }: { queued: boolean }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const started = Date.now();
    const timer = setInterval(() => {
      setSeconds(Math.floor((Date.now() - started) / SECOND_MS));
    }, SECOND_MS);
    return () => {
      clearInterval(timer);
    };
  }, []);
  const clock = `${formatNumber(Math.floor(seconds / MINUTE_S))}:${String(seconds % MINUTE_S).padStart(2, "0")}`;
  return (
    <div className="waiting">
      <h3>{t(queued ? "land.queued" : "land.running")}</h3>
      <p className="progress" aria-busy="true" />
      <p className="note">
        {t("land.runningText")} <span aria-hidden="true">{clock}</span>
      </p>
    </div>
  );
}

function Offer({ next, busy, onOffer }: { next: NextStep; busy: boolean; onOffer: Props["onOffer"] }) {
  if (next.step === "looking") {
    return (
      <div className="offer" role="status">
        <p>{t("guide.looking")}</p>
      </div>
    );
  }
  if (next.step !== "offer") {
    return null;
  }
  return (
    <div className="offer">
      <p>{t(next.what === "parcel" ? "land.outside" : next.unreached ? "guide.unreached" : "guide.noParcel")}</p>
      <button
        type="button"
        className="secondary"
        disabled={busy}
        onClick={() => {
          onOffer(next.spot, next.what);
        }}
      >
        {t(busy ? "next.checking" : next.what === "parcel" ? "land.choose" : "guide.point")}
      </button>
    </div>
  );
}

function Start({ view, onStart }: { view: ParcelView | undefined; onStart: () => void }) {
  const failure =
    view?.state === "failed"
      ? view.failure
      : view?.state === "answered" && view.answer.job.state === "failed"
        ? (view.answer.job.failure ?? "unexpected")
        : null;
  return (
    <div className="start">
      {failure ? (
        <p className="error" role="alert" data-failure={failure}>
          {lookup(`detailed.error.${failure}`, t("detailed.error.unexpected"))}
        </p>
      ) : (
        <p>{t("land.intro")}</p>
      )}
      <button type="button" className="main" onClick={onStart}>
        {t(failure ? "land.retry" : "land.start")}
      </button>
      {!failure && <p className="note">{t("land.time")}</p>}
    </div>
  );
}

function BelowTab({ tapped, onBelow, onBlock }: { tapped: boolean; onBelow: Props["onBelow"]; onBlock: Props["onBlock"] }) {
  return (
    <>
      <p>{t(tapped ? "below.introTapped" : "below.intro")}</p>
      <ul className="rows">
        <li>
          <button type="button" className="row" disabled={!onBelow} onClick={() => onBelow?.()}>
            <span className="row-icon">
              <Icon name="section" />
            </span>
            <span className="row-text">
              <strong>{t("next.below")}</strong>
              <span className="note">{t("below.sectionHint")}</span>
            </span>
            <Icon name="next" />
          </button>
        </li>
        <li>
          <button type="button" className="row" disabled={!onBlock} onClick={() => onBlock?.()}>
            <span className="row-icon">
              <Icon name="block" />
            </span>
            <span className="row-text">
              <strong>{t("block.open")}</strong>
              <span className="note">{t(onBlock ? "block.openHint" : "below.blockNeeds")}</span>
            </span>
            <Icon name="next" />
          </button>
        </li>
      </ul>
    </>
  );
}

export function LandView(props: Props) {
  const { area, view, next, tab, onTab, tap, zones, layer, busy, onStart, onOffer, onWhole, onGo, onBelow, onBlock, onClose } =
    props;
  const legal = useLegal(area);
  const analysis = analysisOf(view);
  const answer = view?.state === "answered" ? view.answer : null;
  const state = answer ? answer.job.state : (view?.state ?? "idle");
  const running = view !== undefined && analysis === null && state !== "failed";
  const tapped = next.step === "done" && next.tapped;
  const info = <InfoPanel tap={tap} comparison={analysis?.comparison ?? null} zones={zones} />;
  const panels: Record<Tab, ReactNode> = {
    where: (
      <>
        {tap.state === "done" && tap.known && <KnownPlaceView place={tap.known} />}
        <Offer next={next} busy={busy} onOffer={onOffer} />
        {running && <Waiting queued={state === "queued"} />}
        {!running && !analysis && <Start view={view} onStart={onStart} />}
        {analysis &&
          (tapped ? (
            <SpotAnswer
              explained={tap.state === "done" ? tap.parcel : null}
              analysis={analysis}
              legend={zones}
              layer={layer}
              onBack={onWhole}
            />
          ) : (
            <AreaAnswer
              analysis={analysis}
              legend={zones}
              layer={layer}
              onGo={onGo}
            />
          ))}
        {tapped ? (
          <details className="more" open={tap.state === "done" && tap.results.length > 0}>
            <summary>{t("spot.all")}</summary>
            {info}
          </details>
        ) : (
          info
        )}
        {analysis && (
          <>
            {analysis.comparison && (
              <details className="more">
                <summary>{t(analysis.comparison.zones.length > 0 ? "land.zones" : "land.noZones")}</summary>
                <ZonesSection comparison={analysis.comparison} legend={zones} />
              </details>
            )}
            <details className="more">
              <summary>{analysis.candidates.length > 0
                  ? t("land.candidates", { count: analysis.candidates.length })
                  : t("land.noCandidates")}</summary>
              <Candidates analysis={analysis} legend={zones} onGo={onGo} />
            </details>
            {analysis.registered_wells && (
              <details className="more">
                <summary>{t("land.registeredWells")}</summary>
                <RegisteredWellsSection found={analysis.registered_wells} />
              </details>
            )}
            {analysis.old_boreholes && (
              <details className="more">
                <summary>{t("land.oldBoreholes")}</summary>
                <OldBoreholesSection found={analysis.old_boreholes} />
              </details>
            )}
          </>
        )}
      </>
    ),
    below: <BelowTab tapped={tapped} onBelow={onBelow} onBlock={onBlock} />,
    legal: <LegalPanel view={legal} />,
    data: (
      <>
        {answer && analysis ? (
          <AreaData
            answer={answer}
            layer={props.layerId}
            onLayer={props.onLayer}
            pastWater={props.pastWater}
            pastWaterShown={props.pastWaterShown}
            onPastWater={props.onPastWater}
          />
        ) : (
          <p className="note">{t("land.noData")}</p>
        )}
        <AreaCard area={area} />
      </>
    ),
  };
  return (
    <section className="land" aria-labelledby="land-heading" data-state={state} data-next={next.step}>
      <header className="land-header">
        <div>
          <h2 id="land-heading">{landTitle(area)}</h2>
          <p className="note">{landSummary(area)}</p>
        </div>
        <button type="button" className="bare" aria-label={t("land.close")} onClick={onClose}>
          <Icon name="close" />
        </button>
      </header>
      <div className="tabs" role="tablist" aria-label={t("land.tabs")}>
        {TABS.map((id) => (
          <button
            key={id}
            type="button"
            role="tab"
            id={`tab-${id}`}
            aria-controls={`panel-${id}`}
            aria-selected={tab === id}
            onClick={() => {
              onTab(id);
            }}
          >
            {t(`land.tab.${id}`)}
          </button>
        ))}
      </div>
      {TABS.map((id) => (
        <div key={id} role="tabpanel" id={`panel-${id}`} aria-labelledby={`tab-${id}`} hidden={tab !== id}>
          {panels[id]}
        </div>
      ))}
    </section>
  );
}
