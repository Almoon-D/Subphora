// Copyright (c) 2026 Almoon-D. All rights reserved.
// The sheet over the map. On a phone it comes up from the bottom and stops at three heights:
// its first lines, as much as it needs up to half the screen, or nearly all of it; the
// handle drags it, and a tap on the handle moves it on. On a wide screen it is a column on
// the left and has no handle (styles.css).
import { type PointerEvent, type ReactNode, useLayoutEffect, useRef } from "react";

import { t } from "../i18n/index.ts";

export type Snap = "peek" | "half" | "full";

const ORDER: readonly Snap[] = ["peek", "half", "full"];
// A finger that moved less than this, in pixels, tapped the handle.
const TAP_PX = 6;

/** The height a drag was let go at, as the nearest stop. Heights are shares of the screen. */
export function nearestSnap(share: number): Snap {
  if (share < 0.28) {
    return "peek";
  }
  return share < 0.66 ? "half" : "full";
}

interface Props {
  snap: Snap;
  onSnap: (snap: Snap) => void;
  /** What the sheet shows, so that a new page or land starts at its top. */
  contentKey: string;
  children: ReactNode;
}

export function Sheet({ snap, onSnap, contentKey, children }: Props) {
  const sheet = useRef<HTMLElement>(null);
  const body = useRef<HTMLDivElement>(null);
  const drag = useRef<{ y: number; height: number; moved: boolean } | null>(null);

  useLayoutEffect(() => {
    body.current?.scrollTo({ top: 0 });
  }, [contentKey]);

  // The map keeps its credits above the sheet, whatever its height (styles.css).
  useLayoutEffect(() => {
    const element = sheet.current;
    const app = element?.parentElement;
    if (!element || !app) {
      return;
    }
    const observer = new ResizeObserver(() => {
      app.style.setProperty("--sheet-height", `${String(Math.round(element.offsetHeight))}px`);
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, []);

  function onDown(event: PointerEvent<HTMLButtonElement>) {
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { y: event.clientY, height: sheet.current?.offsetHeight ?? 0, moved: false };
  }

  function onMove(event: PointerEvent<HTMLButtonElement>) {
    const held = drag.current;
    if (!held || !sheet.current) {
      return;
    }
    const by = held.y - event.clientY;
    held.moved ||= Math.abs(by) > TAP_PX;
    if (held.moved) {
      sheet.current.style.height = `${String(held.height + by)}px`;
      sheet.current.style.maxHeight = "none";
    }
  }

  function onUp() {
    const element = sheet.current;
    const held = drag.current;
    if (!element || !held?.moved) {
      return;
    }
    const share = element.offsetHeight / window.innerHeight;
    element.style.removeProperty("height");
    element.style.removeProperty("max-height");
    onSnap(nearestSnap(share));
  }

  return (
    <aside ref={sheet} className="sheet" data-snap={snap}>
      <button
        type="button"
        className="sheet-handle"
        aria-label={t(snap === "full" ? "sheet.less" : "sheet.more")}
        onPointerDown={onDown}
        onPointerMove={onMove}
        onPointerUp={onUp}
        onPointerCancel={onUp}
        onClick={() => {
          // The click that ends a drag is not a tap.
          if (!drag.current?.moved) {
            onSnap(ORDER[ORDER.indexOf(snap) + 1] ?? "half");
          }
          drag.current = null;
        }}
      />
      <div ref={body} className="sheet-body">
        {children}
      </div>
    </aside>
  );
}
