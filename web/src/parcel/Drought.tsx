// Copyright (c) 2026 Almoon-D. All rights reserved.
// "¿Aguanta la sequía?": whether the water at a spot lasts, what kind of water it is and what
// that rests on (decisions 0071 and 0072).
import type { DroughtOutlook } from "../api.ts";
import { t } from "../i18n/index.ts";
import { droughtLines } from "./drought.ts";

export function Drought({ outlook }: { outlook: DroughtOutlook }) {
  const { lead, facts, basis } = droughtLines(outlook);
  return (
    <div className="drought" data-drought={outlook.state} data-rain={outlook.rain ?? ""} data-reason={outlook.reason ?? ""}>
      <h4>{t("drought.heading")}</h4>
      <p>{outlook.safe_depth_m === null ? lead : <strong>{lead}</strong>}</p>
      {facts.length > 0 && (
        <ul>
          {facts.map((fact) => (
            <li key={fact}>{fact}</li>
          ))}
        </ul>
      )}
      {basis.length > 0 && (
        <details>
          <summary>{t("drought.how")}</summary>
          {basis.map((line) => (
            <p className="note" key={line}>
              {line}
            </p>
          ))}
        </details>
      )}
    </div>
  );
}
