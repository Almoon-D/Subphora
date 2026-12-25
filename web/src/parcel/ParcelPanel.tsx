// Copyright (c) 2026 Almoon-D. All rights reserved.
// The parts of an area's detailed map: its mean index and confidence and how well the model
// did against wells there, its layers with their legends, its ranked candidate spots, each
// with its explanation, legal status, depth to water and drilling cost (or why they are
// unknown); and the downloads of its PDF report and export pack.
import { useState } from "react";

import { packPath, reportPath } from "../api.ts";
import type {
  AreaAnalysis,
  AreaComparison,
  Candidate,
  DrillingCost,
  LegendClass,
  ParcelAnswer,
  ParcelLayer,
  PastWaterResult,
} from "../api.ts";
import { formatArea, formatDate, formatNumber, lookup, t } from "../i18n/index.ts";
import {
  ConfidenceBreakdown,
  EstimateSources,
  Inputs,
  Missing,
  ScoreWithConfidence,
  ValidationNote,
} from "../map/Explanation.tsx";
import { legendText, percent } from "../map/national.ts";
import { isBlocked } from "../legal/legal.ts";
import { LegalStatusView } from "../legal/LegalPanel.tsx";
import { Depth } from "./Depth.tsx";
import { Drought } from "./Drought.tsx";
import { PastWaterSection } from "./PastWater.tsx";
import { Scenario } from "./Scenario.tsx";
import { FixedScale } from "./Views.tsx";
import { SpotZone, ZonesKey } from "./Zones.tsx";

/** The area's mean index with its mean confidence, or why it has none. */
export function MeanScore({ analysis }: { analysis: AreaAnalysis }) {
  const { summary } = analysis;
  if (summary.mean_index === null || summary.mean_confidence === null) {
    return <p className="note">{t("detailed.noScore")}</p>;
  }
  return <ScoreWithConfidence estimate={{ score: summary.mean_index, confidence: summary.mean_confidence }} />;
}

function Summary({ analysis }: { analysis: AreaAnalysis }) {
  const { summary } = analysis;
  const partial = summary.contributions.filter((c) => c.present_share < 1);
  const attribution = [...new Set(Object.values(analysis.sources).map((s) => s.attribution))].join("; ");
  return (
    <>
      <h3>{t("detailed.summaryHeading")}</h3>
      <MeanScore analysis={analysis} />
      <p className="note">{t("national.kindNote")}</p>
      <p className="note">
        {t("detailed.cells", {
          cells: formatNumber(summary.cells),
          cell: analysis.cell_m,
          area: formatArea(analysis.area_m2),
        })}
      </p>
      {summary.missing.length > 0 && (
        <ul className="missing">
          {summary.missing.map((m) => (
            <li key={m.criterion} data-missing={m.reason}>
              {t(`explain.missing.${m.reason}`, {
                title: lookup(`criterion.${m.criterion}`, m.criterion),
                weight: percent(m.weight),
              })}
            </li>
          ))}
        </ul>
      )}
      {partial.length > 0 && (
        <ul className="missing">
          {partial.map((c) => (
            <li key={c.criterion} data-partial={c.criterion}>
              {t("detailed.partial", {
                title: lookup(`criterion.${c.criterion}`, c.criterion),
                // Rounded down, so a share short of all never reads "100 %".
                share: `${formatNumber(Math.floor(c.present_share * 100))}\u00a0%`,
              })}
            </li>
          ))}
        </ul>
      )}
      <h4>{t("detailed.validationHeading")}</h4>
      {summary.validation.map((v) => (
        <ValidationNote key={v.domain} validation={v} />
      ))}
      <p className="note">{lookup(`detailed.terrain.${analysis.terrain_model}`, analysis.terrain_model)}</p>
      <p className="note source">{t("national.source", { attribution })}</p>
    </>
  );
}

function Layers({
  layers,
  layer,
  analysis,
  onLayer,
}: {
  layers: ParcelLayer[];
  layer: string | null;
  analysis: AreaAnalysis;
  onLayer: (id: string | null) => void;
}) {
  const shown = layers.find((l) => l.id === layer);
  const comparison = analysis.comparison ?? null;
  return (
    <fieldset className="parcel-layers">
      <legend>{t("detailed.layersHeading")}</legend>
      {[...layers.map((l) => l.id), null].map((id) => (
        <label key={id ?? "none"} className="toggle" data-parcel-layer={id ?? "none"}>
          <input
            type="radio"
            name="parcel-layer"
            checked={layer === id}
            onChange={() => {
              onLayer(id);
            }}
          />
          {id === null ? t("detailed.noLayer") : lookup(`layer.${id}`, id)}
        </label>
      ))}
      {shown && (
        <div className="national-legend" data-legend={`parcel-${shown.id}`}>
          <p className="note">{lookup(`national.unit.${shown.unit}`, shown.unit)}</p>
          {shown.unit === "zone" ? (
            comparison && <ZonesKey comparison={comparison} legend={shown.legend} />
          ) : shown.stops?.length ? (
            <FixedScale layer={shown} analysis={analysis} />
          ) : (
            <ul>
              {shown.legend.map((item) => (
                <li key={item.colour}>
                  <span className="swatch" style={{ background: item.colour }} aria-hidden="true" />
                  {legendText(item, shown.unit)}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </fieldset>
  );
}

export const euros = (value: string) => formatNumber(Number(value), 0);

function Cost({ cost }: { cost: DrillingCost }) {
  return (
    <div className="cost" data-cost-low={cost.low} data-cost-high={cost.high}>
      <p>{t("detailed.cost", { low: euros(cost.low), high: euros(cost.high) })}</p>
      <p className="note">
        {t("detailed.costDetail", {
          drilledLow: euros(cost.drilled_low_m),
          drilledHigh: euros(cost.drilled_high_m),
          perLow: euros(cost.per_metre_low),
          perHigh: euros(cost.per_metre_high),
          fixedLow: euros(cost.fixed_low),
          fixedHigh: euros(cost.fixed_high),
          date: formatDate(cost.priced_on),
          source: cost.source,
        })}
      </p>
    </div>
  );
}

function CandidateItem({
  candidate,
  comparison,
  legend,
  onGo,
}: {
  candidate: Candidate;
  comparison: AreaComparison | null;
  legend: LegendClass[];
  onGo: (candidate: Candidate) => void;
}) {
  const { local, estimate, legal } = candidate;
  return (
    <li className="candidate" data-rank={candidate.rank} data-blocked={isBlocked(legal) || undefined}>
      <h4>
        {t("detailed.candidate", { rank: candidate.rank })}
        {isBlocked(legal) && <span className="blocked"> · {t("detailed.blocked")}</span>}
      </h4>
      {candidate.spot && comparison && (
        <SpotZone spot={candidate.spot} comparison={comparison} legend={legend} />
      )}
      <ScoreWithConfidence estimate={estimate} />
      <p className="note">
        {t("detailed.candidatePosition", {
          crs: local.crs,
          x: formatNumber(local.x),
          y: formatNumber(local.y),
          lat: formatNumber(candidate.latitude, 5),
          lon: formatNumber(candidate.longitude, 5),
        })}
      </p>
      <p>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            onGo(candidate);
          }}
        >
          {t("spot.go")}
        </button>
      </p>
      <LegalStatusView status={legal} />
      <Depth depth={candidate.depth} />
      {candidate.drought && <Drought outlook={candidate.drought} />}
      <Scenario scenario={candidate.scenario} />
      {candidate.cost && <Cost cost={candidate.cost} />}
      <details>
        <summary>{t("detailed.why")}</summary>
        <Inputs estimate={estimate} />
        <Missing estimate={estimate} />
        <ConfidenceBreakdown confidence={estimate.confidence} />
        <ValidationNote validation={estimate.validation} />
        <EstimateSources estimate={estimate} />
      </details>
    </li>
  );
}

export function Candidates({
  analysis,
  legend,
  onGo,
}: {
  analysis: AreaAnalysis;
  legend: LegendClass[];
  /** Walk to a candidate, guided by field mode. */
  onGo: (candidate: Candidate) => void;
}) {
  const zoned = Boolean(analysis.comparison?.zones.length);
  return (
    <>
      <h3>{t("detailed.candidatesHeading")}</h3>
      {analysis.no_candidates ? (
        <p className="note" data-no-candidates={analysis.no_candidates}>
          {t(`detailed.noCandidates.${analysis.no_candidates}`)}
        </p>
      ) : (
        <>
          <p className="note">{t(zoned ? "detailed.candidatesHintZones" : "detailed.candidatesHint")}</p>
          {analysis.tie && (
            <p className="note" data-tie={analysis.tie.candidates}>
              {t(zoned ? "detailed.tieZone" : "detailed.tie", {
                last: analysis.tie.candidates,
                area: formatNumber(analysis.tie.area_m2 / 10_000, 1),
              })}
            </p>
          )}
          <ol className="candidates">
            {analysis.candidates.map((c) => (
              <CandidateItem
                key={c.rank}
                candidate={c}
                comparison={analysis.comparison ?? null}
                legend={legend}
                onGo={onGo}
              />
            ))}
          </ol>
        </>
      )}
    </>
  );
}

/** The area's PDF report and export pack, saved by the browser; field photos and voice
 * memos, and the owner's wells (private), go in the pack only when ticked. */
function Downloads({ analysis }: { analysis: AreaAnalysis }) {
  const [media, setMedia] = useState(false);
  const [wells, setWells] = useState(false);
  return (
    <div className="downloads" data-downloads={analysis.id}>
      <h3>{t("report.download.heading")}</h3>
      <p className="note">{t("report.download.hint")}</p>
      <p>
        <a className="button" href={reportPath(analysis.id)} download data-download="report">
          {t("report.download.pdf")}
        </a>
      </p>
      <label>
        <input
          type="checkbox"
          checked={media}
          onChange={(event) => {
            setMedia(event.target.checked);
          }}
        />{" "}
        {t("report.download.media")}
      </label>
      <label>
        <input
          type="checkbox"
          checked={wells}
          data-pack-wells
          onChange={(event) => {
            setWells(event.target.checked);
          }}
        />{" "}
        {t("report.download.wells")}
      </label>
      <p>
        <a className="button" href={packPath(analysis.id, media, wells)} download data-download="pack">
          {t("report.download.pack")}
        </a>
      </p>
    </div>
  );
}

/** What stands behind the answer: the mean index and its inputs, the layers, the places
 * named for water, and the downloads. */
export function AreaData({
  answer,
  layer,
  onLayer,
  pastWater,
  pastWaterShown,
  onPastWater,
}: {
  answer: ParcelAnswer;
  layer: string | null;
  onLayer: (id: string | null) => void;
  /** The places named for water, once read, and whether they are drawn. */
  pastWater: PastWaterResult | null;
  pastWaterShown: boolean;
  onPastWater: (shown: boolean) => void;
}) {
  const { analysis } = answer.job;
  if (!analysis) {
    return null;
  }
  return (
    <>
      <Downloads analysis={analysis} />
      <Layers
        layers={answer.layers}
        layer={layer}
        analysis={analysis}
        onLayer={onLayer}
      />
      {answer.past_water && (
        <PastWaterSection info={answer.past_water} result={pastWater} shown={pastWaterShown} onShow={onPastWater} />
      )}
      <Summary analysis={analysis} />
      <p className="note">{t("detailed.built", { date: formatDate(analysis.built_at) })}</p>
    </>
  );
}
