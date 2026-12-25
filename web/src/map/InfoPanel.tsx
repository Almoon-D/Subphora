// Copyright (c) 2026 Almoon-D. All rights reserved.
// What the switched-on layers hold at the tapped point, each with its source and date.
import type {
  KnownPlace,
  AreaComparison,
  ExplainResult,
  FeatureInfo,
  InfoResult,
  LegendClass,
  ParcelExplainResult,
  PastWater,
  PastWaterPoint,
  RainfallLayer,
  SoilResult,
  StationRainfall,
} from "../api.ts";
import { formatDate, formatNumber, lookup, t } from "../i18n/index.ts";
import { PastWaterPlaceView } from "../parcel/PastWater.tsx";
import { SoilProfileView } from "../parcel/SoilProfileView.tsx";
import { NationalExplanation, ParcelExplanationView } from "./Explanation.tsx";
import { describeDetail } from "./LayerPanel.tsx";
import { millimetres, monthText } from "./rainfall.ts";

/** Idle: no tap yet; nothing: a tap with no layer to ask. Neither shows the panel. */
export type Tap =
  | { state: "idle" }
  | { state: "nothing" }
  | { state: "loading" }
  | {
      state: "done";
      results: InfoResult[];
      national: ExplainResult | null;
      /** The selected area's detailed map, when the tap falls on it. */
      parcel: ParcelExplainResult | null;
      /** The soil profile there, when the tap falls on the detailed map. */
      soil?: SoilResult | null;
      /** The rainfall station the tap fell on, with its layer. */
      rainfall?: { station: StationRainfall; layer: RainfallLayer } | null;
      /** The place named for water the tap fell on, with where it came from. */
      pastWater?: { place: PastWaterPoint; source: PastWater } | null;
      /** The place where water was seen, or looked for in vain, the tap fell on: told by the
       * land's page, not here. */
      known?: KnownPlace | null;
    };

function Value({ value }: { value: string }) {
  if (value.startsWith("https://")) {
    return (
      <a href={value} target="_blank" rel="noopener noreferrer">
        {value}
      </a>
    );
  }
  return <>{value}</>;
}

/** Which layer answered, at what scale and of what date, and the regional ones that did not. */
function AnsweredBy({ info }: { info: FeatureInfo }) {
  const answer = info.answered_by;
  const who =
    answer.level === "regional"
      ? t("info.answeredRegional", {
          publisher: answer.publisher,
          area: lookup(`area.${answer.area_id ?? ""}`, answer.area_id ?? ""),
          detail: describeDetail(answer.detail),
        })
      : t("info.answeredNational", { publisher: answer.publisher, detail: describeDetail(answer.detail) });
  return (
    <>
      <p className="note answered" data-answered={answer.layer_id}>
        {who}
      </p>
      {info.fallbacks.map((fallback) => (
        <p key={fallback.layer_id} className="note" data-fallback={fallback.reason}>
          {t(`info.fallback.${fallback.reason}`, { title: lookup(`layer.${fallback.layer_id}`, fallback.layer_id) })}
        </p>
      ))}
    </>
  );
}

function Result({ result }: { result: InfoResult }) {
  const title = lookup(`layer.${result.layerId}`, result.layerId);
  if (!result.ok) {
    return (
      <li className="info-layer">
        <h3>{title}</h3>
        <p className="error">{t(`info.error.${result.failure}`)}</p>
      </li>
    );
  }
  const { info } = result;
  return (
    <li className="info-layer">
      <h3>{title}</h3>
      {info.features.length === 0 && <p className="note">{t("info.empty")}</p>}
      {info.features.map((feature, index) => (
        <dl key={index}>
          {feature.fields.map((field) => (
            <div key={field.name}>
              <dt>{lookup(`field.${field.name}`, field.name)}</dt>
              <dd>
                <Value value={field.value} />
              </dd>
            </div>
          ))}
        </dl>
      ))}
      <AnsweredBy info={info} />
      <p className="note">
        {t("info.source", { attribution: info.source.attribution, date: formatDate(info.source.retrieved_at) })}
      </p>
    </li>
  );
}

/** A rainfall station: the year's total against its normal, or why there is no comparison. */
function RainfallStationView({ station, layer }: { station: StationRainfall; layer: RainfallLayer }) {
  const from = monthText(layer.first_month);
  const to = monthText(layer.last_month);
  return (
    <li className="info-layer" data-station={station.station} data-state={station.state}>
      <h3>{t("rainfall.heading", { name: station.name })}</h3>
      <p className="note">
        {station.altitude_m === null
          ? t("rainfall.stationNoAltitude", { station: station.station, province: station.province })
          : t("rainfall.station", {
              station: station.station,
              province: station.province,
              altitude: formatNumber(station.altitude_m),
            })}
      </p>
      <dl>
        <div>
          <dt>{t("rainfall.total", { from, to })}</dt>
          <dd>{millimetres(station.total_mm)}</dd>
        </div>
        {station.normal_mm !== null && station.normal_years !== null && (
          <div>
            <dt>{t("rainfall.normal", { years: station.normal_years })}</dt>
            <dd>{millimetres(station.normal_mm)}</dd>
          </div>
        )}
        {station.percent_of_normal !== null && (
          <div>
            <dt>{t("rainfall.percent")}</dt>
            <dd>{`${formatNumber(station.percent_of_normal)}\u00a0%`}</dd>
          </div>
        )}
      </dl>
      {station.state !== "compared" && <p className="note">{t(`rainfall.state.${station.state}`)}</p>}
      <details>
        <summary>{t("rainfall.months")}</summary>
        <dl>
          {station.months.map((month) => (
            <div key={month.month}>
              <dt>{monthText(month.month)}</dt>
              <dd>{millimetres(month.total_mm)}</dd>
            </div>
          ))}
        </dl>
      </details>
      <p className="note">
        {t("rainfall.source", { attribution: layer.source.attribution, date: formatDate(layer.source.retrieved_at) })}
      </p>
    </li>
  );
}

export function InfoPanel({
  tap,
  comparison,
  zones,
}: {
  tap: Tap;
  /** The selected area's comparison, and the colours of its zones. */
  comparison: AreaComparison | null;
  zones: LegendClass[];
}) {
  if (tap.state === "idle" || tap.state === "nothing") {
    return null;
  }
  if (
    tap.state === "done" &&
    !(tap.parcel ?? tap.pastWater ?? tap.soil ?? tap.national ?? tap.rainfall) &&
    tap.results.length === 0
  ) {
    return null;
  }
  return (
    <section className="info" aria-labelledby="info-heading" aria-live="polite">
      <h2 id="info-heading">{t("info.heading")}</h2>
      {tap.state === "loading" && <p>{t("info.loading")}</p>}
      {tap.state === "done" && (
        <ul>
          {tap.parcel && <ParcelExplanationView result={tap.parcel} comparison={comparison} zones={zones} />}
          {tap.pastWater && <PastWaterPlaceView place={tap.pastWater.place} source={tap.pastWater.source} />}
          {tap.soil && <SoilProfileView result={tap.soil} />}
          {tap.national && <NationalExplanation result={tap.national} />}
          {tap.rainfall && <RainfallStationView station={tap.rainfall.station} layer={tap.rainfall.layer} />}
          {tap.results.map((result) => (
            <Result key={result.layerId} result={result} />
          ))}
        </ul>
      )}
    </section>
  );
}
