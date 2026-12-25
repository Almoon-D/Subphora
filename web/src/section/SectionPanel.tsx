// Copyright (c) 2026 Almoon-D. All rights reserved.
// The cross-section under a line: while it is asked, why it failed, or the section itself,
// in one of two views. "The most probable" (decision 0061) colours every row by the group
// of materials most probably there, paler where the estimate is right less often and
// hatched where it is no answer, and lists what a borehole at the marked column would
// cross. "Only what is known" is the interpretation of the map and the measured dips, its
// cells coloured by unit and faded by confidence, "unknown" hatched below. Both draw the
// ground, faults, boreholes and water table, with the vertical exaggeration, a legend, the
// view's label always shown, and what a tap on any part of it means. A line through a
// tapped point can be turned and lengthened.
import { type MouseEvent, type ReactNode, useCallback, useState } from "react";

import type { CrossSection, MapConfig, SectionCell, SectionColumn, SectionFailure } from "../api.ts";
import { formatDate, formatNumber, t } from "../i18n/index.ts";
import { compass, faded, groupColour, stretchesOf, type Through } from "./composition.ts";
import { CompositionLegend, DrilledHere, Foundation, groupName, PatternDefs, patternFill, RealLog } from "./Composition.tsx";
import {
  contactLine,
  droughtStretches,
  exaggeration,
  type Frame,
  frameOf,
  type Picked,
  pick,
  unitColour,
  verticalRange,
  waterBelow,
  waterTableStretches,
  withinReach,
} from "./section.ts";

export type SectionView =
  | { state: "asking" }
  | { state: "done"; section: CrossSection }
  | { state: "failed"; failure: SectionFailure };

type Mode = "probable" | "known";

// How near, in pixels, a tap must be to a mark to pick it rather than the cell under it.
const PICK_PX = 6;
const WATER = "#1f6fd1";
/** Dotted, and darker than the level it falls from. */
const DROUGHT = "#0b2f6b";
const FAULT = "#c0392b";

function percent(value: number): string {
  return `${formatNumber(value * 100, 0)} %`;
}

function metres(value: number): string {
  return `${formatNumber(value, 0)} m`;
}

function unitName(section: CrossSection, index: number | null): string {
  const unit = index === null ? undefined : section.units[index];
  return unit?.label ?? t("section.noUnit");
}

function CellExplanation({ section, column, cell }: { section: CrossSection; column: SectionColumn; cell: SectionCell }) {
  const depth = t("section.depthRange", { top: metres(cell.top_m), bottom: metres(cell.top_m + section.row_m) });
  if (cell.state === "unknown" || cell.confidence === null || cell.depth_factor === null) {
    return (
      <>
        <p>
          <strong>{t("section.unknown")}</strong> · {depth}
        </p>
        <p className="note">
          {column.ground_m === null
            ? t("section.unknownNoGround")
            : cell.top_m < column.reach_m
              ? t("section.unknownUnit")
              : t("section.unknownBelow", { reach: metres(column.reach_m) })}
        </p>
      </>
    );
  }
  const product = cell.depth_factor * column.fault_factor;
  const base = product > 0 ? cell.confidence / product : null;
  return (
    <>
      <p>
        <strong>{unitName(section, cell.unit)}</strong> · {depth}
      </p>
      <p>
        {t("section.confidence", {
          value: percent(cell.confidence),
          label: t(`explain.confidence.${cell.label ?? "low"}`),
        })}
      </p>
      <ul className="section-parts">
        <li>
          {column.evidence === null || column.evidence_m === null
            ? t("section.noEvidence")
            : t("section.evidence", {
                kind: t(`section.evidence.${column.evidence}`),
                distance: metres(column.evidence_m),
                factor: formatNumber(column.evidence_factor, 2),
              })}
        </li>
        {base !== null && <li>{t("section.mapAndEvidence", { value: percent(base) })}</li>}
        <li>{t("section.depthFactor", { factor: formatNumber(cell.depth_factor, 2) })}</li>
        {column.fault_factor < 1 && <li>{t("section.faultFactor", { factor: formatNumber(column.fault_factor, 2) })}</li>}
        <li>{t("section.reach", { reach: metres(column.reach_m) })}</li>
      </ul>
    </>
  );
}

function Explanation({ section, picked }: { section: CrossSection; picked: Picked }) {
  switch (picked.kind) {
    case "above":
      return <p className="note">{t("section.above")}</p>;
    case "cell":
      return <CellExplanation section={section} column={picked.column} cell={picked.cell} />;
    case "fault":
      return (
        <>
          <p>
            <strong>{t("section.fault", { kind: picked.fault.kind })}</strong> · {metres(picked.fault.distance_m)}
          </p>
          <p className="note">{t("section.faultNote")}</p>
        </>
      );
    case "borehole": {
      const b = picked.borehole;
      return (
        <>
          <p>
            <strong>{t("section.borehole", { kind: b.kind, depth: metres(b.depth_m) })}</strong>
          </p>
          <p>{t("section.boreholeOffset", { along: metres(b.distance_m), offset: metres(Math.abs(b.offset_m)) })}</p>
          <RealLog log={b.log} />
        </>
      );
    }
    case "water": {
      const { water_table: table, drought } = picked.point;
      if (!table) {
        return null;
      }
      return (
        <>
          <p>
            <strong>
              {t("section.water", {
                elevation: metres(table.elevation_m),
                low: metres(table.low_m),
                high: metres(table.high_m),
              })}
            </strong>
          </p>
          <p>
            {t(table.piezometers === 0 ? "section.waterFromOldWells" : "section.waterFrom", {
              body: table.body_label,
              count: table.piezometers,
              nearest: metres(table.nearest_m),
            })}
          </p>
          {drought?.drop_m != null && (
            <p>
              {t("section.waterDrought", {
                year: String(drought.from_year ?? ""),
                drop: metres(drought.drop_m),
                low: metres(drought.drop_low_m ?? drought.drop_m),
                high: metres(drought.drop_high_m ?? drought.drop_m),
              })}
            </p>
          )}
        </>
      );
    }
    case "contact": {
      const c = picked.contact;
      const units = { before: unitName(section, c.before), after: unitName(section, c.after) };
      return (
        <>
          <p>
            <strong>{t("section.contact", units)}</strong> · {metres(c.distance_m)}
          </p>
          <p>
            {c.state === "projected" && c.apparent_dip_deg !== null && c.measurement && c.measurement_m !== null
              ? t("section.projected", {
                  apparent: formatNumber(Math.abs(c.apparent_dip_deg), 0),
                  toward: t(c.apparent_dip_deg >= 0 ? "section.towardEnd" : "section.towardStart"),
                  dip: formatNumber(c.measurement.dip_deg, 0),
                  direction:
                    c.measurement.direction_deg === null ? "—" : formatNumber(c.measurement.direction_deg, 0),
                  distance: metres(c.measurement_m),
                })
              : t(`section.contact.${c.state === "projected" ? "not_projected" : c.state}`)}
          </p>
        </>
      );
    }
  }
}

interface DrawingProps {
  section: CrossSection;
  mode: Mode;
  frame: Frame;
  /** The column whose stretches are listed (its position), marked on the drawing. */
  marked: number | null;
  onPick: (picked: Picked | null) => void;
}

/** The composition's rows, joined into each column's stretches. */
function ProbableCells({ section, x, y }: { section: CrossSection; x: (d: number) => number; y: (e: number) => number }) {
  const { composition } = section;
  const half = section.column_m / 2;
  return section.columns.flatMap((column, index) => {
    const estimated = composition.columns[index];
    const ground = column.ground_m;
    if (!estimated || ground === null) {
      return [];
    }
    const left = x(column.distance_m - half);
    const width = Math.max(0.5, x(column.distance_m + half) - left) + 0.4;
    return stretchesOf(estimated, section.row_m, composition.min_right).map((s) => {
      const group = composition.groups[s.first];
      const top = y(ground - s.from);
      const box = { x: left, y: top, width, height: Math.max(0.5, y(ground - s.to) - top) };
      return (
        <g key={`${String(column.distance_m)}-${String(s.from)}`} data-group={group?.id} data-clear={s.clear}>
          <rect {...box} fill={faded(groupColour(group?.id), s.right)} />
          <rect {...box} fill={s.clear ? patternFill(group) : "url(#section-unclear)"} />
        </g>
      );
    });
  });
}

/** Each wide enough band's name on it, at the marked column's side. */
function BandNames({
  section,
  marked,
  frame,
  x,
  y,
}: {
  section: CrossSection;
  marked: number | null;
  frame: Frame;
  x: (d: number) => number;
  y: (e: number) => number;
}) {
  const column = marked === null ? undefined : section.columns[marked];
  const estimated = marked === null ? null : section.composition.columns[marked];
  const ground = column?.ground_m;
  if (!column || !estimated || ground == null) {
    return null;
  }
  const at = x(column.distance_m);
  const right = at < frame.width / 2;
  return (
    <g fontSize={12} fontWeight="bold" fill="#1d232a" stroke="#ffffff" strokeWidth={3} paintOrder="stroke" pointerEvents="none">
      {stretchesOf(estimated, section.row_m, section.composition.min_right).map((s) => {
        const top = y(ground - s.from);
        const bottom = y(ground - s.to);
        return bottom - top < 15 ? null : (
          <text key={s.from} x={right ? at + 8 : at - 8} y={(top + bottom) / 2 + 4} textAnchor={right ? "start" : "end"}>
            {s.clear ? groupName(section.composition, s.first) : t("composition.unclear")}
          </text>
        );
      })}
    </g>
  );
}

function Drawing({ section, mode, frame, marked, onPick }: DrawingProps) {
  const { width: WIDTH, height: HEIGHT, left: LEFT, top: TOP } = frame;
  const PLOT_W = WIDTH - LEFT - frame.right;
  const PLOT_H = HEIGHT - TOP - frame.bottom;
  const { bottom, top } = verticalRange(section);
  const span = top - bottom;
  const x = (distance: number) => LEFT + (distance / section.length_m) * PLOT_W;
  const y = (elevation: number) => TOP + ((top - elevation) / span) * PLOT_H;
  const half = section.column_m / 2;
  const ratio = exaggeration(PLOT_W, PLOT_H, section.length_m, span);
  const probable = mode === "probable";
  const markedAt = marked === null ? undefined : section.columns[marked];

  const ground: string[][] = [[]];
  for (const point of section.profile) {
    const current = ground[ground.length - 1];
    if (point.ground_m === null) {
      if (current && current.length > 0) {
        ground.push([]);
      }
      continue;
    }
    current?.push(`${x(point.distance_m).toFixed(1)},${y(point.ground_m).toFixed(1)}`);
  }

  function onClick(event: MouseEvent<SVGSVGElement>) {
    const svg = event.currentTarget;
    const matrix = svg.getScreenCTM();
    if (!matrix) {
      return;
    }
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    const distance = ((point.x - LEFT) / PLOT_W) * section.length_m;
    const elevation = top - ((point.y - TOP) / PLOT_H) * span;
    if (distance < 0 || distance > section.length_m || elevation < bottom || elevation > top) {
      onPick(null);
      return;
    }
    const along = (PICK_PX / PLOT_W) * section.length_m;
    const up = (PICK_PX / PLOT_H) * span;
    onPick(pick(section, distance, elevation, along, up, probable ? [] : undefined));
  }

  const ticks = (WIDTH < 500 ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]).map((share) => share * section.length_m);
  const levels = [0, 0.25, 0.5, 0.75, 1].map((share) => bottom + share * span);
  return (
    <>
      <svg
        className="section-svg"
        viewBox={`0 0 ${String(WIDTH)} ${String(HEIGHT)}`}
        role="img"
        aria-label={t("section.drawingLabel", { length: metres(section.length_m) })}
        onClick={onClick}
      >
        <defs>
          <pattern id="section-unknown" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="8" height="8" fill="#eeeeee" />
            <line x1="0" y1="0" x2="0" y2="8" stroke="#9a9a9a" strokeWidth="2" />
          </pattern>
          <pattern id="section-unclear" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="8" stroke="#ffffff" strokeWidth="6" />
          </pattern>
          {probable && <PatternDefs groups={section.composition.groups} />}
        </defs>
        {probable && <ProbableCells section={section} x={x} y={y} />}
        <g className="section-cells">
          {!probable && section.columns.flatMap((column) =>
            column.ground_m === null
              ? []
              : column.cells.map((cell) => {
                  const ground_m = column.ground_m ?? 0;
                  const y0 = y(ground_m - cell.top_m);
                  const y1 = y(ground_m - cell.top_m - section.row_m);
                  const interpreted = cell.state === "interpreted" && cell.unit !== null;
                  return (
                    <rect
                      key={`${String(column.distance_m)}-${String(cell.top_m)}`}
                      x={x(column.distance_m - half)}
                      y={y0}
                      width={Math.max(0.5, x(column.distance_m + half) - x(column.distance_m - half))}
                      height={Math.max(0.5, y1 - y0)}
                      fill={interpreted ? unitColour(cell.unit ?? 0) : "url(#section-unknown)"}
                      fillOpacity={interpreted ? 0.2 + 0.8 * (cell.confidence ?? 0) : 1}
                      data-state={cell.state}
                    />
                  );
                }),
          )}
        </g>
        {section.water_table.length > 0 &&
          waterTableStretches(section.water_table).map((stretch) => {
            const band = [
              ...stretch.map((p) => `${x(p.distance_m).toFixed(1)},${y(p.water_table?.high_m ?? 0).toFixed(1)}`),
              ...[...stretch]
                .reverse()
                .map((p) => `${x(p.distance_m).toFixed(1)},${y(p.water_table?.low_m ?? 0).toFixed(1)}`),
            ].join(" ");
            const line = stretch
              .map((p) => `${x(p.distance_m).toFixed(1)},${y(p.water_table?.elevation_m ?? 0).toFixed(1)}`)
              .join(" ");
            return (
              <g key={`water-${String(stretch[0]?.distance_m ?? 0)}`} className="section-water">
                <polygon points={band} fill={WATER} fillOpacity={0.15} />
                <polyline points={line} fill="none" stroke={WATER} strokeWidth={2} strokeDasharray="6 3" />
              </g>
            );
          })}
        {droughtStretches(section.water_table, bottom).map((stretch) => (
          <polyline
            key={`drought-${String(stretch[0]?.[0] ?? 0)}`}
            className="section-drought"
            points={stretch.map(([d, e]) => `${x(d).toFixed(1)},${y(e).toFixed(1)}`).join(" ")}
            fill="none"
            stroke={DROUGHT}
            strokeWidth={2}
            strokeDasharray="1 4"
            strokeLinecap="round"
          />
        ))}
        {(probable ? [] : section.contacts)
          .filter((c) => c.state !== "at_fault")
          .map((c) => {
            const drawn = withinReach(section, contactLine(c, section.faults, section.length_m, bottom));
            if (!drawn) {
              return null;
            }
            const [[x0, y0], [x1, y1]] = drawn;
            return (
              <line
                key={`contact-${String(c.distance_m)}`}
                x1={x(x0)}
                y1={y(y0)}
                x2={x(x1)}
                y2={y(y1)}
                stroke="#333"
                strokeWidth={1.5}
                strokeDasharray={c.state === "projected" ? undefined : "3 3"}
                data-contact={c.state}
              />
            );
          })}
        {section.faults.map((f) => (
          <g key={`fault-${String(f.distance_m)}`} data-fault="">
            <line x1={x(f.distance_m)} y1={TOP} x2={x(f.distance_m)} y2={TOP + PLOT_H} stroke={FAULT} strokeWidth={2} />
            <text x={x(f.distance_m) + 3} y={TOP + 12} fill={FAULT} fontSize={12}>
              F
            </text>
          </g>
        ))}
        {probable && markedAt && (
          <line
            x1={x(markedAt.distance_m)}
            y1={TOP}
            x2={x(markedAt.distance_m)}
            y2={TOP + PLOT_H}
            stroke="#1d232a"
            strokeWidth={1.5}
            strokeDasharray="2 3"
            data-marked=""
          />
        )}
        {section.boreholes.map((b) => {
          const mouth = b.ground_m;
          if (mouth === null) {
            return null;
          }
          const at = x(b.distance_m);
          return (
            <g key={`borehole-${String(b.distance_m)}`} data-borehole="" data-logged={b.log.length > 0}>
              <rect x={at - 2} y={y(mouth)} width={4} height={Math.max(1, y(mouth - b.depth_m) - y(mouth))} fill="#111" />
              {probable &&
                b.log.map((s) => (
                  <rect
                    key={`${String(s.top_m)}-${s.text}`}
                    x={at - 5}
                    y={y(mouth - s.top_m)}
                    width={10}
                    height={Math.max(1, y(mouth - s.bottom_m) - y(mouth - s.top_m))}
                    fill={s.groups[0] === undefined ? "#ffffff" : groupColour(section.composition.groups[s.groups[0]]?.id)}
                    stroke="#111"
                    strokeWidth={1.5}
                  />
                ))}
            </g>
          );
        })}
        {ground.map(
          (points, index) =>
            points.length > 1 && (
              <polyline key={`ground-${String(index)}`} points={points.join(" ")} fill="none" stroke="#1d232a" strokeWidth={2} />
            ),
        )}
        <g className="section-axes" fontSize={11} fill="#5a6570">
          {ticks.map((d, index) => (
            <text
              key={`d-${String(d)}`}
              x={x(d)}
              y={HEIGHT - 10}
              textAnchor={index === 0 ? "start" : index === ticks.length - 1 ? "end" : "middle"}
            >
              {metres(d)}
            </text>
          ))}
          {levels.map((e) => (
            <text key={`e-${String(e)}`} x={LEFT - 6} y={y(e) + 4} textAnchor="end">
              {metres(e)}
            </text>
          ))}
        </g>
        {probable && <BandNames section={section} marked={marked} frame={frame} x={x} y={y} />}
        <text x={WIDTH / 2} y={TOP - 10} textAnchor="middle" fontSize={14} fontWeight="bold" fill="#a4161a" className="section-stamp">
          {t(probable ? "composition.stamp" : "section.stamp")}
        </text>
        <g fontSize={12} fontWeight="bold" fill="#1d232a">
          <text x={LEFT} y={TOP - 10} data-end="start">
            {t(`compass.${compass(section.azimuth_deg + 180)}`)}
          </text>
          <text x={WIDTH - frame.right} y={TOP - 10} textAnchor="end" data-end="end">
            {t(`compass.${compass(section.azimuth_deg)}`)}
          </text>
        </g>
      </svg>
      <p className="note" data-exaggeration={ratio.toFixed(2)}>
        {t("section.exaggeration", { ratio: formatNumber(ratio, ratio < 10 ? 1 : 0) })}
      </p>
    </>
  );
}

function Legend({ section, mode }: { section: CrossSection; mode: Mode }) {
  const probable = mode === "probable";
  return (
    <ul className="section-legend">
      {probable ? (
        <CompositionLegend composition={section.composition} />
      ) : (
        section.units.map((u) => (
          <li key={u.index}>
            <span className="swatch" style={{ background: unitColour(u.index) }} />
            {u.label ?? t("section.noUnit")}
          </li>
        ))
      )}
      <li>
        <span className="swatch unknown" />
        {t(probable ? "composition.legendUnclear" : "section.legendUnknown")}
      </li>
      {section.water_table.some((p) => p.state === "estimated") && (
        <li>
          <span className="swatch" style={{ background: WATER }} />
          {t("section.legendWater")}
        </li>
      )}
      {section.water_table.some((p) => p.drought?.drop_m != null) && (
        <li>
          <span className="swatch" style={{ background: DROUGHT }} />
          {t("section.legendDrought")}
        </li>
      )}
      {section.faults.length > 0 && (
        <li>
          <span className="swatch" style={{ background: FAULT }} />
          {t("section.legendFault")}
        </li>
      )}
      {section.boreholes.length > 0 && (
        <li>
          <span className="swatch" style={{ background: "#111" }} />
          {t(probable ? "composition.legendBorehole" : "section.legendBorehole")}
        </li>
      )}
      {!probable && <li className="note">{t("section.legendContacts")}</li>}
      <li className="note">{t(probable ? "composition.legendPale" : "section.legendConfidence")}</li>
    </ul>
  );
}

/** A failure's message, with the line's limits where it is about its length. */
function failureText(failure: SectionFailure, limits: MapConfig["section"]): string {
  switch (failure) {
    case "too_short":
      return t("section.error.too_short", { min: metres(limits.min_length_m) });
    case "too_long":
      return t("section.error.too_long", { max: metres(limits.max_length_m) });
    default:
      return t(`section.error.${failure}`);
  }
}

/** Turn or lengthen the line through a tapped point. */
function LineControls({ through, limits, onChange }: { through: Through; limits: MapConfig["section"]; onChange: (line: Through) => void }) {
  const { lengths_m, turn_deg } = limits.from_tap;
  const at = lengths_m.indexOf(through.length);
  const resize = (step: number, label: "section.shorter" | "section.longer") => {
    const length = lengths_m[at + step];
    return (
      <button
        type="button"
        className="secondary"
        disabled={length === undefined}
        onClick={() => {
          if (length !== undefined) {
            onChange({ ...through, length });
          }
        }}
      >
        {t(label)}
      </button>
    );
  };
  return (
    <div className="section-line">
      <button
        type="button"
        className="secondary"
        onClick={() => {
          onChange({ ...through, azimuth: (through.azimuth + turn_deg) % 180 });
        }}
      >
        {t("section.turn")}
      </button>
      {resize(-1, "section.shorter")}
      {resize(1, "section.longer")}
      <span className="note">{metres(through.length)}</span>
    </div>
  );
}

function Done({ section, controls }: { section: CrossSection; controls: ReactNode }) {
  const [mode, setMode] = useState<Mode>("probable");
  const [picked, setPicked] = useState<Picked | null>(null);
  const [width, setWidth] = useState(0);
  // The drawing takes its container's width, now and when it changes.
  const measure = useCallback((element: HTMLDivElement | null) => {
    if (!element) {
      return;
    }
    const observer = new ResizeObserver(() => {
      setWidth(element.clientWidth);
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, []);
  const probable = mode === "probable";
  const { composition } = section;
  // The estimate does not use the measured dips.
  const gaps = section.gaps.filter((gap) => !probable || gap !== "no_bedding");
  const middle = Math.floor(section.columns.length / 2);
  const tapped = picked?.kind === "cell" ? section.columns.indexOf(picked.column) : -1;
  const marked = tapped >= 0 ? tapped : middle;
  const column = section.columns[marked];
  const estimated = composition.columns[marked];
  return (
    <>
      <div className="section-modes" role="group" aria-label={t("composition.views")}>
        {(["probable", "known"] as const).map((m) => (
          <button
            key={m}
            type="button"
            aria-pressed={mode === m}
            onClick={() => {
              setMode(m);
              setPicked(null);
            }}
          >
            {t(`composition.mode.${m}`)}
          </button>
        ))}
      </div>
      {!probable && <p className="note">{t("section.interpretationNote")}</p>}
      <div ref={measure}>
        {width > 0 && (
          <Drawing section={section} mode={mode} frame={frameOf(width)} marked={probable ? marked : null} onPick={setPicked} />
        )}
      </div>
      {controls}
      <div className="section-explain" aria-live="polite">
        {picked && (!probable || picked.kind !== "cell") && <Explanation section={section} picked={picked} />}
        {!picked && <p className="note">{t(probable ? "composition.tapHint" : "section.tapHint")}</p>}
        {probable &&
          column &&
          (estimated ? (
            <DrilledHere
              composition={composition}
              column={estimated}
              row_m={section.row_m}
              water={waterBelow(section, column, section.column_m * 2)}
              depth={picked?.kind === "cell" ? picked.cell.top_m : null}
            />
          ) : (
            <p className="note">{t("section.unknownNoGround")}</p>
          ))}
      </div>
      <Legend section={section} mode={mode} />
      {probable && <Foundation composition={composition} />}
      {gaps.length > 0 && (
        <ul className="missing">
          {gaps.map((gap) => (
            <li key={gap} data-gap={gap}>
              {t(`section.gap.${gap}`)}
            </li>
          ))}
        </ul>
      )}
      <p className="note">
        {t("section.sources", {
          sources: [...new Set(Object.values(section.sources).map((s) => s.attribution))].join("; "),
          date: formatDate(
            Object.values(section.sources)
              .map((s) => s.retrieved_at)
              .sort()[0] ?? section.built_at,
          ),
        })}
      </p>
    </>
  );
}

export function SectionPanel({
  view,
  limits,
  through,
  onLine,
  onClose,
}: {
  view: SectionView;
  limits: MapConfig["section"];
  /** The line's middle, direction and length when it was drawn for a tapped point. */
  through: Through | null;
  onLine: (line: Through) => void;
  onClose: () => void;
}) {
  const controls = through && <LineControls through={through} limits={limits} onChange={onLine} />;
  return (
    <section className="section-sheet" aria-labelledby="section-heading">
      <div className="section-header">
        <h2 id="section-heading">{t("section.heading")}</h2>
        <button type="button" className="secondary" onClick={onClose}>
          {t("section.close")}
        </button>
      </div>
      {view.state === "asking" && (
        <p className="note" aria-busy="true">
          {t("section.asking")}
        </p>
      )}
      {view.state === "failed" && (
        <>
          <p className="error" role="alert">
            {failureText(view.failure, limits)}
          </p>
          {controls}
        </>
      )}
      {view.state === "done" && <Done key={view.section.built_at} section={view.section} controls={controls} />}
    </section>
  );
}
