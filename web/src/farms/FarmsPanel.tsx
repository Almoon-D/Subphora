// Copyright (c) 2026 Almoon-D. All rights reserved.
// The owner's farms (decision 0050): each a name and the cadastral parcels it is made of,
// opened on the map as one area (its detailed map, legal status and report then cover
// every parcel at once); a form to make or correct one, which offers the parcel selected
// on the map; and the proposal of farms from a pasted list of references, grouped by the
// parcels that lie next to each other. Who owns a parcel is never asked or shown.
import { useEffect, useState } from "react";

import type { AreaOfInterest } from "../api.ts";
import { formatArea, formatNumber, lookup, t } from "../i18n/index.ts";
import {
  type Answer,
  deleteFarm,
  type Farm,
  farmArea,
  farmFromForm,
  fetchFarms,
  type Grouping,
  groupReferences,
  newId,
  proposedFarms,
  readReferences,
  saveFarm,
  withParcel,
} from "./farms.ts";

interface Props {
  /** The reference of the cadastral parcel selected on the map, if one is. */
  selectedReference: string | null;
  /** Show a farm on the map, as the selected area. */
  onOpen: (area: AreaOfInterest) => void;
}

type Notice = { kind: "ok"; text: string } | { kind: "error"; text: string } | null;

function failureText(answer: Extract<Answer<unknown>, { ok: false }>): string {
  if (answer.failure === "parcel_failed" && answer.reference) {
    const why = lookup(`farms.lookup.${answer.lookup ?? ""}`, t("farms.error.unexpected"));
    return t("farms.parcelFailed", { reference: answer.reference, why });
  }
  const reason = lookup(`farms.error.${answer.failure}`, t("farms.error.unexpected"));
  return answer.reference ? `${reason} (${answer.reference})` : reason;
}

function parcelsText(count: number): string {
  return count === 1 ? t("farms.oneParcel") : t("farms.parcels", { count });
}

interface Form {
  id: string | null;
  name: string;
  references: string;
}

const EMPTY: Form = { id: null, name: "", references: "" };

function FarmForm({
  form,
  selectedReference,
  onForm,
  onSubmit,
  onCancel,
}: {
  form: Form;
  selectedReference: string | null;
  onForm: (form: Form) => void;
  onSubmit: () => void;
  onCancel: () => void;
}) {
  const listed = readReferences(form.references).references;
  const offer = selectedReference && !listed.includes(selectedReference) ? selectedReference : null;
  return (
    <form
      className="farm-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <h3>{form.id ? t("farms.editHeading") : t("farms.newHeading")}</h3>
      <label>
        {t("farms.name")}
        <input
          value={form.name}
          placeholder={t("farms.namePlaceholder")}
          onChange={(event) => {
            onForm({ ...form, name: event.target.value });
          }}
        />
      </label>
      <label>
        {t("farms.references")}
        <textarea
          rows={4}
          spellCheck={false}
          value={form.references}
          placeholder={t("farms.referencesPlaceholder")}
          onChange={(event) => {
            onForm({ ...form, references: event.target.value });
          }}
        />
      </label>
      <p className="note">{t("farms.referencesHint", { count: listed.length })}</p>
      <div className="draw-row">
        {offer && (
          <button
            type="button"
            className="secondary"
            onClick={() => {
              const joined = form.references.trim() ? `${form.references.trim()}\n${offer}` : offer;
              onForm({ ...form, references: joined });
            }}
          >
            {t("farms.addSelected", { reference: offer })}
          </button>
        )}
        <button type="submit">{t("farms.save")}</button>
        {(form.id || form.name || form.references) && (
          <button type="button" className="secondary" onClick={onCancel}>
            {t("farms.cancel")}
          </button>
        )}
      </div>
    </form>
  );
}

function Proposal({
  grouping,
  farms,
  onName,
  onSave,
}: {
  grouping: Grouping;
  farms: Farm[];
  onName: (index: number, name: string) => void;
  onSave: (farm: Farm) => void;
}) {
  return (
    <div className="farm-proposal">
      <p className="note">{t("farms.groupBasis", { gap: formatNumber(grouping.gap_m) })}</p>
      {grouping.groups.length === 0 && <p className="note">{t("farms.groupNone")}</p>}
      <ol>
        {grouping.groups.map((group, index) => {
          const farm = farms[index];
          if (!farm) {
            return null;
          }
          return (
            <li key={farm.id} data-farm-group={index}>
              <label>
                {t("farms.name")}
                <input
                  value={farm.name}
                  onChange={(event) => {
                    onName(index, event.target.value);
                  }}
                />
              </label>
              <p className="note">
                {t("farms.groupSummary", {
                  parcels: parcelsText(group.references.length),
                  area: formatArea(group.area_m2),
                  places: group.municipalities.join(", "),
                })}
              </p>
              <p className="note references">{group.references.join(" · ")}</p>
              <button
                type="button"
                onClick={() => {
                  onSave(farm);
                }}
              >
                {t("farms.saveGroup")}
              </button>
            </li>
          );
        })}
      </ol>
      {grouping.unresolved.length > 0 && (
        <>
          <p className="note">{t("farms.unresolved")}</p>
          <ul>
            {grouping.unresolved.map((item) => (
              <li key={item.reference} data-unresolved={item.failure}>
                {item.reference}: {lookup(`farms.lookup.${item.failure}`, item.detail)}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export function FarmsPanel({ selectedReference, onOpen }: Props) {
  const [farms, setFarms] = useState<Answer<{ farms: Farm[] }> | null>(null);
  const [version, setVersion] = useState(0);
  const [form, setForm] = useState<Form>(EMPTY);
  const [notice, setNotice] = useState<Notice>(null);
  const [opening, setOpening] = useState<string | null>(null);
  const [pasted, setPasted] = useState("");
  const [grouping, setGrouping] = useState<Grouping | null>(null);
  const [proposed, setProposed] = useState<Farm[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const run = { live: true };
    void fetchFarms().then((answer) => {
      if (run.live) {
        setFarms(answer);
      }
    });
    return () => {
      run.live = false;
    };
  }, [version]);

  const known = farms?.ok ? farms.body.farms : [];

  async function store(farm: Farm, done: string): Promise<boolean> {
    const answer = await saveFarm(farm);
    if (!answer.ok) {
      setNotice({ kind: "error", text: failureText(answer) });
      return false;
    }
    setNotice({ kind: "ok", text: done });
    setVersion((v) => v + 1);
    return true;
  }

  async function submit() {
    const made = farmFromForm(form.id ?? newId(), form.name, form.references);
    if (!made.ok) {
      const text =
        made.problem === "name"
          ? t("farms.problem.name")
          : made.rejected.length > 0
            ? t("farms.problem.rejected", { pieces: made.rejected.join(", ") })
            : t("farms.problem.references");
      setNotice({ kind: "error", text });
      return;
    }
    if (await store(made.farm, t("farms.saved", { name: made.farm.name }))) {
      setForm(EMPTY);
    }
  }

  async function open(farm: Farm) {
    setOpening(farm.id);
    const answer = await farmArea(farm.id);
    setOpening(null);
    if (answer.ok) {
      setNotice(null);
      onOpen(answer.body);
    } else {
      setNotice({ kind: "error", text: failureText(answer) });
    }
  }

  async function group() {
    const { references, rejected } = readReferences(pasted);
    if (references.length === 0) {
      setNotice({ kind: "error", text: t("farms.problem.references") });
      return;
    }
    setBusy(true);
    setNotice(rejected.length > 0 ? { kind: "error", text: t("farms.problem.rejected", { pieces: rejected.join(", ") }) } : null);
    const answer = await groupReferences(references);
    setBusy(false);
    if (!answer.ok) {
      setNotice({ kind: "error", text: failureText(answer) });
      return;
    }
    setGrouping(answer.body);
    setProposed(proposedFarms(answer.body, known.map((f) => f.name), t("farms.defaultName")));
  }

  return (
    <section className="farms" aria-labelledby="farms-heading">
      <h2 id="farms-heading">{t("farms.heading")}</h2>
      <p className="note">{t("farms.intro")}</p>
      {farms === null && <p className="note">{t("farms.loading")}</p>}
      {farms && !farms.ok && (
        <p className="error" data-farms-failure={farms.failure}>
          {failureText(farms)}
        </p>
      )}
      {farms?.ok && known.length === 0 && <p className="note">{t("farms.empty")}</p>}
      {known.length > 0 && (
        <ul className="farm-list">
          {known.map((farm) => (
            <li key={farm.id} data-farm={farm.name}>
              <strong>{farm.name}</strong>{" "}
              <span className="note">{parcelsText(farm.references.length)}</span>
              <div className="draw-row">
                <button
                  type="button"
                  disabled={opening !== null}
                  onClick={() => {
                    void open(farm);
                  }}
                >
                  {opening === farm.id ? t("farms.opening") : t("farms.open")}
                </button>
                {selectedReference && !farm.references.includes(selectedReference) && (
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => {
                      void store(
                        withParcel(farm, selectedReference),
                        t("farms.added", { reference: selectedReference, name: farm.name }),
                      );
                    }}
                  >
                    {t("farms.addSelected", { reference: selectedReference })}
                  </button>
                )}
                <button
                  type="button"
                  className="secondary"
                  onClick={() => {
                    setForm({ id: farm.id, name: farm.name, references: farm.references.join("\n") });
                  }}
                >
                  {t("farms.edit")}
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => {
                    void deleteFarm(farm.id).then((answer) => {
                      if (answer.ok) {
                        setNotice({ kind: "ok", text: t("farms.deleted", { name: farm.name }) });
                        setVersion((v) => v + 1);
                      } else {
                        setNotice({ kind: "error", text: failureText(answer) });
                      }
                    });
                  }}
                >
                  {t("farms.delete")}
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      {notice && (
        <p className={notice.kind === "ok" ? "note" : "error"} role={notice.kind === "ok" ? "status" : "alert"}>
          {notice.text}
        </p>
      )}
      <FarmForm
        form={form}
        selectedReference={selectedReference}
        onForm={setForm}
        onSubmit={() => {
          void submit();
        }}
        onCancel={() => {
          setForm(EMPTY);
        }}
      />
      <h3>{t("farms.groupHeading")}</h3>
      <p className="note">{t("farms.groupHint")}</p>
      <label>
        {t("farms.references")}
        <textarea
          rows={5}
          spellCheck={false}
          value={pasted}
          placeholder={t("farms.referencesPlaceholder")}
          onChange={(event) => {
            setPasted(event.target.value);
          }}
        />
      </label>
      <button
        type="button"
        className="secondary"
        disabled={busy}
        onClick={() => {
          void group();
        }}
      >
        {busy ? t("farms.grouping") : t("farms.group")}
      </button>
      {grouping && (
        <Proposal
          grouping={grouping}
          farms={proposed}
          onName={(index, name) => {
            setProposed((current) => current.map((farm, i) => (i === index ? { ...farm, name } : farm)));
          }}
          onSave={(farm) => {
            const name = farm.name.trim();
            if (name === "") {
              setNotice({ kind: "error", text: t("farms.problem.name") });
              return;
            }
            void store({ ...farm, name }, t("farms.saved", { name })).then((saved) => {
              if (saved) {
                const index = proposed.findIndex((f) => f.id === farm.id);
                setProposed((current) => current.filter((f) => f.id !== farm.id));
                setGrouping((current) =>
                  current && { ...current, groups: current.groups.filter((_g, i) => i !== index) },
                );
              }
            });
          }}
        />
      )}
    </section>
  );
}
