// Copyright (c) 2026 Almoon-D. All rights reserved.
// "Perfil del suelo" at a tapped point of the detailed map (decision 0047): a bar from the
// surface to 2 m per property, its six layers shaded by their medians (each with its 5-95 %
// range on hover and in the table), the plant-available water in mm with its range, the
// geological unit under the soil as interpretation, and the source with its 250 m cells
// and uncertainty. Context: none of it is an input of the potential index.
import type { SoilProfile, SoilProperty, SoilQuantiles, SoilResult } from "../api.ts";
import { SOIL_PROPERTIES } from "../api.ts";
import { formatDate, formatNumber, lookup, t } from "../i18n/index.ts";
import { shade, share, waterColour, waterPerMetre } from "./soil.ts";

const BAR_HEIGHT = 200;
const BAR_WIDTH = 30;
const BAR_GAP = 10;
const DIGITS: Readonly<Record<SoilProperty, number>> = { clay: 0, sand: 0, silt: 0, soc: 1, bdod: 2, cfvo: 0 };

function quantity(prop: SoilProperty, value: number, unit: string): string {
  return `${formatNumber(value, DIGITS[prop])}\u00a0${lookup(`soil.unit.${unit}`, unit)}`;
}

function rangeText(prop: SoilProperty, q: SoilQuantiles, unit: string): string {
  return t("soil.valueRange", {
    value: quantity(prop, q.central, unit),
    low: formatNumber(q.low, DIGITS[prop]),
    high: formatNumber(q.high, DIGITS[prop]),
  });
}

const mm = (value: number) => `${formatNumber(value, 0)}\u00a0mm`;

/** One bar per property and one for the water, from the surface (top) to 2 m. */
function Bars({ profile }: { profile: SoilProfile }) {
  const bottom = profile.layers.at(-1)?.bottom_cm ?? 200;
  const columns = [...SOIL_PROPERTIES, "water" as const];
  const width = columns.length * (BAR_WIDTH + BAR_GAP);
  return (
    <svg
      className="soil-bars"
      viewBox={`0 0 ${String(width + 30)} ${String(BAR_HEIGHT + 34)}`}
      role="img"
      aria-label={t("soil.barsLabel")}
      data-soil-bars={profile.layers.length}
    >
      {[0, 50, 100, 150, 200].map((cm) => (
        <text key={cm} x={width + 4} y={14 + (cm / bottom) * BAR_HEIGHT + 4} className="soil-depth">
          {`${String(cm)} cm`}
        </text>
      ))}
      {columns.map((column, index) => {
        const x = index * (BAR_WIDTH + BAR_GAP);
        let y = 14;
        return (
          <g key={column} data-soil-column={column}>
            <text x={x + BAR_WIDTH / 2} y={10} textAnchor="middle" className="soil-heading">
              {t(`soil.short.${column}`)}
            </text>
            {profile.layers.map((layer) => {
              const height = share(layer, bottom) * BAR_HEIGHT;
              const top = y;
              y += height;
              const key = `${String(layer.top_cm)}-${String(layer.bottom_cm)}`;
              const depth = t("soil.depth", { top: layer.top_cm, bottom: layer.bottom_cm });
              if (column === "water") {
                const title = layer.water
                  ? `${depth}: ${t("soil.layerWater", { mm: mm(layer.water.mm), low: mm(layer.water.low_mm), high: mm(layer.water.high_mm) })}`
                  : `${depth}: ${t("soil.noSoil")}`;
                return (
                  <rect key={key} x={x} y={top} width={BAR_WIDTH} height={height} fill={waterColour(waterPerMetre(layer))} stroke="#fff">
                    <title>{title}</title>
                  </rect>
                );
              }
              const values = layer.values?.[column];
              return (
                <rect
                  key={key}
                  x={x}
                  y={top}
                  width={BAR_WIDTH}
                  height={height}
                  fill="#6d4c2f"
                  fillOpacity={values ? shade(column, values.central) : 0}
                  stroke="#999"
                  strokeWidth={0.5}
                >
                  <title>{`${depth}: ${values ? rangeText(column, values, profile.units[column]) : t("soil.noSoil")}`}</title>
                </rect>
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}

function Table({ profile }: { profile: SoilProfile }) {
  return (
    <details>
      <summary>{t("soil.table")}</summary>
      <table className="soil-table">
        <thead>
          <tr>
            <th>{t("soil.depthHeading")}</th>
            {SOIL_PROPERTIES.map((prop) => (
              <th key={prop}>{t(`soil.short.${prop}`)}</th>
            ))}
            <th>{t("soil.short.water")}</th>
          </tr>
        </thead>
        <tbody>
          {profile.layers.map((layer) => (
            <tr key={layer.top_cm}>
              <td>{t("soil.depth", { top: layer.top_cm, bottom: layer.bottom_cm })}</td>
              {SOIL_PROPERTIES.map((prop) => (
                <td key={prop}>{layer.values ? rangeText(prop, layer.values[prop], profile.units[prop]) : "—"}</td>
              ))}
              <td>{layer.water ? t("soil.layerWater", { mm: mm(layer.water.mm), low: mm(layer.water.low_mm), high: mm(layer.water.high_mm) }) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note">{t("soil.legend")}</p>
    </details>
  );
}

function Below({ profile }: { profile: SoilProfile }) {
  const below = profile.below;
  if (!below) {
    return null;
  }
  return (
    <p className="note" data-below={below.state}>
      {below.state === "mapped"
        ? t("soil.below.mapped", { label: below.label ?? "" })
        : below.state === "not_mapped"
          ? t("soil.below.not_mapped")
          : t("soil.below.unavailable", { detail: below.detail ?? "" })}{" "}
      {t("soil.below.interpretation")}
    </p>
  );
}

export function SoilProfileView({ result }: { result: SoilResult }) {
  if (!result.ok) {
    return (
      <li className="info-layer soil-profile" data-soil="failed">
        <h3>{t("soil.heading")}</h3>
        <p className="error">{t(`detailed.error.${result.failure}`)}</p>
      </li>
    );
  }
  const { profile } = result;
  const flagged = profile.layers.filter((l) => l.water?.outside_range || l.water?.density_limited);
  return (
    <li className="info-layer soil-profile" data-soil={profile.state}>
      <h3>{t("soil.heading")}</h3>
      {profile.state === "no_soil" ? (
        <p className="note">{t("soil.state.no_soil")}</p>
      ) : (
        <>
          {profile.water ? (
            <p className="soil-water" data-soil-water={Math.round(profile.water.mm)}>
              {t("soil.water", { mm: mm(profile.water.mm), low: mm(profile.water.low_mm), high: mm(profile.water.high_mm) })}
            </p>
          ) : (
            <p className="note">{t("soil.state.partial")}</p>
          )}
          <p className="note">{t("soil.rangeNote")}</p>
          <Bars profile={profile} />
          <Table profile={profile} />
          {flagged.length > 0 && <p className="note">{t("soil.flagged")}</p>}
        </>
      )}
      <Below profile={profile} />
      <p className="note">{t("soil.context")}</p>
      <p className="note source">
        {t("soil.source", {
          attribution: profile.source.attribution,
          cell: formatNumber(profile.cell_m),
          date: formatDate(profile.source.retrieved_at),
        })}
      </p>
      <p className="note source">{t("soil.method", { method: profile.method })}</p>
    </li>
  );
}
