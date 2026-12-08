// Copyright (c) 2026 Almoon-D. All rights reserved.
// A candidate's depth "if the last years' trend continues" (decision 0049): the texts that
// show it beside the depth. A scenario, never a forecast; "not enough years" is said.
import type { DepthScenario } from "../api.ts";
import { formatDate, formatNumber, t } from "../i18n/index.ts";

export type Direction = "falling" | "rising" | "unclear";

/** Whether the water table falls, rises, or its interval holds zero. */
export function direction(scenario: DepthScenario): Direction {
  const { slope_low: low, slope_high: high } = scenario;
  if (high !== null && high < 0) return "falling";
  if (low !== null && low > 0) return "rising";
  return "unclear";
}

const signed = (value: number) => `${value > 0 ? "+" : ""}${formatNumber(value, 2)}`;
const metres = (value: number) => formatNumber(value, 0);
const years = (value: number) => formatNumber(value, 0);

/** The scenario's lines, in order; none when the depth itself is unknown (it says why). */
export function scenarioLines(scenario: DepthScenario): string[] {
  if (scenario.state === "unknown") {
    if (scenario.reason === "not_computed") return [t("detailed.scenario.not_computed")];
    if (scenario.reason === "not_enough_years") {
      return [
        t("detailed.scenario.not_enough_years", {
          count: scenario.piezometers,
          min: years(scenario.min_years ?? 0),
        }),
      ];
    }
    return [];
  }
  const slope = scenario.slope_m_per_year ?? 0;
  return [
    t("detailed.scenario.trend", {
      slope: signed(slope),
      direction: t(`detailed.scenario.direction.${direction(scenario)}`),
      low: signed(scenario.slope_low ?? slope),
      high: signed(scenario.slope_high ?? slope),
      level: `${formatNumber((scenario.confidence ?? 0) * 100)} %`,
    }),
    ...scenario.horizons.map((h) =>
      t("detailed.scenario.horizon", {
        years: h.years,
        depth: metres(h.depth_m),
        low: metres(h.low_m),
        high: metres(h.high_m),
      }),
    ),
    t("detailed.scenario.basis", {
      count: scenario.with_trend,
      total: scenario.piezometers,
      shortest: years(scenario.shortest_years ?? 0),
      longest: years(scenario.longest_years ?? 0),
      from: formatDate(scenario.first ?? ""),
      to: formatDate(scenario.last ?? ""),
    }),
    t("detailed.scenario.caveat", { window: years(scenario.window_years ?? 0) }),
  ];
}
