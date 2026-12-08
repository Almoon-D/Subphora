// Copyright (c) 2026 Almoon-D. All rights reserved.
// A candidate's depth if the trend continues, beside its depth (decision 0049).
import type { DepthScenario } from "../api.ts";
import { t } from "../i18n/index.ts";
import { scenarioLines } from "./scenario.ts";

export function Scenario({ scenario }: { scenario: DepthScenario }) {
  const lines = scenarioLines(scenario);
  if (lines.length === 0) return null;
  if (scenario.state === "unknown") {
    return (
      <p className="note scenario" data-scenario="unknown" data-reason={scenario.reason ?? ""}>
        {lines[0]}
      </p>
    );
  }
  const [trend, ...rest] = lines;
  return (
    <div className="scenario" data-scenario="scenario">
      <h5>{t("detailed.scenario.heading")}</h5>
      <p>{trend}</p>
      <ul>
        {rest.slice(0, scenario.horizons.length).map((line, i) => (
          <li key={scenario.horizons[i]?.years} data-horizon={scenario.horizons[i]?.years}>
            {line}
          </li>
        ))}
      </ul>
      {rest.slice(scenario.horizons.length).map((line) => (
        <p className="note" key={line}>
          {line}
        </p>
      ))}
    </div>
  );
}
