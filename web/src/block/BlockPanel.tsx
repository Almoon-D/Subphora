// Copyright (c) 2026 Almoon-D. All rights reserved.
// "Subsuelo en 3D": the block of ground under a finished detailed map (decision 0051), over
// the whole screen so a phone has room. It says first and always that it is an
// interpretation; then the block (loaded on demand, 2D notice without WebGL2), the cuts,
// the colouring, the water table now or "if the trend continues", what a tap picked, the
// legend, what the block lacks, the soil at the centre and the sources.
import { Suspense, lazy, useEffect, useMemo, useState } from "react";

import type { BlockResult, SubsurfaceBlock } from "../api.ts";
import { fetchBlock } from "../api.ts";
import { formatDate, formatNumber, lookup, t } from "../i18n/index.ts";
import { SoilProfileView } from "../parcel/SoilProfileView.tsx";
import { hasWebGl2 } from "../parcel/soil.ts";
import { CompositionLegend, Foundation, groupName } from "../section/Composition.tsx";
import { outOfTen } from "../section/composition.ts";
import type { Cell, ColourBy, Cut, When } from "./block.ts";
import { COLOURINGS, CONFIDENCE_COLOURS, UNKNOWN_COLOUR, WATER_COLOUR, defaultExaggeration, describe, fullCut, legend, waterCount, waterLevel } from "./block.ts";

const BlockView = lazy(() => import("./BlockView.tsx"));

const metres = (value: number, digits = 0) => `${formatNumber(value, digits)}\u00a0m`;

/** The most probable composition of a tapped cell, and how often such an estimate is right. */
function Probable({ block, cell, from, to }: { block: SubsurfaceBlock; cell: Cell; from: number; to: number }) {
  const { composition } = block;
  const names = { first: groupName(composition, cell.group), second: groupName(composition, cell.second) };
  const group = composition.groups[cell.group];
  const clear = cell.right >= composition.min_right;
  return (
    <p>
      <strong>{clear ? names.first : t("composition.unclear")}</strong>
      {" · "}
      {t("block.depthRange", { from: metres(from), to: metres(to) })}
      {clear && group && ` · ${t(`composition.water.${group.water}`)}`}
      <br />
      {t("composition.right", { count: outOfTen(cell.right) })}{" "}
      {clear ? t("composition.else", { second: names.second }) : t("composition.unclearBetween", names)}
    </p>
  );
}

function Picked({ block, cell, when, colourBy }: { block: SubsurfaceBlock; cell: Cell | null; when: When; colourBy: ColourBy }) {
  if (cell === null) {
    return <p className="note">{t("block.tapHint")}</p>;
  }
  const found = describe(block, cell);
  if (found === null) {
    return null;
  }
  const water = waterLevel(found.column, when);
  const ground = found.column.ground_m;
  return (
    <div className="block-picked" data-block-picked={colourBy === "composition" ? "composition" : found.kind}>
      {colourBy === "composition" ? (
        <Probable block={block} cell={cell} from={found.from} to={found.to} />
      ) : found.kind === "interpreted" ? (
        <p>
          <strong>{found.unit ?? t("block.noUnit")}</strong>
          {" · "}
          {t("block.depthRange", { from: metres(found.from), to: metres(found.to) })}
          {" · "}
          {t("block.confidence", {
            value: formatNumber(found.confidence * 100, 0),
            label: t(`block.confidenceClass.${found.confidenceClass}`),
          })}
        </p>
      ) : (
        <p>
          <strong>{t("block.unknown")}</strong>
          {" · "}
          {t("block.depthRange", { from: metres(found.from), to: metres(found.to) })}
          {" · "}
          {found.from < found.reach ? t("block.unknownUnit") : t("block.unknownWhy", { reach: metres(found.reach) })}
        </p>
      )}
      {colourBy !== "composition" && <p className="note">
        {found.column.evidence === null || found.column.evidence_m === null
          ? t("block.noEvidence")
          : t("block.evidence", { kind: t(`block.evidenceKind.${found.column.evidence}`), distance: metres(found.column.evidence_m) })}
      </p>}
      {ground !== null && water !== null ? (
        <p>
          {t(when === 0 ? "block.waterNow" : when === "drought" ? "block.waterDrought" : "block.waterScenario", {
            depth: metres(Math.max(0, ground - water.elevation)),
            low: metres(Math.max(0, ground - water.high)),
            high: metres(Math.max(0, ground - water.low)),
            years: when,
          })}
        </p>
      ) : (
        <p className="note">
          {found.column.water.state === "unknown"
            ? lookup(`detailed.depthUnknown.${found.column.water.reason ?? ""}`, t("block.waterUnknown"))
            : t(when === "drought" ? "block.noDrought" : "block.noTrend")}
        </p>
      )}
    </div>
  );
}

function Legend({ block, colourBy }: { block: SubsurfaceBlock; colourBy: ColourBy }) {
  const swatch = (colour: string) => <span className="swatch" style={{ background: colour }} aria-hidden="true" />;
  return (
    <ul className="legend block-legend">
      {colourBy === "composition" && <CompositionLegend composition={block.composition} />}
      {colourBy === "unit" &&
        legend(block).map((u) => (
          <li key={u.index}>
            {swatch(u.colour)} {u.label ?? t("block.noUnit")}
          </li>
        ))}
      {colourBy === "confidence" &&
        (["high", "medium", "low"] as const).map((c) => (
          <li key={c}>
            {swatch(CONFIDENCE_COLOURS[c])} {t(`block.confidenceClass.${c}`)}
          </li>
        ))}
      {colourBy === "composition" ? (
        <li className="note">{t("composition.legendPale")}</li>
      ) : (
        <li>
          {swatch(UNKNOWN_COLOUR)} {t("block.unknown")}
        </li>
      )}
      <li>
        {swatch(WATER_COLOUR)} {t("block.waterLegend")}
      </li>
      {block.boreholes.length > 0 && (
        <li>
          {swatch("#222222")} {t("block.boreholeLegend")}
        </li>
      )}
      <li>
        {swatch("#e53935")} {t("block.outlineLegend")}
      </li>
    </ul>
  );
}

function Controls(props: {
  block: SubsurfaceBlock;
  cut: Cut;
  onCut: (cut: Cut) => void;
  colourBy: ColourBy;
  onColourBy: (by: ColourBy) => void;
  exaggeration: number;
  onExaggeration: (value: number) => void;
  when: When;
  onWhen: (value: When) => void;
  showWater: boolean;
  onShowWater: (value: boolean) => void;
  showBoreholes: boolean;
  onShowBoreholes: (value: boolean) => void;
}) {
  const { block, cut, onCut } = props;
  const count = waterCount(block, cut, props.when);
  return (
    <div className="block-controls">
      <label>
        {t("block.cutNorth")}
        <input
          type="range"
          min={0}
          max={block.rows_y - 1}
          value={cut.north}
          onChange={(e) => {
            onCut({ ...cut, north: Number(e.target.value) });
          }}
        />
      </label>
      <label>
        {t("block.cutEast")}
        <input
          type="range"
          min={0}
          max={block.columns_x - 1}
          value={cut.east}
          onChange={(e) => {
            onCut({ ...cut, east: Number(e.target.value) });
          }}
        />
      </label>
      <label>
        {t("block.depth", { depth: metres(cut.depth) })}
        <input
          type="range"
          min={block.row_m}
          max={block.depth_m}
          step={block.row_m}
          value={cut.depth}
          onChange={(e) => {
            onCut({ ...cut, depth: Number(e.target.value) });
          }}
        />
      </label>
      <label>
        {t("block.exaggeration", { value: props.exaggeration })}
        <input
          type="range"
          min={1}
          max={10}
          value={props.exaggeration}
          onChange={(e) => {
            props.onExaggeration(Number(e.target.value));
          }}
        />
      </label>
      <fieldset>
        <legend>{t("block.colourBy")}</legend>
        {COLOURINGS.map((by) => (
          <label key={by}>
            <input
              type="radio"
              name="block-colour"
              checked={props.colourBy === by}
              onChange={() => {
                props.onColourBy(by);
              }}
            />
            {t(`block.colour.${by}`)}
          </label>
        ))}
      </fieldset>
      <fieldset>
        <legend>{t("block.waterHeading")}</legend>
        <label>
          <input
            type="checkbox"
            checked={props.showWater}
            onChange={(e) => {
              props.onShowWater(e.target.checked);
            }}
          />
          {t("block.showWater")}
        </label>
        {([0, "drought", ...block.horizons_years] as const).map((when) => (
          <label key={when}>
            <input
              type="radio"
              name="block-years"
              checked={props.when === when}
              disabled={!props.showWater}
              onChange={() => {
                props.onWhen(when);
              }}
            />
            {when === 0 ? t("block.now") : when === "drought" ? t("block.inDrought") : t("block.inYears", { years: when })}
          </label>
        ))}
        <p className="note" data-block-water={count.drawn}>
          {props.when === 0 || props.when === "drought"
            ? t(props.when === 0 ? "block.waterCount" : "block.droughtNote", { drawn: count.drawn, columns: count.columns })
            : t("block.scenarioNote", {
                drawn: count.drawn,
                columns: count.columns,
                window: formatNumber(block.window_years, 0),
                interval: formatNumber(block.trend_interval * 100, 0),
              })}
        </p>
      </fieldset>
      <label>
        <input
          type="checkbox"
          checked={cut.insideOnly}
          onChange={(e) => {
            onCut({ ...cut, insideOnly: e.target.checked });
          }}
        />
        {t("block.insideOnly")}
      </label>
      {block.boreholes.length > 0 && (
        <label>
          <input
            type="checkbox"
            checked={props.showBoreholes}
            onChange={(e) => {
              props.onShowBoreholes(e.target.checked);
            }}
          />
          {t("block.showBoreholes", { count: block.boreholes.length })}
        </label>
      )}
    </div>
  );
}

function Loaded({ block }: { block: SubsurfaceBlock }) {
  const [cut, setCut] = useState<Cut>(() => fullCut(block));
  const [colourBy, setColourBy] = useState<ColourBy>("composition");
  const [exaggeration, setExaggeration] = useState(() => defaultExaggeration(block));
  const [when, setWhen] = useState<When>(0);
  const [showWater, setShowWater] = useState(true);
  const [showBoreholes, setShowBoreholes] = useState(true);
  const [picked, setPicked] = useState<Cell | null>(null);
  const webGl = useMemo(() => hasWebGl2(), []);
  const sources = Object.values(block.sources);
  return (
    <div className="block-body">
      <div className="block-stage">
        {webGl ? (
          <Suspense fallback={<p aria-busy="true">{t("block.loadingView")}</p>}>
            <BlockView
              block={block}
              cut={cut}
              colourBy={colourBy}
              exaggeration={exaggeration}
              when={when}
              showWater={showWater}
              showBoreholes={showBoreholes}
              onPick={setPicked}
            />
          </Suspense>
        ) : (
          <p className="note" data-block-view="unavailable">
            {t("block.noWebGl")}
          </p>
        )}
        <p className="block-hint">{t("block.gesture")}</p>
      </div>
      <div className="block-side">
        <Picked block={block} cell={picked} when={when} colourBy={colourBy} />
        <Controls
          block={block}
          cut={cut}
          onCut={setCut}
          colourBy={colourBy}
          onColourBy={setColourBy}
          exaggeration={exaggeration}
          onExaggeration={setExaggeration}
          when={when}
          onWhen={setWhen}
          showWater={showWater}
          onShowWater={setShowWater}
          showBoreholes={showBoreholes}
          onShowBoreholes={setShowBoreholes}
        />
        <Legend block={block} colourBy={colourBy} />
        {colourBy === "composition" && <Foundation composition={block.composition} />}
        <h3>{t("block.gapsHeading")}</h3>
        <ul className="block-gaps">
          {block.gaps.map((gap) => (
            <li key={gap}>{lookup(`block.gap.${gap}`, gap)}</li>
          ))}
          <li>{t("block.notInterpolated", { spacing: metres(block.spacing_m) })}</li>
        </ul>
        <details>
          <summary>{t("block.soilHeading")}</summary>
          {block.soil ? <SoilProfileView result={{ ok: true, profile: block.soil }} /> : <p className="note">{t("block.noSoil")}</p>}
        </details>
        <p className="note source">
          {t("block.sources", {
            sources: [...new Set(sources.map((s) => s.attribution))].join(" · "),
            date: formatDate(block.built_at),
          })}
        </p>
      </div>
    </div>
  );
}

export function BlockPanel({ areaId, onClose }: { areaId: string; onClose: () => void }) {
  const [result, setResult] = useState<BlockResult | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let alive = true;
    void fetchBlock(areaId).then((answer) => {
      if (alive) {
        setResult(answer);
      }
    });
    return () => {
      alive = false;
    };
  }, [areaId, attempt]);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
    };
  }, [onClose]);
  return (
    <div className="block-panel" role="dialog" aria-modal="true" aria-labelledby="block-heading" data-state={result === null ? "loading" : result.ok ? "loaded" : "failed"}>
      <header className="block-header">
        <h2 id="block-heading">{t("block.heading")}</h2>
        <button type="button" className="secondary" onClick={onClose}>
          {t("block.close")}
        </button>
      </header>
      <p className="block-warning" role="note">
        {t("block.interpretation")}
      </p>
      {result === null && <p aria-busy="true">{t("block.loading")}</p>}
      {result !== null && !result.ok && (
        <div className="block-failure">
          <p role="alert">{lookup(`block.error.${result.failure}`, lookup(`detailed.error.${result.failure}`, t("detailed.error.unexpected")))}</p>
          <button
            type="button"
            onClick={() => {
              setResult(null);
              setAttempt((n) => n + 1);
            }}
          >
            {t("block.retry")}
          </button>
        </div>
      )}
      {result?.ok && <Loaded block={result.block} />}
    </div>
  );
}
