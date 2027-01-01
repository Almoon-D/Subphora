// Copyright (c) 2026 Almoon-D. All rights reserved.
// "¿Cuánta lluvia se filtra?": how fast the rain that falls on the land refills the water below
// it, and that this is no permit to take it (decision 0076).
import type { AreaRecharge } from "../api.ts";
import { t } from "../i18n/index.ts";
import { rechargeLines } from "./recharge.ts";

export function Recharge({ recharge, areaM2 }: { recharge: AreaRecharge; areaM2: number }) {
  const { lead, facts, basis } = rechargeLines(recharge, areaM2);
  return (
    <section className="recharge" data-recharge={recharge.state} data-reason={recharge.reason ?? ""}>
      <h3>{t("recharge.heading")}</h3>
      <p>{recharge.state === "estimated" ? <strong>{lead}</strong> : lead}</p>
      {facts.length > 0 && (
        <ul>
          {facts.map((fact) => (
            <li key={fact}>{fact}</li>
          ))}
        </ul>
      )}
      {basis.length > 0 && (
        <details>
          <summary>{t("recharge.how")}</summary>
          {basis.map((line) => (
            <p className="note" key={line}>
              {line}
            </p>
          ))}
        </details>
      )}
    </section>
  );
}
