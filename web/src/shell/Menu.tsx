// Copyright (c) 2026 Almoon-D. All rights reserved.
// The menu: everything beyond the main way (find the land, ask where to drill), one line
// each with what it is for; and the header of each of its pages, with the way back.
import type { ReactNode } from "react";

import { t } from "../i18n/index.ts";
import { Icon, type IconName } from "../ui/Icon.tsx";

/** The pages the menu opens in the sheet. */
export const PAGES = ["lands", "farms", "wells", "packs", "layers"] as const;
export type Page = (typeof PAGES)[number] | "menu";

const PAGE_ICONS: Record<(typeof PAGES)[number], IconName> = {
  lands: "lands",
  farms: "farm",
  wells: "well",
  packs: "offline",
  layers: "layers",
};

function Row({ icon, title, hint, onClick }: { icon: IconName; title: string; hint: string; onClick: () => void }) {
  return (
    <li>
      <button type="button" className="row" onClick={onClick}>
        <span className="row-icon">
          <Icon name={icon} />
        </span>
        <span className="row-text">
          <strong>{title}</strong>
          <span className="note">{hint}</span>
        </span>
        <Icon name="next" />
      </button>
    </li>
  );
}

interface MenuProps {
  onPage: (page: Page) => void;
  onField: () => void;
  onDraw: (mode: "point" | "polygon" | "line") => void;
  /** Field records on the device that the server does not have yet. */
  unsynced: number;
}

export function Menu({ onPage, onField, onDraw, unsynced }: MenuProps) {
  return (
    <>
      <ul className="rows">
        <Row
          icon="boot"
          title={t("field.enter")}
          hint={unsynced > 0 ? t("menu.fieldUnsynced", { count: unsynced }) : t("menu.fieldHint")}
          onClick={onField}
        />
        {PAGES.map((page) => (
          <Row
            key={page}
            icon={PAGE_ICONS[page]}
            title={t(`menu.${page}`)}
            hint={t(`menu.${page}Hint`)}
            onClick={() => {
              onPage(page);
            }}
          />
        ))}
      </ul>
      <h3>{t("menu.drawHeading")}</h3>
      <ul className="rows">
        {(["polygon", "point", "line"] as const).map((mode) => (
          <Row
            key={mode}
            icon={mode === "line" ? "section" : "draw"}
            title={t(`draw.${mode}`)}
            hint={t(`menu.draw.${mode}`)}
            onClick={() => {
              onDraw(mode);
            }}
          />
        ))}
      </ul>
    </>
  );
}

/** One page of the menu, kept while hidden: what was half typed is there on coming back. */
export function PageView({
  page,
  current,
  title,
  headed = false,
  onBack,
  onClose,
  children,
}: {
  page: Page;
  current: Page | null;
  title: string;
  /** Whether what it holds has its own heading, which screen readers get instead. */
  headed?: boolean;
  /** To the menu; null on the menu itself. */
  onBack: (() => void) | null;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <div className="page" data-page={page} hidden={current !== page}>
      <header className="page-header">
        {onBack && (
          <button type="button" className="bare" aria-label={t("menu.back")} onClick={onBack}>
            <Icon name="back" />
          </button>
        )}
        {headed ? (
          <p className="page-title" aria-hidden="true">
            {title}
          </p>
        ) : (
          <h2 className="page-title">{title}</h2>
        )}
        <button type="button" className="bare" aria-label={t("menu.close")} onClick={onClose}>
          <Icon name="close" />
        </button>
      </header>
      {children}
    </div>
  );
}
