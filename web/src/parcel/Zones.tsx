// Copyright (c) 2026 Almoon-D. All rights reserved.
// "Dónde mirar primero": the area's zones from the first to look at to the last, with why
// and how far that was tested; or, said as plainly, that nothing public tells its spots
// apart. Short in the answer, whole under it.
import type { AreaComparison, LegendClass, SpotComparison } from "../api.ts";
import { formatAreaShort, formatNumber, t } from "../i18n/index.ts";
import { evidence, groundKeys, mapWords, reason, spotColour, spotHeight, zoneColours, zoneHeight } from "./zones.ts";

function Swatch({ background }: { background: string | null }) {
  return background && <span className="swatch" style={{ background }} aria-hidden="true" />;
}

/** What the colours of the map mean: one bar per ground, from its lowest part to its
 * highest, and what a darker shade says and does not say. */
export function ZonesKey({ comparison, legend }: { comparison: AreaComparison; legend: LegendClass[] }) {
  const grounds = groundKeys(comparison.zones, legend);
  const rises = grounds.some((ground) => ground.relief !== null);
  return (
    <div className="zones-key note">
      <p>{t("zones.key.own")}</p>
      <ul>
        {grounds.map(({ group, name, colours, relief }) => (
          <li key={group} data-ground={group}>
            {grounds.length > 1 && <p className="ground-name">{t("zones.key.ground", { place: group, name: name ?? "" })}</p>}
            <span className="ramp" style={{ background: colours ?? undefined }} aria-hidden="true" />
            <p className="ends">
              {relief === null ? (
                t("zones.key.flat")
              ) : (
                <>
                  <span>{t("zones.key.low")}</span>
                  <span>{t("zones.key.high", { relief: formatNumber(relief, 0) })}</span>
                </>
              )}
            </p>
          </li>
        ))}
      </ul>
      {rises && <p>{t("zones.key.shade")}</p>}
      <p>{t(grounds.length > 1 ? "zones.key.grounds" : "zones.key.line")}</p>
    </div>
  );
}

/** The answer in two lines: where to start and why, or that no spot stands out. */
export function ZonesBrief({ comparison, legend }: { comparison: AreaComparison; legend: LegendClass[] }) {
  const { zones } = comparison;
  const first = zones[0];
  if (!first) {
    return (
      <>
        <p className="zone-title">{t("zones.none")}</p>
        <p className="note">{t("zones.noneShort")}</p>
      </>
    );
  }
  return (
    <>
      <p className="zone-title">
        <Swatch background={zoneColours(first, legend)} />
        {t("zones.start", { area: formatAreaShort(first.area_m2) })}
      </p>
      <p className="note zone-why">{reason(comparison)}</p>
    </>
  );
}

/** A tapped spot or a candidate against the rest of the area; nothing without zones. */
export function SpotZone({
  spot,
  comparison,
  legend,
}: {
  spot: SpotComparison;
  comparison: AreaComparison | null;
  legend: LegendClass[];
}) {
  if (spot.zones === 0) {
    return null;
  }
  if (spot.zone === null) {
    return <p className="note">{t("zones.spotNone")}</p>;
  }
  const height = spotHeight(spot, comparison?.water ?? null);
  return (
    <div className="spot-zone" data-zone={spot.zone}>
      <p className="zone-title">
        <Swatch background={spotColour(spot, comparison?.zones ?? [], legend)} />
        {t("zones.spot", { zone: spot.zone, zones: spot.zones })}
      </p>
      {height && <p>{height}</p>}
      {spot.ground && <p className="note zone-why">{t("zones.spotGround", { ground: mapWords(spot.ground) })}</p>}
    </div>
  );
}

export function ZonesSection({ comparison, legend }: { comparison: AreaComparison; legend: LegendClass[] }) {
  const { zones, water } = comparison;
  return (
    <section className="zones" data-zones={zones.length}>
      <h3>{t(zones.length > 0 ? "zones.heading" : "zones.noneHeading")}</h3>
      {zones.length > 0 && (
        <ol className="zone-list">
          {zones.map((zone) => (
            <li key={zone.rank}>
              <Swatch background={zoneColours(zone, legend)} />
              <div>
                {t("zones.item", { rank: zone.rank, area: formatAreaShort(zone.area_m2) })}
                {zone.ground.length > 0 && <p className="note">{zone.ground.map(mapWords).join(" · ")}</p>}
                <p className="note">{zoneHeight(zone, water)}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
      {comparison.not_compared_m2 > 0 && zones.length > 0 && (
        <p className="note">{t("zones.notCompared", { area: formatAreaShort(comparison.not_compared_m2) })}</p>
      )}
      <h4>{t("zones.evidenceHeading")}</h4>
      {evidence(comparison).map((line) => (
        <p className="note" key={line}>
          {line}
        </p>
      ))}
      <p>{t(zones.length > 0 ? "zones.check" : "zones.noneCheck")}</p>
    </section>
  );
}
