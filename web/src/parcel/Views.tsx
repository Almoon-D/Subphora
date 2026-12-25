// Copyright (c) 2026 Almoon-D. All rights reserved.
// The switch between the views of a farm's map, on the map itself, with the scale of the one
// shown; and, in the sheet, what that scale measures and what it does not say (decision 0070).
import { useLayoutEffect, useRef } from "react";

import type { AreaAnalysis, AreaChance, Chance, DepthRange, KnownPlace, KnownWater, ParcelLayer } from "../api.ts";
import { formatAreaShort, formatNumber, lookup, t } from "../i18n/index.ts";
import { alongScale, heldRange, heldText, knownDistance, knownFacts, knownMark, stopText, viewsOf } from "./views.ts";

const percent = (share: number) => `${String(share * 100)}%`;

/** A scale that is the same for every farm, with the part of it this one holds. */
export function FixedScale({ layer, analysis }: { layer: ParcelLayer; analysis: AreaAnalysis }) {
  const stops = layer.stops ?? [];
  const held = heldRange(layer.unit, analysis);
  const low = held && alongScale(stops, held.low);
  const high = held && alongScale(stops, held.high);
  return (
    <div className="fixed-scale" data-scale={layer.unit}>
      {held && low !== null && high !== null && (
        <>
          <p className="held-text">{heldText(layer.unit, held)}</p>
          <div className="held" aria-hidden="true">
            <span style={{ left: `min(${percent(low)}, 100% - 6px)`, width: percent(high - low) }} />
          </div>
        </>
      )}
      <div
        className="ramp"
        style={{ background: `linear-gradient(to right, ${stops.map((stop) => stop.colour).join(", ")})` }}
        aria-hidden="true"
      />
      <ol className="stops">
        {stops.map((stop, index) => (
          <li key={stop.at}>{stopText(layer.unit, stop, index === stops.length - 1)}</li>
        ))}
      </ol>
    </div>
  );
}

/** On the map: which view is shown, how to change it, and its scale. */
export function ViewSwitch({
  layers,
  layer,
  analysis,
  onLayer,
}: {
  layers: readonly ParcelLayer[];
  layer: ParcelLayer | null;
  analysis: AreaAnalysis;
  onLayer: (id: string) => void;
}) {
  const views = viewsOf(layers);
  const card = useRef<HTMLElement>(null);
  const drawn = views.length > 1;

  // What lies under it on the map makes room for it (styles.css).
  useLayoutEffect(() => {
    const element = card.current;
    const app = element?.closest<HTMLElement>(".app");
    if (!drawn || !element || !app) {
      return;
    }
    const observer = new ResizeObserver(() => {
      app.style.setProperty("--views-height", `${String(Math.round(element.offsetHeight))}px`);
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
      app.style.removeProperty("--views-height");
    };
  }, [drawn]);

  if (!drawn) {
    return null;
  }
  const shown = views.find((view) => view.id === layer?.id);
  return (
    <section ref={card} className="map-views" aria-label={t("views.heading")}>
      <div className="view-switch" role="group" aria-label={t("views.heading")}>
        {views.map((view) => (
          <button
            key={view.id}
            type="button"
            aria-pressed={view.id === shown?.id}
            data-view={view.unit}
            onClick={() => {
              onLayer(view.id);
            }}
          >
            {t(`views.name.${view.unit}`)}
          </button>
        ))}
      </div>
      {shown && (
        <div className="view-key">
          {shown.unit === "zone" ? <p>{t("views.own")}</p> : <FixedScale layer={shown} analysis={analysis} />}
        </div>
      )}
    </section>
  );
}

function DepthMeaning({ range }: { range: DepthRange }) {
  const unknown = Math.round((1 - range.known_share) * 100);
  return (
    <>
      <p>{t("views.depth.same")}</p>
      <p>{t("views.depth.margin", { margin: formatNumber(range.margin_m) })}</p>
      {unknown > 0 && <p>{t("views.depth.unknown", { share: unknown })}</p>}
    </>
  );
}

/** The old boreholes on one kind of ground: how many of each hundred found water. */
function ChanceLine({ chance, area }: { chance: Chance; area?: string }) {
  return (
    <>
      <strong>{t("views.chance.share", { share: formatNumber(chance.share * 100) })}</strong>{" "}
      {t(`views.chance.${chance.kind}`)}
      {area && ` (${area})`}
      {". "}
      {t("views.chance.interval", {
        low: formatNumber(chance.low * 100),
        high: formatNumber(chance.high * 100),
        boreholes: chance.boreholes,
      })}
    </>
  );
}

/** The same at the spot that was tapped. */
export function SpotChance({ chance }: { chance: Chance }) {
  return (
    <div className="scale-meaning note" data-chance={chance.kind}>
      <p>
        <ChanceLine chance={chance} />
      </p>
      <p>{t("views.chance.limits")}</p>
    </div>
  );
}

function ChanceMeaning({ chance }: { chance: AreaChance }) {
  return (
    <>
      <ul className="chance-parts">
        {chance.parts.map(({ chance: found, area_m2 }) => (
          <li key={found.kind} data-chance={found.kind}>
            <ChanceLine chance={found} {...(chance.parts.length > 1 && { area: formatAreaShort(area_m2) })} />
          </li>
        ))}
      </ul>
      <p>{t("views.chance.limits")}</p>
      <p>{t("views.chance.alike")}</p>
    </>
  );
}

/** Under the answer: what the colours shown measure, and what they do not say. */
export function ScaleMeaning({ layer, analysis }: { layer: ParcelLayer; analysis: AreaAnalysis }) {
  return (
    <div className="scale-meaning note" data-meaning={layer.unit}>
      {layer.unit === "depth" && analysis.depth_range && <DepthMeaning range={analysis.depth_range} />}
      {layer.unit === "chance" && analysis.chance && <ChanceMeaning chance={analysis.chance} />}
    </div>
  );
}

/** The marks over any view: where water was seen, or looked for and not found, or a right to it. */
export function KnownWaterKey({ known }: { known: KnownWater }) {
  const km = formatNumber(known.within_m / 1000);
  const wet = known.places.filter((place) => place.water);
  const dry = known.places.filter((place) => place.water === false).length;
  const rights = known.places.length - wet.length - dry;
  const [nearest] = wet;
  return (
    <section className="known-water" data-known-water={wet.length} data-known-dry={dry} data-known-rights={rights}>
      <h3>{t("known.heading")}</h3>
      {nearest ? (
        <p className="note">
          <span className="known-mark" aria-hidden="true" />
          {t("known.seen", { count: wet.length, km, nearest: knownDistance(nearest) })}
        </p>
      ) : (
        <p className="note">{t("known.none", { km })}</p>
      )}
      {dry > 0 && (
        <p className="note">
          <span className="known-mark dry" aria-hidden="true" />
          {t("known.dry", { count: dry })}
        </p>
      )}
      {rights > 0 && (
        <p className="note">
          <span className="known-mark right" aria-hidden="true" />
          {t("known.right", { count: rights })}
        </p>
      )}
      {known.places.length > 0 && <p className="note">{t("known.limits")}</p>}
    </section>
  );
}

/** What was seen at the mark that was tapped. */
export function KnownPlaceView({ place }: { place: KnownPlace }) {
  const card = useRef<HTMLElement>(null);
  // The sheet may have been read further down.
  useLayoutEffect(() => {
    card.current?.scrollIntoView({ block: "start" });
  }, [place]);
  return (
    <section ref={card} className="known-place" data-known-place={place.kind} aria-live="polite">
      <h3>
        <span className={`known-mark ${knownMark(place)}`} aria-hidden="true" />
        {t(`known.${knownMark(place)}Place`)}
      </h3>
      <p>
        {lookup(`known.kind.${place.kind}`, place.kind)}, {knownDistance(place)}.
      </p>
      <ul>
        {knownFacts(place).map((fact) => (
          <li key={fact}>{fact}</li>
        ))}
      </ul>
      <p className="note">{t("known.position", { metres: formatNumber(place.position_m) })}</p>
    </section>
  );
}
