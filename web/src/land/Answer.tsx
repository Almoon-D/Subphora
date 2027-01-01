// Copyright (c) 2026 Almoon-D. All rights reserved.
// The answer about the land, first and in plain words: where in it to look first and why, or
// that nothing tells its spots apart (then its index, always with its confidence); its first
// spot with the depth of the water drawn to scale, the cost and the permits; the rain that
// soaks down under the land in a year; and the same of a spot that was tapped.
import type {
  AreaAnalysis,
  Candidate,
  DepthEstimate,
  LegendClass,
  ParcelExplainResult,
  ParcelLayer,
} from "../api.ts";
import { formatNumber, lookup, t } from "../i18n/index.ts";
import { LegalChip } from "../legal/LegalPanel.tsx";
import { ScoreWithConfidence } from "../map/Explanation.tsx";
import { Drought } from "../parcel/Drought.tsx";
import { euros, MeanScore } from "../parcel/ParcelPanel.tsx";
import { Recharge } from "../parcel/Recharge.tsx";
import { WellGauge } from "../parcel/WellGauge.tsx";
import { KnownWaterKey, ScaleMeaning, SpotChance } from "../parcel/Views.tsx";
import { SpotZone, ZonesBrief, ZonesKey } from "../parcel/Zones.tsx";
import { Icon } from "../ui/Icon.tsx";

const metres = (value: number) => formatNumber(value, 0);

/** How deep the water is, with its range drawn to scale, and what drilling to it costs. */
function WaterFacts({ depth, cost }: { depth: DepthEstimate; cost: Candidate["cost"] }) {
  if (depth.state === "unknown" || depth.depth_m === null) {
    return (
      <p className="note depth-unknown">
        {lookup(`detailed.depthUnknown.${depth.reason ?? ""}`, t("next.depthUnknown"))}
      </p>
    );
  }
  const low = depth.low_m ?? depth.depth_m;
  const high = depth.high_m ?? depth.depth_m;
  // Levels of long ago: said with the figure, not only in the details.
  const old = depth.old_wells;
  return (
    <div className="water-facts">
      <WellGauge depth={depth.depth_m} low={low} high={high} />
      <dl>
        <div>
          <dt>{t("spot.depth")}</dt>
          <dd>{t("spot.depthValue", { depth: metres(depth.depth_m) })}</dd>
          <dd className="note">{t("spot.depthRange", { low: metres(low), high: metres(high) })}</dd>
          {old && (
            <dd className="note old-wells">
              {t("spot.oldWells", { count: old.wells, first: String(old.first_year), last: String(old.last_year) })}
            </dd>
          )}
        </div>
        {cost && (
          <div>
            <dt>{t("spot.cost")}</dt>
            <dd>{t("spot.costValue", { low: euros(cost.low), high: euros(cost.high) })}</dd>
          </div>
        )}
        {depth.karst && <div className="note">{t("spot.karst")}</div>}
      </dl>
    </div>
  );
}

/** What the colours on the map mean: the zones' key, or the index's scale from worst to
 * best; other layers keep their legend among the data. */
function Colours({ layer, analysis }: { layer: ParcelLayer | null; analysis: AreaAnalysis }) {
  if (layer?.unit === "zone") {
    return analysis.comparison && <ZonesKey comparison={analysis.comparison} legend={layer.legend} />;
  }
  if (layer?.stops?.length) {
    return <ScaleMeaning layer={layer} analysis={analysis} />;
  }
  if (layer?.unit !== "index") {
    return null;
  }
  return (
    <p className="colours note">
      {t("next.worst")}
      <span className="ramp" aria-hidden="true">
        {layer.legend.map((item) => (
          <span key={item.colour} style={{ background: item.colour }} />
        ))}
      </span>
      {t("next.best")}
    </p>
  );
}

/** The land's answer, and its first spot. */
export function AreaAnswer({
  analysis,
  legend,
  layer,
  onGo,
}: {
  analysis: AreaAnalysis;
  legend: LegendClass[];
  layer: ParcelLayer | null;
  onGo: (candidate: Candidate) => void;
}) {
  const { comparison } = analysis;
  const first = analysis.candidates[0];
  return (
    <div className="answer">
      {comparison && <ZonesBrief comparison={comparison} legend={legend} />}
      {!comparison?.zones.length && <MeanScore analysis={analysis} />}
      <Colours layer={layer} analysis={analysis} />
      <p className="note">{t(comparison ? "next.tapSpots" : "next.tapColours")}</p>
      {first && (
        <section className="first-spot" aria-labelledby="first-spot-heading">
          <h3 id="first-spot-heading">
            <span className="spot-number">{first.rank}</span>
            {t(comparison && comparison.zones.length === 0 ? "spot.any" : "spot.first")}
          </h3>
          <WaterFacts depth={first.depth} cost={first.cost} />
          {first.drought && <Drought outlook={first.drought} />}
          <LegalChip status={first.legal} />
          <button
            type="button"
            onClick={() => {
              onGo(first);
            }}
          >
            <Icon name="boot" />
            {t("spot.go")}
          </button>
        </section>
      )}
      {analysis.recharge && <Recharge recharge={analysis.recharge} areaM2={analysis.area_m2} />}
      {analysis.known_water && <KnownWaterKey known={analysis.known_water} />}
    </div>
  );
}

/** What the map says at the tap: its zone where the area has zones, else its index. */
export function SpotAnswer({
  explained,
  analysis,
  legend,
  layer,
  onBack,
}: {
  /** Null while it is read. */
  explained: ParcelExplainResult | null;
  analysis: AreaAnalysis | null;
  legend: LegendClass[];
  layer: ParcelLayer | null;
  onBack: () => void;
}) {
  const comparison = analysis?.comparison ?? null;
  return (
    <div className="answer spot-answer">
      <button type="button" className="quiet" onClick={onBack}>
        <Icon name="back" />
        {t("spot.back")}
      </button>
      {explained === null && <p aria-busy="true">{t("info.loading")}</p>}
      {explained?.ok === false && <p className="note">{t("next.noAnswer")}</p>}
      {explained?.ok && (
        <>
          {explained.explanation.spot && explained.explanation.spot.zones > 0 && comparison ? (
            <SpotZone spot={explained.explanation.spot} comparison={comparison} legend={legend} />
          ) : (
            <ScoreWithConfidence estimate={explained.explanation.estimate} />
          )}
          {layer?.unit === "chance" && explained.explanation.chance ? (
            <SpotChance chance={explained.explanation.chance} />
          ) : (
            analysis && <Colours layer={layer} analysis={analysis} />
          )}
          {explained.explanation.depth && <WaterFacts depth={explained.explanation.depth.public} cost={null} />}
          {explained.explanation.depth?.drought && <Drought outlook={explained.explanation.depth.drought} />}
        </>
      )}
    </div>
  );
}
