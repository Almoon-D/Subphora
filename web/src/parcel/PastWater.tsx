// Copyright (c) 2026 Almoon-D. All rights reserved.
// Evidence of past water on the detailed map (decision 0048): the switch that draws the
// places of IGN's Nomenclátor named for water, how many hold each word, why there are none,
// and a tapped place's name, kind, source and date. A name recalls water found once; it
// never says water is there today, and it enters the index only where validation admits it.
import type { ParcelPastWater, PastWater, PastWaterPoint, PastWaterResult } from "../api.ts";
import { formatDate, formatNumber, lookup, t } from "../i18n/index.ts";
import { wordCounts } from "./pastWater.ts";

interface Props {
  info: ParcelPastWater;
  result: PastWaterResult | null;
  shown: boolean;
  onShow: (shown: boolean) => void;
}

export function PastWaterSection({ info, result, shown, onShow }: Props) {
  const pastWater = result?.ok ? result.pastWater : null;
  return (
    <div className="past-water" data-past-water-state={info.state}>
      <h3>{t("pastWater.heading")}</h3>
      {info.state === "unavailable" && <p className="note">{t("pastWater.unavailable")}</p>}
      {info.state === "empty" && <p className="note">{t("pastWater.empty")}</p>}
      {info.state === "drawn" && (
        <>
          <label>
            <input
              type="checkbox"
              checked={shown}
              data-past-water-toggle
              onChange={(event) => {
                onShow(event.target.checked);
              }}
            />{" "}
            {t("pastWater.toggle", { count: formatNumber(pastWater?.points.length ?? 0) })}
          </label>
          {result && !result.ok && (
            <p className="error" role="alert">
              {lookup(`detailed.error.${result.failure}`, t("detailed.error.unexpected"))}
            </p>
          )}
          {pastWater && (
            <p className="note" data-past-water-words>
              {wordCounts(pastWater)
                .map(([word, count]) => `${word}: ${formatNumber(count)}`)
                .join(" · ")}
            </p>
          )}
        </>
      )}
      <p className="note">{t("pastWater.caveat")}</p>
      <p className="note">{t("pastWater.historical")}</p>
    </div>
  );
}

/** A tapped place named for water, with where its name came from. */
export function PastWaterPlaceView({ place, source }: { place: PastWaterPoint; source: PastWater }) {
  return (
    <li className="past-water-place" data-past-water-place={place.id}>
      <h3>{place.name}</h3>
      <dl>
        <dt>{t("pastWater.kind")}</dt>
        <dd>{place.kind || t("pastWater.unknown")}</dd>
        <dt>{t("pastWater.word")}</dt>
        <dd>{place.word}</dd>
        <dt>{t("pastWater.nameSource")}</dt>
        <dd>{place.name_source || t("pastWater.unknown")}</dd>
        <dt>{t("pastWater.recorded")}</dt>
        <dd>{place.recorded ? formatDate(place.recorded) : t("pastWater.unknown")}</dd>
      </dl>
      <p className="note">{t("pastWater.caveat")}</p>
      <p className="source">
        {t("pastWater.source", { attribution: source.attribution, date: formatDate(source.retrieved_at) })}
      </p>
    </li>
  );
}
