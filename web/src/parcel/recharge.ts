// Copyright (c) 2026 Almoon-D. All rights reserved.
// How much rain soaks down under the land in a year (decision 0076), as the sentences that say
// it: the mean, a dry year and how many are good; how far to trust it; that it is no permit.
import type { AreaRecharge } from "../api.ts";
import { formatAreaShort, formatNumber, t } from "../i18n/index.ts";
import { outOfTen } from "../section/composition.ts";

/** Two figures that count: the model tells no more. */
export const roughly = (value: number) => formatNumber(Number(value.toPrecision(2)));
const EVERY_PART = 0.995;

export interface RechargeLines {
  lead: string;
  facts: string[];
  /** What the words mean and where it comes from. */
  basis: string[];
}

export function rechargeLines(recharge: AreaRecharge, areaM2: number): RechargeLines {
  const { margin, source } = recharge;
  if (recharge.state === "unknown" || margin === null || source === null) {
    return { lead: t(`recharge.unknown.${recharge.reason ?? "not_computed"}`), facts: [], basis: [] };
  }
  const mean = recharge.mean_m3 ?? 0;
  const dry = recharge.dry_m3 ?? 0;
  const counted = recharge.counted_share ?? 1;
  return {
    lead: t("recharge.lead", {
      area: formatAreaShort(areaM2),
      mean: roughly(mean),
      dry: dry < 1 ? t("recharge.dryNone") : t("recharge.dry", { dry: roughly(dry) }),
      good: outOfTen(recharge.good_share ?? 0),
    }),
    facts: [
      t("recharge.range", {
        low: roughly(mean / margin.factor),
        high: roughly(mean * margin.factor),
        right: outOfTen(margin.holds),
      }),
      ...(counted < EVERY_PART ? [t("recharge.part", { share: `${formatNumber(counted * 100)} %` })] : []),
      t("recharge.notPermit"),
    ],
    basis: [
      t("recharge.words", { every: formatNumber(1 / (recharge.dry_share ?? 1)) }),
      t("recharge.basis", {
        from: String(recharge.from_year ?? ""),
        to: String(recharge.to_year ?? ""),
        cell: formatNumber(source.detail.cell_m ?? 0),
        mm: formatNumber(recharge.mean_mm ?? 0),
      }),
      t("recharge.source", { attribution: source.attribution }),
    ],
  };
}
