// Copyright (c) 2026 Almoon-D. All rights reserved.
// The search over the map: one line that takes a town, an address, a reference or
// coordinates; what can be typed, while it is empty and being used; the readings to choose
// from when the text has several; and why a search found nothing.
import { type RefObject, type SubmitEvent, useState } from "react";

import type { Interpretation } from "../api.ts";
import { t } from "../i18n/index.ts";
import { Icon } from "../ui/Icon.tsx";
import { interpretationText } from "./areas.ts";

export type Search =
  | { state: "idle" }
  | { state: "searching" }
  | { state: "choosing"; interpretations: Interpretation[] }
  | { state: "failed"; message: string };

interface Props {
  search: Search;
  input: RefObject<HTMLInputElement | null>;
  onSearch: (text: string) => void;
  onChoose: (reading: Interpretation) => void;
  onDismiss: () => void;
  onMenu: () => void;
  /** Field records not sent yet, marked on the menu's button. */
  unsynced: number;
}

export function SearchBar({ search, input, onSearch, onChoose, onDismiss, onMenu, unsynced }: Props) {
  const [query, setQuery] = useState("");
  const [focused, setFocused] = useState(false);
  const searching = search.state === "searching";

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    // The phone's keyboard goes away, and the map is seen.
    input.current?.blur();
    onSearch(query);
  }

  return (
    <div className="search">
      <form role="search" className="search-bar" onSubmit={submit}>
        <button type="submit" className="bare" aria-label={t("search.submit")} disabled={searching}>
          <Icon name="search" />
        </button>
        <label htmlFor="search" className="visually-hidden">
          {t("search.label")}
        </label>
        <input
          ref={input}
          id="search"
          name="search"
          enterKeyHint="search"
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          placeholder={t("search.placeholder")}
          aria-describedby="search-hint"
          value={query}
          onFocus={() => {
            setFocused(true);
          }}
          onBlur={() => {
            setFocused(false);
          }}
          onChange={(event) => {
            setQuery(event.target.value);
          }}
        />
        {query !== "" && (
          <button
            type="button"
            className="bare"
            aria-label={t("search.clear")}
            onClick={() => {
              setQuery("");
              onDismiss();
              input.current?.focus();
            }}
          >
            <Icon name="close" />
          </button>
        )}
        <button type="button" className="bare menu-button" aria-label={t("menu.open")} data-unsynced={unsynced} onClick={onMenu}>
          <Icon name="menu" />
        </button>
      </form>
      {searching && (
        <p className="search-card" role="status">
          {t("search.searching")}
        </p>
      )}
      <div id="search-hint" className="search-card" hidden={!focused || query !== "" || search.state !== "idle"}>
        <p>{t("search.hint")}</p>
        <ul className="examples">
          <li>{t("search.example.town")}</li>
          <li>{t("search.example.cadastral")}</li>
          <li>{t("search.example.sigpac")}</li>
          <li>{t("search.example.coordinates")}</li>
        </ul>
      </div>
      {search.state === "choosing" && (
        <section className="search-card choices" aria-labelledby="choices-heading">
          <h2 id="choices-heading">{t("choice.heading")}</h2>
          <ul className="rows">
            {search.interpretations.map((reading) => (
              <li key={reading.resolve}>
                <button
                  type="button"
                  className="row"
                  onClick={() => {
                    onChoose(reading);
                  }}
                >
                  <span className="row-text">{interpretationText(reading)}</span>
                  <Icon name="next" />
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className="quiet" onClick={onDismiss}>
            {t("choice.cancel")}
          </button>
        </section>
      )}
      {search.state === "failed" && (
        <div className="search-card failed">
          <p className="error" role="alert">
            {search.message}
          </p>
          <button type="button" className="bare" aria-label={t("search.dismiss")} onClick={onDismiss}>
            <Icon name="close" />
          </button>
        </div>
      )}
    </div>
  );
}
