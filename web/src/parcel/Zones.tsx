// Copyright (c) 2026 Almoon-D. All rights reserved.
// "Dónde mirar primero": the area's zones from the first to look at to the last, with why
// and how far that was tested; or, said as plainly, that nothing public tells its spots
// apart. Short in the bar under the map, whole in the panel.
import type { AreaComparison, LegendClass, SpotComparison, WaterComparison } from "../api.ts";
import { formatAreaShort, t } from "../i18n/index.ts";
import { evidence, mapWords, reason, spotHeight, zoneColour, zoneHeight } from "./zones.ts";

function ZoneSwatch({ rank, zones, legend }: { rank: number; zones: number; legend: LegendClass[] }) {
  const colour = zoneColour(rank, zones, legend);
  return colour && <span className="swatch" style={{ background: colour }} aria-hidden="true" />;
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
        <ZoneSwatch rank={1} zones={zones.length} legend={legend} />
        {t("zones.start", { area: formatAreaShort(first.area_m2) })}
      </p>
      <p className="note zone-why">{reason(comparison)}</p>
    </>
  );
}

/** A tapped spot or a candidate against the rest of the area; nothing without zones. */
export function SpotZone({
  spot,
  water,
  legend,
}: {
  spot: SpotComparison;
  water: WaterComparison | null;
  legend: LegendClass[];
}) {
  if (spot.zones === 0) {
    return null;
  }
  if (spot.zone === null) {
    return <p className="note">{t("zones.spotNone")}</p>;
  }
  const height = spotHeight(spot, water);
  return (
    <div className="spot-zone" data-zone={spot.zone}>
      <p className="zone-title">
        <ZoneSwatch rank={spot.zone} zones={spot.zones} legend={legend} />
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
      <h3>{t("zones.heading")}</h3>
      <ZonesBrief comparison={comparison} legend={legend} />
      {zones.length > 0 && (
        <ol className="zone-list">
          {zones.map((zone) => (
            <li key={zone.rank}>
              <ZoneSwatch rank={zone.rank} zones={zones.length} legend={legend} />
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
