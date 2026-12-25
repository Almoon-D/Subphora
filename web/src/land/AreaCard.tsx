// Copyright (c) 2026 Almoon-D. All rights reserved.
// The land on paper: its reference, size, coordinates and sources, as the services give them.
import type { AreaOfInterest } from "../api.ts";
import { formatArea, formatDate, formatNumber, t } from "../i18n/index.ts";
import { areaHeading, landTitle } from "../search/areas.ts";

function Sources({ area }: { area: AreaOfInterest }) {
  if (area.sources.length === 0) {
    return <p className="note">{t("aoi.noSource")}</p>;
  }
  const sources = [...new Set(area.sources.map((s) => s.attribution))].join(", ");
  const oldest = area.sources.map((s) => s.retrieved_at).sort()[0] ?? "";
  return <p className="note">{t("parcel.sources", { sources, date: formatDate(oldest) })}</p>;
}

export function AreaCard({ area }: { area: AreaOfInterest }) {
  const local = area.centre_local;
  const coordinates = { crs: local.crs, x: formatNumber(local.x), y: formatNumber(local.y) };
  const parcel = area.parcel;
  let size: string | null = null;
  if (area.area_m2 !== null) {
    const key = parcel
      ? "parcel.area"
      : area.origin === "farm"
        ? "farms.area"
        : area.origin.startsWith("sigpac")
          ? "aoi.sigpacArea"
          : "aoi.area";
    size = t(key, { area: formatArea(area.area_m2) });
  }
  const place = area.municipality
    ? t("parcel.place", { municipality: area.municipality, province: area.province })
    : t("aoi.province", { province: area.province });
  const centreKey = parcel ? "parcel.point" : area.geometry.type === "Point" ? "aoi.point" : "aoi.centre";
  return (
    <section className="area">
      {/* The land's own title already says it, unless it is a longer reference. */}
      {areaHeading(area) !== landTitle(area) && <h3>{areaHeading(area)}</h3>}
      <p>{place}</p>
      {size && <p>{size}</p>}
      {area.references && area.references.length > 0 && (
        <p className="note references">{t("farms.areaParcels", { references: area.references.join(" · ") })}</p>
      )}
      <p>{t(centreKey, coordinates)}</p>
      {parcel && <p className="note">{t("parcel.precision")}</p>}
      {!area.land_checked && <p className="note">{t("aoi.notChecked")}</p>}
      <Sources area={area} />
    </section>
  );
}
