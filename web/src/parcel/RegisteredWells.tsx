// Copyright (c) 2026 Almoon-D. All rights reserved.
// The wells with a water right around the land, from the basin authority's public register:
// how many, how deep, and the nearest. A right is not a measurement (decision 0073).
import type { RegisteredWells } from "../api.ts";
import { formatDate, formatNumber, t } from "../i18n/index.ts";
import { depthText, wellTitle } from "./registeredWells.ts";

export function RegisteredWellsSection({ found }: { found: RegisteredWells }) {
  if (!found.published) {
    return (
      <section className="registered-wells" data-registered-wells="unpublished">
        <p className="note">{t("registeredWells.unpublished")}</p>
      </section>
    );
  }
  const km = formatNumber(found.searched_m / 1000);
  return (
    <section className="registered-wells" data-registered-wells={found.count}>
      {found.count > 0 ? (
        <>
          <p>{t("registeredWells.count", { count: formatNumber(found.count), km })}</p>
          <p>{depthText(found)}</p>
          <p className="note">{t("registeredWells.hint")}</p>
          <p className="note">{t("registeredWells.nearest")}</p>
          <ul>
            {found.wells.map((well) => (
              <li key={[well.longitude, well.latitude].join()}>{wellTitle(well)}</li>
            ))}
          </ul>
        </>
      ) : (
        found.complete && <p className="note">{t("registeredWells.none", { km })}</p>
      )}
      {!found.complete && <p className="note">{t("registeredWells.incomplete")}</p>}
      {found.provenance.map((source) => (
        <p className="note source" key={source.service_id}>
          {t("registeredWells.source", { attribution: source.attribution, date: formatDate(source.retrieved_at) })}
        </p>
      ))}
    </section>
  );
}
