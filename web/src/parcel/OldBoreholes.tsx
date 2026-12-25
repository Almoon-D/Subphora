// Copyright (c) 2026 Almoon-D. All rights reserved.
// The old public boreholes nearest to the land, as the archive has them: how far, how deep,
// what their pumping test gave and what the drillers noted. Facts of those places: they
// estimate nothing here (decision 0068).
import type { OldBorehole, OldBoreholes } from "../api.ts";
import { formatDate, formatNumber, t } from "../i18n/index.ts";
import { boreholeTitle } from "./oldBoreholes.ts";

function Item({ borehole }: { borehole: OldBorehole }) {
  const { test } = borehole;
  return (
    <li data-old-borehole={borehole.id}>
      <p>{boreholeTitle(borehole)}</p>
      <p className="note">
        {borehole.outcome && borehole.outcome !== "unclear" && `${t(`oldBoreholes.outcome.${borehole.outcome}`)} `}
        {test === null
          ? t("oldBoreholes.noTest")
          : t("oldBoreholes.test", {
              flow: formatNumber(test.flow_l_s, 1),
              drawdown: formatNumber(test.drawdown_m, 1),
            })}
      </p>
      {borehole.remark !== null && <p className="note">{t("oldBoreholes.remark", { remark: borehole.remark })}</p>}
    </li>
  );
}

export function OldBoreholesSection({ found }: { found: OldBoreholes }) {
  const { boreholes, provenance } = found;
  return (
    <section className="old-boreholes">
      {boreholes.length > 0 ? (
        <>
          <p className="note">{t("oldBoreholes.hint")}</p>
          <ul>
            {boreholes.map((borehole) => (
              <Item key={borehole.id} borehole={borehole} />
            ))}
          </ul>
        </>
      ) : (
        found.complete && (
          <p className="note">{t("oldBoreholes.none", { km: formatNumber(found.searched_m / 1000) })}</p>
        )
      )}
      {!found.complete && <p className="note">{t("oldBoreholes.incomplete")}</p>}
      {provenance && (
        <p className="note source">
          {t("oldBoreholes.source", { attribution: provenance.attribution, date: formatDate(provenance.retrieved_at) })}
        </p>
      )}
    </section>
  );
}
