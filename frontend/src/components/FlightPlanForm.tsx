import { useEffect, useMemo, useRef, useState } from "react";
import { Controller, useFieldArray, useForm, useWatch, type Path } from "react-hook-form";
import { api } from "../api";
import { applyChanges, CASE18_INDICATORS, setCase18 } from "../amend";
import { formatHint } from "../formats";
import type { Aerodrome, Finding, FlightPlan, PlanView, ValidationResult } from "../types";
import { emptyPlan } from "../types";
import { dofToIso, isoToDof, isoToLocalInput, localInputToIso, todayUtcDof, utcLabel } from "../utc";
import { EetEditor } from "./EetEditor";
import { FindingCard } from "./FindingCard";
import { HelpButton } from "./HelpButton";

interface Props {
  operator: string;
  initial?: FlightPlan;
  planId?: string;               // plan renvoyé par l'agent AIM : resoumission
  onSubmitted: (p: PlanView) => void;
}

const pad = (fp: FlightPlan): FlightPlan => ({
  ...emptyPlan(),
  ...fp,
  filing: { ...emptyPlan().filing, ...(fp.filing ?? {}) },
  case16: { ...fp.case16, alternates: [fp.case16.alternates[0] ?? "", fp.case16.alternates[1] ?? ""] },
});

/** Indicateur d'emplacement (Doc 7910) : liste déroulante avec recherche + saisie manuelle. */
function AerodromeList({ id, q }: { id: string; q: string }) {
  const [items, setItems] = useState<Aerodrome[]>([]);
  useEffect(() => {
    const t = setTimeout(() => { api.aerodromes(q).then(setItems).catch(() => setItems([])); }, 200);
    return () => clearTimeout(t);
  }, [q]);
  return (
    <datalist id={id}>
      {items.map((a) => <option key={a.icao_code} value={a.icao_code}>{a.name} ({a.country}){a.is_open ? "" : " — FERMÉ"}</option>)}
    </datalist>
  );
}

function useSuggestions<T>(fetcher: (q: string) => Promise<T[]>, q: string) {
  const [items, setItems] = useState<T[]>([]);
  useEffect(() => {
    const t = setTimeout(() => { fetcher(q).then(setItems).catch(() => setItems([])); }, 200);
    return () => clearTimeout(t);
  }, [q, fetcher]);
  return items;
}

export function FlightPlanForm({ operator, initial, planId, onSubmitted }: Props) {
  const { register, control, reset, getValues, setValue, handleSubmit } =
    useForm<FlightPlan>({ defaultValues: pad(initial ?? emptyPlan()) });
  const items = useFieldArray({ control, name: "case18.items" });
  const values = useWatch({ control }) as FlightPlan;

  const [result, setResult] = useState<ValidationResult | null>(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [paste, setPaste] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const reqId = useRef(0);

  // Contrôle serveur en direct (non bloquant), 600 ms après la dernière frappe
  const key = JSON.stringify(values);
  useEffect(() => {
    const id = ++reqId.current;
    const t = setTimeout(async () => {
      setChecking(true);
      try {
        const r = await api.validate(getValues());
        if (id === reqId.current) { setResult(r); setError(null); }
      } catch (e) {
        if (id === reqId.current) setError((e as Error).message);
      } finally { if (id === reqId.current) setChecking(false); }
    }, 600);
    return () => clearTimeout(t);
  }, [key, getValues]);

  const typeQ = useSuggestions(api.types, values.case9?.aircraft_type ?? "");
  const opQ = useSuggestions(api.operators, (values.case7?.aircraft_id ?? "").slice(0, 3));
  const knownType = typeQ.find((t) => t.designator === values.case9?.aircraft_type);

  const byCase = useMemo(() => {
    const m: Record<string, Finding[]> = {};
    for (const f of result?.findings ?? []) (m[f.nature === "temporel" ? "temps" : f.case.split("/")[0]] ??= []).push(f);
    return m;
  }, [result]);

  const applyOption = (f: Finding, i: number) => reset(pad(applyChanges(getValues(), f.amendment.options[i].changes)));

  const c18 = values.case18?.items ?? [];
  const hasHead = c18.find((it) => it.indicator === "STS")?.value.split(/\s+/).includes("HEAD") ?? false;
  const toggleHead = (on: boolean) => {
    const cur = getValues("case18.items");
    const sts = (cur.find((it) => it.indicator === "STS")?.value ?? "").split(/\s+/).filter((x) => x && x !== "HEAD");
    setValue("filing.head_of_state", on, { shouldDirty: true });
    setValue("case18.items", setCase18(cur, "STS", (on ? ["HEAD", ...sts] : sts).join(" ")), { shouldDirty: true });
  };

  const upper = { setValueAs: (v: string) => (typeof v === "string" ? v.toUpperCase().trim() : v) };
  const field = (path: Path<FlightPlan>, label: string, opts: { list?: string; width?: string } = {}) => {
    const v = String(getValues(path) ?? "");
    const hint = formatHint(path, v);
    return (
      <label style={{ width: opts.width }}>
        <span>{label}</span>
        <input {...register(path, upper)} list={opts.list} autoComplete="off" />
        {hint && <small className="hint">{hint}</small>}
      </label>
    );
  };

  const findings = (no: string) => (byCase[no] ?? []).map((f) => (
    <FindingCard key={f.id} finding={f} mode="operator" onApply={(i) => applyOption(f, i)} />
  ));

  const section = (no: string, title: string, children: React.ReactNode, help = no) => (
    <fieldset key={no}>
      <legend>Case {no} — {title} <HelpButton caseNo={help} /></legend>
      <div className="fields">{children}</div>
      {findings(no)}
    </fieldset>
  );

  const loadMessage = async () => {
    try { reset(pad(await api.parse(paste))); setPaste(""); setError(null); }
    catch (e) { setError((e as Error).message); }
  };

  const submit = handleSubmit(async (fp) => {
    if (!operator.trim()) { setError("Indiquez votre nom en haut de page avant de soumettre."); return; }
    setSubmitting(true);
    try {
      onSubmitted(planId ? await api.resubmit(planId, operator, fp) : await api.submit(operator, fp));
    } catch (e) { setError((e as Error).message); } finally { setSubmitting(false); }
  });

  const counts = result?.counts;

  return (
    <div className="layout">
      <form className="form" onSubmit={submit}>
        <details className="paste">
          <summary>Pré-remplir depuis un message FPL</summary>
          <textarea rows={6} value={paste} onChange={(e) => setPaste(e.target.value)}
                    placeholder="(FPL-JSC522-ZG&#10;-E145/M-SBDFGHIRWXY/S&#10;…)" />
          <button type="button" onClick={loadMessage} disabled={!paste.trim()}>Charger</button>
        </details>

        <datalist id="types">{typeQ.map((t) => <option key={t.designator} value={t.designator}>{t.model}</option>)}</datalist>
        <datalist id="operators">{opQ.map((o) => <option key={o.designator} value={o.designator}>{o.name}</option>)}</datalist>
        <AerodromeList id="ad-dep" q={values.case13?.departure ?? ""} />
        <AerodromeList id="ad-dest" q={values.case16?.destination ?? ""} />
        <AerodromeList id="ad-alt1" q={values.case16?.alternates?.[0] ?? ""} />
        <AerodromeList id="ad-alt2" q={values.case16?.alternates?.[1] ?? ""} />

        <fieldset>
          <legend>Dépôt et réception (UTC)</legend>
          <div className="fields">
            <label className="check">
              <input type="checkbox" {...register("filing.same_day")} /> Vol prévu le jour même (date UTC de réception)
            </label>
            <label>
              <span>Date et heure de dépôt (UTC), si différentes de la réception</span>
              <Controller control={control} name="filing.filed_at" render={({ field: f }) => (
                <input type="datetime-local" value={isoToLocalInput(f.value)} onChange={(e) => f.onChange(localInputToIso(e.target.value))} />
              )} />
            </label>
            <div className="small muted" style={{ alignSelf: "center" }}>
              Réception : horodatée automatiquement à la soumission.<br />
              Contrôle provisoire avec la réception à {utcLabel(result?.received_at)}.
            </div>
          </div>
          {findings("temps")}
        </fieldset>

        {section("7", "Identification de l'aéronef", <>
          {field("case7.aircraft_id", "Indicatif (exploitant + n° de vol, ou immatriculation)", { list: "operators" })}
          <label className="check"><input type="checkbox" checked={values.filing?.head_of_state || hasHead} onChange={(e) => toggleHead(e.target.checked)} /> Chef d'État à bord (STS/HEAD obligatoire)</label>
        </>)}

        {section("8", "Règles de vol et type de vol", <>
          <label><span>Règles de vol</span>
            <select {...register("case8.flight_rules")}>{["I", "V", "Y", "Z"].map((x) => <option key={x}>{x}</option>)}</select></label>
          <label><span>Type de vol</span>
            <select {...register("case8.flight_type")}>{["S", "N", "G", "M", "X"].map((x) => <option key={x}>{x}</option>)}</select></label>
        </>)}

        {section("9", "Nombre, type d'aéronef, sillage", <>
          <label style={{ width: "6rem" }}><span>Nombre</span>
            <input type="number" min={1} max={99} {...register("case9.number", { setValueAs: (v) => (v === "" || v == null ? null : Number(v)) })} /></label>
          {field("case9.aircraft_type", "Type (Doc 8643)", { list: "types" })}
          <label><span>Sillage</span>
            <select {...register("case9.wake_category")}>{["L", "M", "H", "J"].map((x) => <option key={x}>{x}</option>)}</select>
            {knownType && <small className="muted">{knownType.model} — admis : {knownType.wake_categories.join(" ou ")}</small>}
          </label>
        </>)}

        {section("10a", "Équipement COM/NAV/approche et possibilités", <>
          {field("case10.equipment", "Case 10a (ex. SDFGHIRWY ; N si aucun)")}
        </>, "10")}

        {section("10b", "Équipement et possibilités de surveillance", <>
          {field("case10.surveillance", "Case 10b (ex. S, LB1D1 ; N si aucun)")}
        </>, "10")}

        {section("13", "Aérodrome de départ et heure", <>
          {field("case13.departure", "Aérodrome de départ (Doc 7910, ZZZZ ou AFIL)", { list: "ad-dep" })}
          {field("case13.eobt", "EOBT (HHMM UTC)", { width: "9rem" })}
        </>)}

        {section("15", "Vitesse, niveau, route", <>
          {field("case15.speed", "Vitesse", { width: "8rem" })}
          {field("case15.level", "Niveau", { width: "8rem" })}
          <label className="grow"><span>Route</span><textarea rows={2} {...register("case15.route", upper)} /></label>
        </>)}

        {section("16", "Destination, durée totale, dégagements à destination", <>
          {field("case16.destination", "Aérodrome de destination", { list: "ad-dest" })}
          {field("case16.total_eet", "Durée totale (HHMM)", { width: "9rem" })}
          {field("case16.alternates.0", "1er dégagement à destination", { list: "ad-alt1" })}
          {field("case16.alternates.1", "2e dégagement à destination", { list: "ad-alt2" })}
        </>)}

        {section("18", "Renseignements divers", <>
          <div className="c18">
            {items.fields.map((it, i) => {
              const ind = values.case18?.items?.[i]?.indicator;
              return (
                <div key={it.id} className="row c18-row">
                  <select {...register(`case18.items.${i}.indicator` as const)}>
                    {CASE18_INDICATORS.map((x) => <option key={x}>{x}</option>)}
                  </select>
                  {ind === "DOF" ? (
                    <Controller control={control} name={`case18.items.${i}.value` as const} render={({ field: f }) => (
                      <span className="row grow">
                        <input type="date" value={dofToIso(f.value)} onChange={(e) => f.onChange(isoToDof(e.target.value))} />
                        <code>DOF/{f.value || "……"}</code>
                        <button type="button" onClick={() => f.onChange(todayUtcDof())}>Aujourd'hui (UTC)</button>
                      </span>
                    )} />
                  ) : ind === "EET" ? (
                    <Controller control={control} name={`case18.items.${i}.value` as const} render={({ field: f }) => (
                      <EetEditor value={f.value} onChange={f.onChange} />
                    )} />
                  ) : (
                    <input className="grow" {...register(`case18.items.${i}.value` as const, upper)} />
                  )}
                  <button type="button" onClick={() => items.remove(i)} title="Retirer">×</button>
                </div>
              );
            })}
            <div className="row">
              <button type="button" onClick={() => items.append({ indicator: "REG", value: "" })}>+ Indicateur</button>
              {!c18.some((it) => it.indicator === "DOF") && <button type="button" onClick={() => items.append({ indicator: "DOF", value: "" })}>+ DOF/ (date du vol)</button>}
              {!c18.some((it) => it.indicator === "EET") && <button type="button" onClick={() => items.append({ indicator: "EET", value: "" })}>+ EET/ (FIR traversées)</button>}
            </div>
          </div>
        </>)}

        <fieldset>
          <legend>Case 19 — Renseignements complémentaires (non transmis) <HelpButton caseNo="19" /></legend>
          {values.case19 ? (
            <div className="fields">
              {field("case19.endurance", "Autonomie E/ (HHMM)", { width: "10rem" })}
              {field("case19.persons_on_board", "Personnes à bord P/", { width: "10rem" })}
              {field("case19.pilot_in_command", "Pilote commandant de bord C/")}
              {field("case19.remarks", "Remarques N/")}
              <button type="button" onClick={() => setValue("case19", null)}>Retirer la case 19</button>
            </div>
          ) : (
            <button type="button" onClick={() => setValue("case19", {
              endurance: "", persons_on_board: "", emergency_radio: [], survival_equipment: [], jackets: [],
              dinghies: "", aircraft_colour: "", remarks: "", pilot_in_command: "" })}>Ajouter la case 19</button>
          )}
          {findings("19")}
        </fieldset>

        <div className="submit-bar">
          <button type="submit" className="primary" disabled={submitting || !operator.trim()}>
            {planId ? "Resoumettre à l'agent AIM" : "Soumettre à l'agent AIM"}
          </button>
          {!operator.trim() && <span className="hint">Indiquez votre nom en haut de page.</span>}
          <span className="muted small">La soumission reste possible ; les erreurs bloquantes devront être corrigées avant l'approbation par l'agent AIM.</span>
        </div>
      </form>

      <aside className="side">
        <h3>Message FPL {checking && <span className="muted small">contrôle…</span>}</h3>
        <pre className="fpl">{result?.message ?? "…"}</pre>
        {counts && (
          <ul className="counts">
            <li className="sev-line bloquant">{counts.bloquants} bloquant(s)</li>
            <li className="sev-line erreur">{counts.erreurs} erreur(s)</li>
            <li className="sev-line avertissement">{counts.avertissements} avertissement(s)</li>
            <li className="sev-line a_verifier">{counts.a_verifier} à vérifier</li>
          </ul>
        )}
        {error && <p className="warn">{error}</p>}
      </aside>
    </div>
  );
}
