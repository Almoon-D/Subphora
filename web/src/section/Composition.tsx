// Copyright (c) 2026 Almoon-D. All rights reserved.
// The most probable composition (decision 0061), for the section and the 3D block: the
// groups' patterns, what a borehole drilled at a column would most probably cross with how
// often such an estimate is right, a real borehole's log, the legend with whether each
// material gives water, and what the estimate rests on.
import type { Composition, CompositionColumn, CompositionGroup, LogStretch } from "../api.ts";
import { formatNumber, lookup, t } from "../i18n/index.ts";
import { faded, groupAt, groupColour, nearestLog, outOfTen, sameEverywhere, stretchesOf } from "./composition.ts";
import type { WaterBelow } from "./section.ts";

const metres = (value: number) => `${formatNumber(value, 0)}\u00a0m`;

export function groupName(composition: Composition, index: number | undefined): string {
  const id = index === undefined ? undefined : composition.groups[index]?.id;
  return lookup(`composition.group.${id ?? ""}`, id ?? "—");
}

const TILE = 16;
/** Each group's pattern in a 16 × 16 tile, after those of printed geological sections. */
const PATTERNS: Readonly<Record<string, string>> = {
  coarse: "M3 4h.01M11 3h.01M7 9h.01M14 11h.01M3 13h.01",
  fine: "M1 4h7M9 12h6",
  marl: "M1 4h6M10 4h.01M9 12h6M4 12h.01",
  gypsum: "M4 3l4 5M12 11l-4 4",
  carbonate: "M0 1h16M0 9h16M4 1v8M12 9v7M12 0v1",
  sandstone: "M2 2h.01M6 5h.01M10 2h.01M14 5h.01M2 9h.01M6 13h.01M10 9h.01M14 13h.01",
  schist: "M0 5q4 -4 8 0t8 0M0 13q4 -4 8 0t8 0",
  granite: "M4 1v6M1 4h6M12 9v6M9 12h6",
  volcanic: "M1 2l3 5l3 -5M9 9l3 5l3 -5",
};

const patternId = (id: string) => `ground-${id}`;

export function PatternDefs({ groups }: { groups: readonly CompositionGroup[] }) {
  return (
    <>
      {groups.map((g) => (
        <pattern key={g.id} id={patternId(g.id)} width={TILE} height={TILE} patternUnits="userSpaceOnUse">
          <path
            d={PATTERNS[g.id] ?? ""}
            fill="none"
            stroke={g.id === "volcanic" ? "#ffffff" : "#1d232a"}
            strokeOpacity={0.45}
            strokeWidth={g.id === "coarse" ? 2.4 : 1.2}
            strokeLinecap="round"
          />
        </pattern>
      ))}
    </>
  );
}

export const patternFill = (group: CompositionGroup | undefined) => (group ? `url(#${patternId(group.id)})` : "none");

function Odds({ right, logs }: { right: number; logs: number }) {
  return (
    <span className="odds" data-logs={logs}>
      {t("composition.right", { count: outOfTen(right) })}
    </span>
  );
}

/** What a borehole at this column would most probably cross, top first. `depth` marks the
 * stretch a tap fell on. */
export function DrilledHere({
  composition,
  column,
  row_m,
  water,
  depth,
}: {
  composition: Composition;
  column: CompositionColumn;
  row_m: number;
  /** The water table's depth there with its range, or null where it is unknown. */
  water: WaterBelow | null;
  depth: number | null;
}) {
  // How the water lies in the material found at its depth.
  const held = water === null ? undefined : groupAt(composition, column, row_m, water.depth);
  return (
    <div className="drilled">
      <h3>{t("composition.drilled")}</h3>
      <ol>
        {stretchesOf(column, row_m, composition.min_right).map((s) => {
          const group = composition.groups[s.first];
          const at = depth !== null && depth >= s.from && depth < s.to;
          return (
            <li key={s.from} data-clear={s.clear} aria-current={at || undefined}>
              <span className="swatch" style={{ background: faded(groupColour(group?.id), s.right) }} aria-hidden="true" />
              <span>
                <span className="depths">{t("composition.depths", { from: formatNumber(s.from), to: metres(s.to) })}</span>{" "}
                {s.clear ? (
                  <>
                    <strong>{groupName(composition, s.first)}</strong>
                    {group && ` · ${t(`composition.water.${group.water}`)}`}
                    <br />
                    <Odds right={s.right} logs={s.logs} /> {t("composition.else", { second: groupName(composition, s.second) })}
                  </>
                ) : (
                  <>
                    <strong>{t("composition.unclear")}.</strong>{" "}
                    {t("composition.unclearBetween", {
                      first: groupName(composition, s.first),
                      second: groupName(composition, s.second),
                    })}
                    <br />
                    <Odds right={s.right} logs={s.logs} />
                  </>
                )}
              </span>
            </li>
          );
        })}
      </ol>
      <p>
        {water === null
          ? t("composition.noWater")
          : t("composition.waterAt", { depth: metres(water.depth), low: metres(water.low), high: metres(water.high) })}
        {water?.drought != null && ` ${t("composition.waterDrought", { depth: metres(water.drought) })}`}
      </p>
      {held !== undefined && (
        <p data-flow={held ?? "unclear"}>
          <strong>{t("composition.flow")}</strong> {lookup(`composition.flow.${held ?? ""}`, t("composition.flowUnclear"))}
          {held !== null && ` ${t("composition.flowUsual")}`}
        </p>
      )}
    </div>
  );
}

/** What a real borehole crossed, in the inventory's own words. */
export function RealLog({ log }: { log: readonly LogStretch[] }) {
  if (log.length === 0) {
    return <p className="note">{t("section.noLog")}</p>;
  }
  return (
    <>
      <p>{t("composition.realLog")}</p>
      <ol className="real-log">
        {log.map((s) => (
          <li key={`${String(s.top_m)}-${String(s.bottom_m)}-${s.text}`}>
            {t("composition.depths", { from: formatNumber(s.top_m), to: metres(s.bottom_m) })} {s.text || t("composition.noText")}
          </li>
        ))}
      </ol>
    </>
  );
}

/** The groups drawn, each with whether such ground gives water. */
export function CompositionLegend({ composition }: { composition: Composition }) {
  const used = new Set(composition.columns.flatMap((c) => c?.first ?? []));
  return (
    <>
      {composition.groups
        .filter((g) => used.has(g.index))
        .map((g) => (
          <li key={g.id} data-group={g.id}>
            <svg className="swatch" viewBox={`0 0 ${String(TILE)} ${String(TILE)}`} aria-hidden="true">
              <rect width={TILE} height={TILE} fill={groupColour(g.id)} />
              <path
                d={PATTERNS[g.id] ?? ""}
                fill="none"
                stroke={g.id === "volcanic" ? "#ffffff" : "#1d232a"}
                strokeOpacity={0.6}
                strokeWidth={1.6}
                strokeLinecap="round"
              />
            </svg>
            {groupName(composition, g.index)} <span className="note">{t(`composition.water.${g.water}`)}</span>
          </li>
        ))}
    </>
  );
}

/** What the estimate rests on, how often it is right, and what it cannot tell. */
export function Foundation({ composition }: { composition: Composition }) {
  const { check, logs_used } = composition;
  const nearest = nearestLog(composition);
  const percent = (value: number) => formatNumber(value * 100, 0);
  return (
    <div className="foundation">
      <h3>{t("composition.foundation")}</h3>
      <ul>
        <li>
          {logs_used === 0 || nearest === null
            ? t("composition.mapOnly")
            : t("composition.fromLogs", { count: logs_used, nearest: metres(nearest) })}
        </li>
        <li>
          {t(logs_used === 0 ? "composition.checkedMap" : "composition.checked", {
            wells: formatNumber(check.wells),
            right: percent(check.right),
            map: percent(check.map_right),
          })}
        </li>
        {sameEverywhere(composition) && <li data-same="">{t("composition.same")}</li>}
        <li>{t("composition.notSeen")}</li>
      </ul>
    </div>
  );
}
