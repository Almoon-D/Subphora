// Copyright (c) 2026 Almoon-D. All rights reserved.
// The way to the land, while none is chosen: find the town, come close enough to see the
// parcels, tap one. Each step has the button that does it.
import type { ReactNode } from "react";

import { type MessageKey, t } from "../i18n/index.ts";
import type { NextStep, Spot } from "../map/next.ts";
import { Icon } from "../ui/Icon.tsx";

interface Props {
  next: NextStep;
  /** Whether a town or street was found, whose parcels can be shown. */
  town: string | null;
  busy: boolean;
  /** Why the device's position could not be read. */
  problem: string | null;
  onFind: () => void;
  onLocate: () => void;
  onApproach: () => void;
  onOffer: (spot: Spot) => void;
  children: ReactNode;
}

function Words({ title, text }: { title: MessageKey; text: string }) {
  return (
    <>
      <h2>{t(title)}</h2>
      <p>{text}</p>
    </>
  );
}

export function Guide({ next, town, busy, problem, onFind, onLocate, onApproach, onOffer, children }: Props) {
  return (
    <section className="guide" aria-live="polite" data-next={next.step}>
      {next.step === "looking" && (
        <>
          <h2>{t("guide.looking")}</h2>
          <p className="progress" aria-busy="true" />
        </>
      )}
      {next.step === "offer" && (
        <>
          <Words
            title={next.unreached ? "guide.unreached" : "guide.noParcel"}
            text={t(next.unreached ? "guide.unreachedText" : "guide.noParcelText")}
          />
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={() => {
              onOffer(next.spot);
            }}
          >
            {t(busy ? "next.checking" : "guide.point")}
          </button>
        </>
      )}
      {next.step === "tap" && <Words title="guide.tap" text={t("guide.tapText")} />}
      {next.step === "approach" &&
        (town ? (
          <>
            <Words title="guide.town" text={t("guide.townText", { town })} />
            <button type="button" onClick={onApproach}>
              <Icon name="parcel" />
              {t("guide.approach")}
            </button>
          </>
        ) : (
          <>
            <Words title="guide.start" text={t("guide.startText")} />
            <div className="actions">
              <button type="button" onClick={onFind}>
                <Icon name="search" />
                {t("guide.find")}
              </button>
              <button type="button" className="secondary" onClick={onLocate}>
                <Icon name="locate" />
                {t("guide.locate")}
              </button>
            </div>
            <button type="button" className="quiet" onClick={onApproach}>
              {t("guide.approach")}
            </button>
          </>
        ))}
      {problem && (
        <p className="error" role="alert">
          {problem}
        </p>
      )}
      {children}
    </section>
  );
}
