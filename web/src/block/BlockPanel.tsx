// Copyright (c) 2026 Almoon-D. All rights reserved.
// "Subsuelo en 3D": the block of ground under a finished detailed map (decision 0051), over
// the whole screen so a phone has room. It says first and always that it is an estimate;
// then the block (loaded on demand, 2D notice without WebGL2), what to look at (everything,
// the water or one material: decision 0075), what a tap picked, the cuts, the water table now
// or "if the trend continues", what the block lacks, the soil at the centre and the sources.
// How often the estimate is right is a texture (decision 0077); the section has the figures.
import { Suspense, lazy, useEffect, useMemo, useState } from "react";

import type { BlockResult, SubsurfaceBlock } from "../api.ts";
import { fetchBlock } from "../api.ts";
import { formatDate, formatNumber, lookup, t } from "../i18n/index.ts";
import { SoilProfileView } from "../parcel/SoilProfileView.tsx";
import { hasWebGl2 } from "../parcel/soil.ts";
import { groupName } from "../section/Composition.tsx";
import type { Cell, ColourBy, Cut, Focus, Material, When } from "./block.ts";
import {
  BOREHOLE_COLOUR,
  COLOURINGS,
  CONSTRUCTION_COLOURS,
  SCARCE_WATER_COLOUR,
  SURENESS,
  WATER_COLOUR,
  WELL_COLOUR,
  defaultExaggeration,
  fullCut,
  materials,
  pieces,
  visibleCells,
  waterCount,
  waterLevel,
} from "./block.ts";

const BlockView = lazy(() => import("./BlockView.tsx"));

const metres = (value: number, digits = 0) => `${formatNumber(value, digits)}\u00a0m`;

const nameOf = (block: SubsurfaceBlock, by: ColourBy, index: number): string =>
  by === "composition" ? groupName(block.composition, index) : (block.units[index]?.label ?? t("block.noUnit"));

const swatch = (colour: string) => <span className="swatch" style={{ background: colour }} aria-hidden="true" />;

/** What the textures mean, in one line over the drawing. */
function SurenessLegend() {
  return (
    <ul className="block-sureness" aria-label={t("block.surenessHeading")}>
      {SURENESS.map((sureness) => (
        <li key={sureness}>
          <span className="swatch hatch" data-sureness={sureness} aria-hidden="true" />
          {t(`block.sureness.${sureness}`)}
        </li>
      ))}
    </ul>
  );
}

/** What to look at: everything, the water, or one of the block's materials. */
function FocusPicker({ block, found, colourBy, focus, onFocus }: { block: SubsurfaceBlock; found: Material[]; colourBy: ColourBy; focus: Focus; onFocus: (focus: Focus) => void }) {
  const option = (value: Focus, label: string, colour: string | null) => (
    <button
      key={value}
      type="button"
      className="block-focus"
      aria-pressed={focus === value}
      data-focus={value}
      onClick={() => {
        onFocus(value);
      }}
    >
      {colour !== null && swatch(colour)}
      {label}
    </button>
  );
  return (
    <div className="block-focuses" role="group" aria-label={t("block.focusHeading")}>
      {option("all", t("block.focusAll"), null)}
      {option("water", t("block.focusWater"), WATER_COLOUR)}
      {found.map((m) => option(m.index, nameOf(block, colourBy, m.index), m.colour))}
    </div>
  );
}

/** What the chosen thing is, in a line or two. */
function FocusNote({ block, found, cut, colourBy, focus, hideDoubtful, when }: { block: SubsurfaceBlock; found: Material[]; cut: Cut; colourBy: ColourBy; focus: Focus; hideDoubtful: boolean; when: When }) {
  const held = useMemo(
    () => new Set(focus === "water" ? pieces(block, visibleCells(block, cut), focus, colourBy, when, hideDoubtful).chosen.map((p) => p.colour) : []),
    [block, cut, colourBy, focus, hideDoubtful, when],
  );
  if (focus === "all") {
    return <p className="note">{t("block.focusHint")}</p>;
  }
  if (focus === "water") {
    if (waterCount(block, cut, when).drawn === 0) {
      return <p data-water="unknown">{t(when === 0 ? "block.focusWaterUnknown" : when === "drought" ? "block.noDrought" : "block.noTrend")}</p>;
    }
    if (held.size === 0) {
      return <p data-water="none">{t(hideDoubtful ? "block.focusWaterDoubtful" : "block.focusWaterNone")}</p>;
    }
    return (
      <div data-water="drawn">
        <ul className="legend block-legend">
          {held.has(WATER_COLOUR) && (
            <li>
              {swatch(WATER_COLOUR)} {t("block.waterUsual")}
            </li>
          )}
          {held.has(SCARCE_WATER_COLOUR) && (
            <li>
              {swatch(SCARCE_WATER_COLOUR)} {t("block.waterVariable")}
            </li>
          )}
        </ul>
        <p className="note">{t("block.focusWaterNote")}</p>
      </div>
    );
  }
  const material = found.find((m) => m.index === focus);
  const group = colourBy === "composition" ? block.composition.groups[focus] : undefined;
  return (
    material && (
      <p data-material={focus}>
        <strong>{nameOf(block, colourBy, focus)}</strong>
        {group && ` · ${t(`composition.water.${group.water}`)}`}
        <br />
        {t("block.focusRange", { from: metres(material.from), to: metres(material.to) })}
      </p>
    )
  );
}

function Picked({ block, cell, when, colourBy }: { block: SubsurfaceBlock; cell: Cell | null; when: When; colourBy: ColourBy }) {
  const column = cell && block.columns[cell.index];
  if (!cell || !column) {
    return <p className="note">{t("block.tapHint")}</p>;
  }
  const from = cell.k * block.row_m;
  const range = t("block.depthRange", { from: metres(from), to: metres(from + block.row_m) });
  const { composition } = block;
  const group = composition.groups[cell.group];
  const clear = cell.right >= composition.min_right;
  const water = waterLevel(column, when);
  const ground = column.ground_m;
  return (
    <div className="block-picked" data-block-picked={colourBy === "composition" ? "composition" : cell.unit === null ? "unknown" : "interpreted"}>
      {colourBy === "composition" ? (
        <p>
          <strong>{clear ? groupName(composition, cell.group) : t("composition.unclear")}</strong>
          {" · "}
          {range}
          {clear && group && ` · ${t(`composition.water.${group.water}`)}`}
          {!clear && (
            <>
              <br />
              {t("composition.unclearBetween", { first: groupName(composition, cell.group), second: groupName(composition, cell.second) })}
            </>
          )}
        </p>
      ) : cell.unit !== null ? (
        <p>
          <strong>{nameOf(block, colourBy, cell.unit)}</strong>
          {" · "}
          {range}
        </p>
      ) : (
        <p>
          <strong>{t("block.unknown")}</strong>
          {" · "}
          {range}
          {" · "}
          {from < column.reach_m ? t("block.unknownUnit") : t("block.unknownWhy", { reach: metres(column.reach_m) })}
        </p>
      )}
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
          {column.water.state === "unknown"
            ? lookup(`detailed.depthUnknown.${column.water.reason ?? ""}`, t("block.waterUnknown"))
            : t(when === "drought" ? "block.noDrought" : "block.noTrend")}
        </p>
      )}
    </div>
  );
}

/** What is not a material: the water's level, the wells, the constructions, the outline. */
function Legend({ block }: { block: SubsurfaceBlock }) {
  const kinds = (["building", "tank", "pond"] as const).filter((kind) => block.constructions.some((c) => c.kind === kind));
  return (
    <ul className="legend block-legend">
      <li>
        {swatch(WATER_COLOUR)} {t("block.waterLegend")}
      </li>
      {block.boreholes.length > 0 && (
        <li>
          {swatch(BOREHOLE_COLOUR)} {t("block.boreholeLegend")}
        </li>
      )}
      {block.wells.length > 0 && (
        <li>
          {swatch(WELL_COLOUR)} {t("block.wellLegend")}
        </li>
      )}
      {kinds.map((kind) => (
        <li key={kind}>
          {swatch(CONSTRUCTION_COLOURS[kind])} {t(`block.construction.${kind}`)}
        </li>
      ))}
      <li>
        {swatch("#e53935")} {t("block.outlineLegend")}
      </li>
      {kinds.length > 0 && <li className="note">{t("block.constructionNote")}</li>}
    </ul>
  );
}

function Controls(props: {
  block: SubsurfaceBlock;
  cut: Cut;
  onCut: (cut: Cut) => void;
  focus: Focus;
  colourBy: ColourBy;
  onColourBy: (by: ColourBy) => void;
  exaggeration: number;
  onExaggeration: (value: number) => void;
  when: When;
  onWhen: (value: When) => void;
  showWater: boolean;
  onShowWater: (value: boolean) => void;
  showWells: boolean;
  onShowWells: (value: boolean) => void;
  showConstructions: boolean;
  onShowConstructions: (value: boolean) => void;
}) {
  const { block, cut, onCut, focus } = props;
  const count = waterCount(block, cut, props.when);
  const wells = block.boreholes.length + block.wells.length;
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
      {(focus === "all" || focus === "water") && (
        <fieldset>
          <legend>{t("block.waterHeading")}</legend>
          {focus === "all" && (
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
          )}
          {([0, "drought", ...block.horizons_years] as const).map((when) => (
            <label key={when}>
              <input
                type="radio"
                name="block-years"
                checked={props.when === when}
                disabled={focus === "all" && !props.showWater}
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
      )}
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
      {wells > 0 && (
        <label>
          <input
            type="checkbox"
            checked={props.showWells}
            onChange={(e) => {
              props.onShowWells(e.target.checked);
            }}
          />
          {t("block.showWells", { count: wells })}
        </label>
      )}
      {block.constructions.length > 0 && (
        <label>
          <input
            type="checkbox"
            checked={props.showConstructions}
            onChange={(e) => {
              props.onShowConstructions(e.target.checked);
            }}
          />
          {t("block.showConstructions", { count: block.constructions.length })}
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
  const [showWells, setShowWells] = useState(true);
  const [showConstructions, setShowConstructions] = useState(true);
  const [focus, setFocus] = useState<Focus>("all");
  const [hideDoubtful, setHideDoubtful] = useState(false);
  // The geological map's units are no such estimate: only the water drawn among them is.
  const estimated = colourBy === "composition" || focus === "water";
  const found = useMemo(() => materials(block, colourBy), [block, colourBy]);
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
              focus={focus}
              hideDoubtful={hideDoubtful}
              exaggeration={exaggeration}
              when={when}
              showWater={showWater}
              showWells={showWells}
              showConstructions={showConstructions}
              onPick={setPicked}
            />
          </Suspense>
        ) : (
          <p className="note" data-block-view="unavailable">
            {t("block.noWebGl")}
          </p>
        )}
        {webGl && estimated && <SurenessLegend />}
        <p className="block-hint">{t("block.gesture")}</p>
      </div>
      <div className="block-side">
        <h3>{t("block.focusHeading")}</h3>
        <FocusPicker block={block} found={found} colourBy={colourBy} focus={focus} onFocus={setFocus} />
        <FocusNote block={block} found={found} cut={cut} colourBy={colourBy} focus={focus} hideDoubtful={hideDoubtful} when={when} />
        {estimated && (
          <div className="block-controls">
            <label>
              <input
                type="checkbox"
                checked={hideDoubtful}
                onChange={(e) => {
                  setHideDoubtful(e.target.checked);
                }}
              />
              {t("block.hideDoubtful")}
            </label>
            <p className="note">
              {t("block.surenessNote", { sure: formatNumber(block.composition.sure_right * 100, 0), least: formatNumber(block.composition.min_right * 100, 0) })}
            </p>
          </div>
        )}
        <Picked block={block} cell={picked} when={when} colourBy={colourBy} />
        <Controls
          block={block}
          cut={cut}
          onCut={setCut}
          focus={focus}
          colourBy={colourBy}
          onColourBy={(by) => {
            setColourBy(by);
            // A material's number means another one in the other list; the water stays.
            setFocus(focus === "water" ? focus : "all");
          }}
          exaggeration={exaggeration}
          onExaggeration={setExaggeration}
          when={when}
          onWhen={setWhen}
          showWater={showWater}
          onShowWater={setShowWater}
          showWells={showWells}
          onShowWells={setShowWells}
          showConstructions={showConstructions}
          onShowConstructions={setShowConstructions}
        />
        <Legend block={block} />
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
