// Copyright (c) 2026 Almoon-D. All rights reserved.
// The bar under the map: what to do next, with its button, and once the detailed map is
// drawn its answer in a few lines: where in the area to look first and why, or that nothing
// tells its spots apart (then its index, always with its confidence), and its colours. Once
// a place is chosen, also what lies under it, and with the detailed map the 3D block.
import type {
  AreaAnalysis,
  DepthEstimate,
  LegendClass,
  ParcelExplainResult,
  ParcelExplanation,
  ParcelLayer,
} from "../api.ts";
import { formatNumber, t } from "../i18n/index.ts";
import { MeanScore } from "../parcel/ParcelPanel.tsx";
import { SpotZone, ZonesBrief } from "../parcel/Zones.tsx";
import { ScoreWithConfidence } from "./Explanation.tsx";
import type { NextStep } from "./next.ts";

function ShortDepth({ depth }: { depth: DepthEstimate }) {
  if (depth.state === "unknown" || depth.depth_m === null) {
    return <p className="note">{t("next.depthUnknown")}</p>;
  }
  return (
    <p>
      {t("detailed.depth", {
        depth: formatNumber(depth.depth_m, 0),
        low: formatNumber(depth.low_m ?? depth.depth_m, 0),
        high: formatNumber(depth.high_m ?? depth.depth_m, 0),
      })}
    </p>
  );
}

/** The zones' or the index's colours from worst to best; other layers keep their legend in
 * the panel. */
function Colours({ layer }: { layer: ParcelLayer | null }) {
  if (layer?.unit !== "index" && layer?.unit !== "zone") {
    return null;
  }
  return (
    <p className="next-colours note">
      {t(layer.unit === "zone" ? "next.last" : "next.worst")}
      {layer.legend.map((item) => (
        <span key={item.colour} className="swatch" style={{ background: item.colour }} aria-hidden="true" />
      ))}
      {t(layer.unit === "zone" ? "next.first" : "next.best")}
    </p>
  );
}

/** What the map says at the tap: its zone where the area has zones, else its index. */
function Tapped({ explanation, analysis, legend }: { explanation: ParcelExplanation; analysis: AreaAnalysis | null; legend: LegendClass[] }) {
  const water = analysis?.comparison?.water;
  return (
    <>
      {explanation.spot && explanation.spot.zones > 0 && water ? (
        <SpotZone spot={explanation.spot} water={water} legend={legend} />
      ) : (
        <ScoreWithConfidence estimate={explanation.estimate} />
      )}
      {explanation.depth && <ShortDepth depth={explanation.depth.public} />}
    </>
  );
}

/** The area's answer: its zones, or that it has none beside its mean index. */
function Whole({ analysis, legend }: { analysis: AreaAnalysis; legend: LegendClass[] }) {
  const { comparison } = analysis;
  return (
    <>
      {comparison && <ZonesBrief comparison={comparison} legend={legend} />}
      {!comparison?.zones.length && <MeanScore analysis={analysis} />}
      <p className="note">{t(comparison ? "next.tapSpots" : "next.tapColours")}</p>
    </>
  );
}

interface Props {
  next: NextStep;
  analysis: AreaAnalysis | null;
  layer: ParcelLayer | null;
  /** The colours of the area's zones. */
  zones: LegendClass[];
  /** What the detailed map says at the last tap; null while it is read. */
  explained: ParcelExplainResult | null;
  busy: boolean;
  onOffer: (longitude: number, latitude: number) => void;
  onStart: () => void;
  /** Bring into view, in the panel, the map's results or what the tap found. */
  onDetails: (what: "parcel" | "tap") => void;
  /** The section under the chosen place; null while no place is chosen. */
  onBelow: (() => void) | null;
  /** The 3D block; null until the detailed map is drawn. */
  onBlock: (() => void) | null;
}

function Content({ next, analysis, layer, zones, explained, busy, onOffer, onStart, onDetails }: Props) {
  switch (next.step) {
    case "approach":
    case "tap":
      return <p>{t(`next.${next.step}`)}</p>;
    case "offer":
      return (
        <button
          type="button"
          disabled={busy}
          onClick={() => {
            onOffer(next.spot.longitude, next.spot.latitude);
          }}
        >
          {t(busy ? "next.checking" : "next.offer")}
        </button>
      );
    case "start":
      return (
        <button type="button" onClick={onStart}>
          {t("next.start")}
        </button>
      );
    case "running":
      return <p aria-busy="true">{t("next.running")}</p>;
    case "failed":
    case "done": {
      const what = next.step === "done" && next.tapped ? "tap" : "parcel";
      return (
        <>
          <div className="next-result">
            {next.step === "failed" && <p className="error">{t("next.failed")}</p>}
            {next.step === "done" && next.tapped && explained?.ok && (
              <Tapped explanation={explained.explanation} analysis={analysis} legend={zones} />
            )}
            {next.step === "done" && next.tapped && explained === null && <p aria-busy="true">{t("info.loading")}</p>}
            {next.step === "done" && next.tapped && explained?.ok === false && <p className="note">{t("next.noAnswer")}</p>}
            {next.step === "done" && !next.tapped && analysis && <Whole analysis={analysis} legend={zones} />}
            {next.step === "done" && <Colours layer={layer} />}
          </div>
          <button
            type="button"
            className="secondary"
            onClick={() => {
              onDetails(what);
            }}
          >
            {t("next.details")}
          </button>
        </>
      );
    }
  }
}

export function NextStepBar(props: Props) {
  return (
    <section className="next-step" aria-label={t("next.heading")} aria-live="polite" data-next={props.next.step}>
      <Content {...props} />
      {props.onBelow && (
        <button type="button" className="secondary" disabled={props.busy} onClick={props.onBelow}>
          {t("next.below")}
        </button>
      )}
      {props.onBlock && (
        <button type="button" className="secondary" onClick={props.onBlock}>
          {t("next.block")}
        </button>
      )}
    </section>
  );
}
