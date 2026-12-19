import type React from "react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { applyChanges, sortCase18 } from "../amend";
import {
  CODES_10A, CODES_10B, JACKETS19, LEVEL_UNITS, PBN, PER, RADIO19, RULES8, SPEED_UNITS, STS, SURVIVAL19, TYPE8, WAKE,
} from "../codes";
import { GENERIC_C18 } from "../fieldHelp";
import { formatHint } from "../formats";
import type { Aerodrome, AircraftType, Finding, FlightPlan, Operator, PlanView, ValidationResult } from "../types";
import { CONTROL_LABEL, controlStatus, emptyCase19, emptyPlan } from "../types";
import { dofToIso, isoToDof, todayUtcDof, utcLabel } from "../utc";
import { DurationInput } from "./DurationInput";
import { EetEditor } from "./EetEditor";
import { FindingCard } from "./FindingCard";
import { CodeChecklist, Collapsible, Field, Segmented } from "./ui";

interface Props {
  operator: string;
  initial?: FlightPlan;
  planId?: string;               // plan renvoyé par l'agent AIM : resoumission
  onSubmitted: (p: PlanView) => void;
}

const AIRCRAFT_18 = ["PBN", "NAV", "COM", "DAT", "SUR", "REG", "SEL", "TYP", "CODE", "PER", "OPR"];
const FLIGHT_18 = ["STS", "DOF", "DEP", "DEST", "EET", "DLE", "ALTN", "RALT", "TALT", "RIF", "ORGN", "RMK"];
const NAMED_18 = new Set([...AIRCRAFT_18, ...FLIGHT_18]);

const pad = (fp: FlightPlan): FlightPlan => ({
  ...emptyPlan(), ...fp,
  filing: { ...emptyPlan().filing, ...(fp.filing ?? {}) },
  case16: { ...fp.case16, alternates: [fp.case16.alternates[0] ?? "", fp.case16.alternates[1] ?? ""] },
  case19: { ...emptyCase19(), ...(fp.case19 ?? {}) },
});
const up = (v: string) => v.toUpperCase();

function useList<T>(fetcher: (q: string) => Promise<T[]>, q: string) {
  const [items, setItems] = useState<T[]>([]);
  useEffect(() => {
    const t = setTimeout(() => { fetcher(q).then(setItems).catch(() => setItems([])); }, 200);
    return () => clearTimeout(t);
  }, [q, fetcher]);
  return items;
}

/** Indicateur d'emplacement : recherche dans la liste locale (tous pays) + saisie manuelle libre. */
function AerodromeInput({ id, value, onChange, placeholder }: { id: string; value: string; onChange: (v: string) => void; placeholder?: string }) {
  const items = useList<Aerodrome>(api.aerodromes, value);
  const known = items.find((a) => a.icao_code === value);
  return (
    <>
      <input id={id} list={`${id}-list`} value={value} autoComplete="off" placeholder={placeholder ?? "Rechercher ou saisir (ex. FCBB)"}
             onChange={(e) => onChange(up(e.target.value))} />
      <datalist id={`${id}-list`}>
        {items.map((a) => <option key={a.icao_code} value={a.icao_code}>{a.name} ({a.country}){a.is_open ? "" : " — FERMÉ"}</option>)}
      </datalist>
      {known && <small className="muted">{known.name} ({known.country}){known.is_open ? "" : ` — ${known.status_reason ?? "fermé"}`}</small>}
    </>
  );
}

export function FlightPlanForm({ operator, initial, planId, onSubmitted }: Props) {
  const [fp, setFp] = useState<FlightPlan>(() => pad(initial ?? emptyPlan()));
  const [step, setStep] = useState<"saisie" | "recap">("saisie");
  const [result, setResult] = useState<ValidationResult | null>(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [paste, setPaste] = useState("");
  const [showPaste, setShowPaste] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const reqId = useRef(0);

  // Contrôle serveur en direct (non bloquant), 600 ms après la dernière frappe
  const key = JSON.stringify(fp);
  useEffect(() => {
    const id = ++reqId.current;
    const t = setTimeout(async () => {
      setChecking(true);
      try {
        const r = await api.validate(fp);
        if (id === reqId.current) { setResult(r); setError(null); }
      } catch (e) {
        if (id === reqId.current) { setResult(null); setError((e as Error).message); }
      } finally { if (id === reqId.current) setChecking(false); }
    }, 600);
    return () => clearTimeout(t);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  // --------------------------------------------------------------- accès aux valeurs
  const set = <K extends keyof FlightPlan>(c: K, patch: Partial<NonNullable<FlightPlan[K]>>) =>
    setFp((p) => ({ ...p, [c]: { ...(p[c] as object), ...patch } }));
  const get18 = (ind: string) => fp.case18.items.find((it) => it.indicator === ind)?.value ?? "";
  const set18 = (ind: string, value: string) => setFp((p) => {
    const items = p.case18.items;
    const next = items.some((it) => it.indicator === ind)
      ? items.map((it) => (it.indicator === ind ? { ...it, value } : it)).filter((it) => it.indicator !== ind || it.value !== "")
      : value === "" ? items : [...items, { indicator: ind, value }];
    return { ...p, case18: { items: sortCase18(next) } };
  });
  const c19 = fp.case19 ?? emptyCase19();
  const set19 = (patch: Partial<typeof c19>) => setFp((p) => ({ ...p, case19: { ...(p.case19 ?? emptyCase19()), ...patch } }));

  const types = useList<AircraftType>(api.types, fp.case9.aircraft_type);
  const ops = useList<Operator>(api.operators, fp.case7.aircraft_id.slice(0, 3));
  const knownType = types.find((t) => t.designator === fp.case9.aircraft_type);

  // --------------------------------------------------------------- anomalies par champ
  const findings = result?.findings ?? [];
  const at = (...paths: string[]) => findings.filter((f) => paths.includes(f.field));
  const SHOWN = useMemo(() => new Set([
    "case7.aircraft_id", "case9.number", "case9.aircraft_type", "case9.wake_category", "case10.equipment",
    "case10.surveillance", "case8.flight_rules", "case8.flight_type", "case13.departure", "case13.eobt",
    "filing.same_day", "case15.speed", "case15.level", "case15.route", "case16.destination", "case16.total_eet",
    "case16", "case19.endurance", "case18",
    ...[...NAMED_18].map((i) => `case18.${i}`),
    ...fp.case18.items.map((it) => `case18.${it.indicator}`),
  ]), [fp.case18.items]);
  const others = findings.filter((f) => !SHOWN.has(f.field));

  const apply = (f: Finding, i: number) => setFp(pad(applyChanges(fp, f.amendment.options[i].changes)));
  const F = (paths: string[]) => ({ findings: at(...paths), onApply: apply });
  /** Pastille d'un bloc replié : ses anomalies restent visibles même fermé. */
  const count = (paths: string[], extra?: React.ReactNode) => {
    const n = at(...paths);
    return <>{extra}{n.length > 0 && <span className={`count-badge ${n[0].severity}`}>{n.length} anomalie{n.length > 1 ? "s" : ""}</span>}</>;
  };

  // --------------------------------------------------------------- champs composés
  const speed = /^([NKM])(.*)$/.exec(fp.case15.speed) ?? [fp.case15.speed, "", fp.case15.speed];
  const levelVfr = fp.case15.level === "VFR";
  const level = levelVfr ? ["VFR", "VFR", ""] : /^([FSAM])(.*)$/.exec(fp.case15.level) ?? [fp.case15.level, "", fp.case15.level];
  const dle = /^(.*?)(\d{3,4})$/.exec(get18("DLE")) ?? [get18("DLE"), get18("DLE"), ""];
  const dof = get18("DOF");
  const dofIso = dofToIso(dof);
  const sts = get18("STS").split(/\s+/).filter(Boolean);
  const headChecked = fp.filing.head_of_state;
  const otherItems = fp.case18.items.map((it, i) => ({ ...it, i })).filter((it) => !NAMED_18.has(it.indicator));

  const text18 = (ind: string, label: string, opts: { area?: boolean } = {}) => (
    <Field key={ind} label={`${ind}/ — ${label}`} help={ind} {...F([`case18.${ind}`])}>
      {opts.area
        ? <textarea rows={2} value={get18(ind)} onChange={(e) => set18(ind, up(e.target.value))} />
        : <input value={get18(ind)} onChange={(e) => set18(ind, up(e.target.value))} />}
      {!opts.area && GENERIC_C18[ind] && <small className="muted">{GENERIC_C18[ind]}</small>}
    </Field>
  );

  const loadMessage = async () => {
    try { setFp(pad(await api.parse(paste))); setPaste(""); setShowPaste(false); setError(null); }
    catch (e) { setError((e as Error).message); }
  };

  const submit = async () => {
    if (!operator.trim()) { setError("Indiquez votre nom en haut de page avant de soumettre."); return; }
    setSubmitting(true);
    try { onSubmitted(planId ? await api.resubmit(planId, operator, fp) : await api.submit(operator, fp)); }
    catch (e) { setError((e as Error).message); } finally { setSubmitting(false); }
  };

  const counts = result?.counts;
  const status = controlStatus(findings);
  // Indication de format pendant la frappe, masquée dès que le serveur signale une anomalie sur ce champ
  const hint = (path: string, v: string) => {
    const h = formatHint(path, v);
    return h && !at(path).length ? <small className="hint">Format attendu : {h}</small> : null;
  };

  const side = (
    <aside className="side">
      <div className="side-block">
        <div className="muted small">Statut du contrôle automatique {checking && "· contrôle…"}</div>
        {result && !error
          ? <div className={`control ${status}`}>{CONTROL_LABEL[status]}</div>
          : <div className="control erreurs">{error ? "Contrôle impossible" : "Contrôle en attente"}</div>}
        <div className="muted small">Ce statut n'est pas une décision : seul l'agent AIM approuve.</div>
        {counts && (
          <ul className="counts">
            <li className="sev-line bloquant">{counts.bloquants} bloquant(s)</li>
            <li className="sev-line erreur">{counts.erreurs} erreur(s)</li>
            <li className="sev-line avertissement">{counts.avertissements} avertissement(s)</li>
            <li className="sev-line a_verifier">{counts.a_verifier} à vérifier</li>
          </ul>
        )}
      </div>
      <h3>Message FPL</h3>
      <pre className="fpl">{result?.message ?? "…"}</pre>
      <div className="muted small">Réception provisoire : {utcLabel(result?.received_at)} (horodatée à la soumission)</div>
      {others.length > 0 && (
        <div className="side-block">
          <h4>Autres anomalies</h4>
          {others.map((f) => <FindingCard key={f.id} finding={f} mode="operator" onApply={(i) => apply(f, i)} />)}
        </div>
      )}
      {error && <p className="warn">{error} — le contrôle reprendra à la prochaine modification.</p>}
    </aside>
  );

  // ================================================================= récapitulatif
  if (step === "recap") {
    const row = (label: string, v: string | number | null | undefined) => (
      <tr><th>{label}</th><td><code>{v === "" || v == null ? "—" : String(v)}</code></td></tr>
    );
    return (
      <div className="layout">
        <div className="form">
          <section className="panel">
            <h2>Récapitulatif avant soumission</h2>
            <p className="muted">Les valeurs sont transmises telles que saisies ; l'agent AIM accepte ou refuse chaque proposition de correction.</p>
            <h3 className="section-title">Aéronef</h3>
            <table className="recap"><tbody>
              {row("7. Identification", fp.case7.aircraft_id)}
              {row("9. Nombre / type / sillage", `${fp.case9.number ?? 1} × ${fp.case9.aircraft_type} / ${fp.case9.wake_category}`)}
              {row("10a. COM/NAV/APP", fp.case10.equipment)}
              {row("10b. Surveillance", fp.case10.surveillance)}
              {row("19. Couleurs et marques", c19.aircraft_colour)}
              {row("19. Pilote commandant de bord", c19.pilot_in_command)}
            </tbody></table>
            <h3 className="section-title">Vol</h3>
            <table className="recap"><tbody>
              {row("8. Règles / type", `${fp.case8.flight_rules} / ${fp.case8.flight_type}`)}
              {row("13. Départ / EOBT", `${fp.case13.departure} ${fp.case13.eobt} UTC`)}
              {row("Date du vol (DOF/)", dof || (fp.filing.same_day ? "jour de réception (UTC)" : "non renseignée : convention à confirmer"))}
              {row("15. Vitesse / niveau", `${fp.case15.speed} ${fp.case15.level}`)}
              {row("15. Route", fp.case15.route)}
              {row("16. Destination / durée", `${fp.case16.destination} ${fp.case16.total_eet}`)}
              {row("16. Dégagements", fp.case16.alternates.filter(Boolean).join(" "))}
              {row("18. Renseignements divers", fp.case18.items.filter((it) => it.value).map((it) => `${it.indicator}/${it.value}`).join(" "))}
              {row("19. Autonomie / personnes", `${c19.endurance || "—"} / ${c19.persons_on_board || "—"}`)}
            </tbody></table>
            {counts && counts.bloquants > 0 && (
              <p className="warn small">{counts.bloquants} anomalie(s) bloquante(s) : la soumission reste possible ; l'approbation sera suspendue jusqu'à correction ou arbitrage documenté par l'agent AIM.</p>
            )}
            <div className="actions">
              <button type="button" className="secondary" onClick={() => setStep("saisie")}>Modifier</button>
              <button type="button" className="primary" disabled={submitting || !operator.trim()} onClick={submit}>
                {planId ? "Resoumettre à l'agent AIM" : "Soumettre à l'agent AIM"}
              </button>
              {!operator.trim() && <span className="hint">Indiquez votre nom en haut de page.</span>}
            </div>
          </section>
        </div>
        {side}
      </div>
    );
  }

  // ================================================================= saisie
  return (
    <div className="layout">
      <form className="form" onSubmit={(e) => { e.preventDefault(); setStep("recap"); }}>
        <div className="toolbar">
          <button type="button" className="pill" onClick={() => setShowPaste(!showPaste)}>Charger un message FPL</button>
          <span className="muted small">Les champs marqués <span className="req">*</span> sont obligatoires.</span>
        </div>
        {showPaste && (
          <div className="panel">
            <textarea rows={6} value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="(FPL-JSC522-ZG&#10;-E145/M-SBDFGHIRWXY/S&#10;…)" />
            <button type="button" className="primary" onClick={loadMessage} disabled={!paste.trim()}>Charger</button>
          </div>
        )}

        {/* ============================== AÉRONEF ============================== */}
        <section className="panel">
          <h2 className="section-title">Aéronef</h2>

          <Field label="7. Identification de l'aéronef" required help="aircraft_id" htmlFor="f7" {...F(["case7.aircraft_id"])}>
            <input id="f7" list="ops" value={fp.case7.aircraft_id} maxLength={12} autoComplete="off"
                   onChange={(e) => set("case7", { aircraft_id: up(e.target.value) })} />
            <datalist id="ops">{ops.map((o) => <option key={o.designator} value={o.designator}>{o.name}</option>)}</datalist>
            {hint("case7.aircraft_id", fp.case7.aircraft_id)}
          </Field>

          <Field label="Chef d'État à bord" help="head_of_state">
            <label className="check">
              <input type="checkbox" checked={headChecked} onChange={(e) => set("filing", { head_of_state: e.target.checked })} />
              <span>Information explicite fournie par l'exploitant (STS/HEAD requis en case 18)</span>
            </label>
          </Field>

          <Field label="9. Nombre d'aéronef(s)" required help="number" {...F(["case9.number"])}>
            <div className="stepper">
              <button type="button" aria-label="Diminuer" onClick={() => { const n = (fp.case9.number ?? 1) - 1; set("case9", { number: n <= 1 ? null : n }); }}>−</button>
              <output>{fp.case9.number ?? 1}</output>
              <button type="button" aria-label="Augmenter" onClick={() => set("case9", { number: (fp.case9.number ?? 1) + 1 })}>+</button>
            </div>
          </Field>

          <Field label="9. Type d'aéronef" required help="aircraft_type" htmlFor="f9t" {...F(["case9.aircraft_type"])}>
            <input id="f9t" list="types" value={fp.case9.aircraft_type} autoComplete="off" placeholder="Rechercher ou saisir (ex. B738, ZZZZ)"
                   onChange={(e) => set("case9", { aircraft_type: up(e.target.value) })} />
            <datalist id="types">{types.map((t) => <option key={t.designator} value={t.designator}>{t.model}</option>)}</datalist>
            {knownType && <small className="muted">{knownType.model} — sillage Doc 8643 : {knownType.wake_categories.join(" ou ")}</small>}
          </Field>

          <Field label="9. Catégorie de turbulence de sillage" required help="wake_category" {...F(["case9.wake_category"])}>
            <Segmented name="sillage" options={WAKE} value={fp.case9.wake_category} onChange={(v) => set("case9", { wake_category: v })} />
          </Field>

          <div className="group-label">10. Équipement<span className="req">*</span></div>
          <Collapsible title="10.a Équipement COM/NAV/d'approche et possibilités connexes" required
                       badge={count(["case10.equipment"], <code className="value-chip">{fp.case10.equipment || "—"}</code>)}
                       defaultOpen={!fp.case10.equipment}>
            <Field label="Valeur 10a" help="equipment" {...F(["case10.equipment"])}>
              <input value={fp.case10.equipment} onChange={(e) => set("case10", { equipment: up(e.target.value) })} placeholder="Ex. SDFGHIRWY" />
              <CodeChecklist codes={CODES_10A} value={fp.case10.equipment} pattern={/[A-Z]\d?/g} exclusive="N"
                             onChange={(v) => set("case10", { equipment: v })} />
            </Field>
          </Collapsible>
          <Collapsible title="10.b Équipement de surveillance et possibilités connexes" required
                       badge={count(["case10.surveillance"], <code className="value-chip">{fp.case10.surveillance || "—"}</code>)}
                       defaultOpen={!fp.case10.surveillance}>
            <Field label="Valeur 10b" help="surveillance" {...F(["case10.surveillance"])}>
              <input value={fp.case10.surveillance} onChange={(e) => set("case10", { surveillance: up(e.target.value) })} placeholder="Ex. LB1D1" />
              <CodeChecklist codes={CODES_10B} value={fp.case10.surveillance} pattern={/[A-Z]\d?/g} exclusive="N"
                             onChange={(v) => set("case10", { surveillance: v })} />
            </Field>
          </Collapsible>

          <Collapsible title="18. Renseignements divers (aéronef)" badge={count(AIRCRAFT_18.map((i) => `case18.${i}`))} defaultOpen={AIRCRAFT_18.some((i) => get18(i))}>
            <Field label="PBN/ — Possibilités RNAV et/ou RNP" help="PBN" {...F(["case18.PBN"])}>
              <input value={get18("PBN")} onChange={(e) => set18("PBN", up(e.target.value))} placeholder="Ex. A1B1C1D1" />
              <Collapsible title="Liste des descripteurs PBN">
                <CodeChecklist codes={PBN} value={get18("PBN")} pattern={/[A-Z]\d/g} onChange={(v) => set18("PBN", v)} columns={3} />
              </Collapsible>
            </Field>
            {text18("NAV", "Navigation")}
            {text18("COM", "Communications")}
            {text18("DAT", "Liaison de données")}
            {text18("SUR", "Surveillance")}
            {text18("REG", "Immatriculation")}
            {text18("SEL", "SELCAL")}
            {text18("TYP", "Type en clair")}
            {text18("CODE", "Adresse d'aéronef")}
            <Field label="PER/ — Catégorie de performances" help="PER" {...F(["case18.PER"])}>
              <div className="radios">
                {["", ...PER].map((p) => (
                  <label key={p || "nil"} className="check">
                    <input type="radio" name="per" checked={get18("PER") === p} onChange={() => set18("PER", p)} /> {p || "NIL"}
                  </label>
                ))}
                {get18("PER") && !PER.includes(get18("PER")) && <span className="hint">Saisi : {get18("PER")}</span>}
              </div>
            </Field>
            {text18("OPR", "Exploitant")}
          </Collapsible>

          <Collapsible title="19. Informations complémentaires (aéronef)" defaultOpen={!!(c19.aircraft_colour || c19.pilot_in_command)}>
            <Field label="Couleurs et marques de l'aéronef (A/)">
              <input value={c19.aircraft_colour} onChange={(e) => set19({ aircraft_colour: up(e.target.value) })} />
            </Field>
            <Field label="Pilote commandant de bord (C/)">
              <input value={c19.pilot_in_command} onChange={(e) => set19({ pilot_in_command: up(e.target.value) })} />
            </Field>
            <Field label="Radio de secours (R/)">
              <CodeChecklist codes={RADIO19} value={c19.emergency_radio.join("")} pattern={/[A-Z]/g} columns={3}
                             onChange={(v) => set19({ emergency_radio: v.split("") })} />
            </Field>
            <Field label="Équipement de survie (S/)">
              <CodeChecklist codes={SURVIVAL19} value={c19.survival_equipment.join("")} pattern={/[A-Z]/g} columns={4}
                             onChange={(v) => set19({ survival_equipment: v.split("") })} />
            </Field>
            <Field label="Gilets de sauvetage (J/)">
              <CodeChecklist codes={JACKETS19} value={c19.jackets.join("")} pattern={/[A-Z]/g} columns={4}
                             onChange={(v) => set19({ jackets: v.split("") })} />
            </Field>
            <Field label="Canots (D/)">
              <input value={c19.dinghies} onChange={(e) => set19({ dinghies: up(e.target.value) })} placeholder="Nombre, capacité, abri, couleur" />
            </Field>
          </Collapsible>
        </section>

        {/* ============================== VOL ============================== */}
        <section className="panel">
          <h2 className="section-title">Vol</h2>

          <Field label="8. Règles de vol" required help="flight_rules" {...F(["case8.flight_rules"])}>
            <Segmented name="regles" options={RULES8} value={fp.case8.flight_rules} onChange={(v) => set("case8", { flight_rules: v })} />
          </Field>
          <Field label="8. Type de vol" required help="flight_type" {...F(["case8.flight_type"])}>
            <Segmented name="type" options={TYPE8} value={fp.case8.flight_type} onChange={(v) => set("case8", { flight_type: v })} />
          </Field>

          <div className="group-label">13. Départ</div>
          <Field label="Aérodrome de départ" required help="departure" htmlFor="f13" {...F(["case13.departure"])}>
            <AerodromeInput id="f13" value={fp.case13.departure} onChange={(v) => set("case13", { departure: v })} />
          </Field>
          <div className="two">
            <Field label="Date de départ (UTC) — DOF/" help="dof" {...F(["case18.DOF"])}>
              {dof && !dofIso ? (
                <input value={dof} onChange={(e) => set18("DOF", up(e.target.value))} />
              ) : (
                <input type="date" value={dofIso} onChange={(e) => set18("DOF", isoToDof(e.target.value))} />
              )}
              <div className="row small">
                <code>DOF/{dof || "……"}</code>
                <button type="button" className="link" onClick={() => set18("DOF", todayUtcDof())}>Aujourd'hui (UTC)</button>
                {dof && <button type="button" className="link" onClick={() => set18("DOF", "")}>Effacer</button>}
              </div>
            </Field>
            <Field label="Heure de départ (EOBT, UTC)" required help="eobt" htmlFor="f13t" {...F(["case13.eobt"])}>
              <input id="f13t" value={fp.case13.eobt} maxLength={6} placeholder="HHMM" inputMode="numeric"
                     onChange={(e) => set("case13", { eobt: up(e.target.value) })} />
              {hint("case13.eobt", fp.case13.eobt)}
            </Field>
          </div>
          <Field label="Vol le jour même" help="same_day" {...F(["filing.same_day"])}>
            <label className="check">
              <input type="checkbox" checked={fp.filing.same_day} onChange={(e) => set("filing", { same_day: e.target.checked })} />
              <span>Le vol a lieu à la date UTC de réception du plan</span>
            </label>
          </Field>

          <div className="group-label">15. Route</div>
          <Field label="Vitesse de croisière" required help="speed" {...F(["case15.speed"])}>
            <Segmented name="vitesse" options={SPEED_UNITS} value={speed[1]}
                       onChange={(u) => set("case15", { speed: u + (speed[2] ?? "") })} />
            <input value={speed[2] ?? ""} placeholder={speed[1] === "M" ? "3 chiffres (ex. 082)" : "4 chiffres (ex. 0450)"}
                   onChange={(e) => set("case15", { speed: (speed[1] ?? "") + up(e.target.value) })} />
            {hint("case15.speed", fp.case15.speed)}
          </Field>
          <Field label="Niveau de croisière" required help="level" {...F(["case15.level"])}>
            <Segmented name="niveau" options={LEVEL_UNITS} value={level[1]}
                       onChange={(u) => set("case15", { level: u === "VFR" ? "VFR" : u + (levelVfr ? "" : level[2] ?? "") })} />
            <input value={level[2] ?? ""} disabled={levelVfr} placeholder={levelVfr ? "Sans objet en VFR" : "Ex. 350"}
                   onChange={(e) => set("case15", { level: (level[1] ?? "") + up(e.target.value) })} />
            {hint("case15.level", fp.case15.level)}
          </Field>
          <Field label="Route" required help="route" htmlFor="f15r" {...F(["case15.route"])}>
            <textarea id="f15r" rows={3} value={fp.case15.route} onChange={(e) => set("case15", { route: up(e.target.value) })}
                      placeholder="Ex. DCT MDG UA609 OPKOR DCT" />
          </Field>

          <div className="group-label">16. Destination</div>
          <Field label="Aérodrome de destination" required help="destination" htmlFor="f16" {...F(["case16.destination"])}>
            <AerodromeInput id="f16" value={fp.case16.destination} onChange={(v) => set("case16", { destination: v })} />
          </Field>
          <Field label="Durée totale estimée" required help="total_eet" {...F(["case16.total_eet", "case16"])}>
            <DurationInput value={fp.case16.total_eet} ariaLabel="Durée totale estimée"
                           invalidFromServer={at("case16.total_eet", "case16").length > 0}
                           onChange={(v) => set("case16", { total_eet: v })} />
          </Field>
          <Collapsible title="Aérodromes de dégagement" defaultOpen={fp.case16.alternates.some(Boolean)}>
            <div className="two">
              {[0, 1].map((i) => (
                <Field key={i} label={`${i + 1}${i ? "e" : "er"} dégagement à destination`} help="alternates">
                  <AerodromeInput id={`alt${i}`} value={fp.case16.alternates[i] ?? ""} placeholder="Indicateur (facultatif)"
                                  onChange={(v) => set("case16", { alternates: fp.case16.alternates.map((a, j) => (j === i ? v : a)) })} />
                </Field>
              ))}
            </div>
          </Collapsible>

          <Collapsible title="18. Renseignements divers (vol)" badge={count([...FLIGHT_18.filter((i) => i !== "DOF").map((i) => `case18.${i}`), "case18", ...otherItems.map((it) => `case18.${it.indicator}`)])} defaultOpen={FLIGHT_18.some((i) => i !== "DOF" && get18(i)) || otherItems.length > 0}>
            <Field label="STS/ — Motif de traitement spécial" help="STS" {...F(["case18.STS"])}>
              <input value={get18("STS")} onChange={(e) => set18("STS", up(e.target.value))} />
              <CodeChecklist codes={STS} value={get18("STS")} pattern={/[A-Z]+/g} joiner=" " onChange={(v) => set18("STS", v)} />
              {headChecked && !sts.includes("HEAD") && <small className="hint">Chef d'État à bord : STS/HEAD attendu.</small>}
            </Field>
            {text18("DEP", "Aérodrome de départ (si ZZZZ ou AFIL)")}
            {text18("DEST", "Aérodrome de destination (si ZZZZ)")}
            <Field label="EET/ — Durées estimées cumulées" help="EET" {...F(["case18.EET"])}>
              <EetEditor value={get18("EET")} onChange={(v) => set18("EET", v)} />
            </Field>
            <Field label="DLE/ — Retard en route" help="DLE" {...F(["case18.DLE"])}>
              <div className="row">
                <input style={{ flex: "1 1 10ch" }} placeholder="Point significatif" value={dle[1]} aria-label="DLE/ : point significatif"
                       onChange={(e) => set18("DLE", up(e.target.value).replace(/\s/g, "") + (dle[2] ?? ""))} />
                <DurationInput compact value={dle[2] ?? ""} ariaLabel="DLE/ : durée du retard"
                               onChange={(v) => set18("DLE", (dle[1] ?? "") + v)} />
              </div>
            </Field>
            {text18("ALTN", "Dégagement (nom)")}
            {text18("RALT", "Dégagement(s) en route")}
            {text18("TALT", "Dégagement au décollage")}
            {text18("RIF", "Itinéraire révisé")}
            {text18("ORGN", "Expéditeur")}
            {text18("RMK", "Remarques", { area: true })}
            <Field label="Autres indicateurs" {...F(["case18"])}>
              {otherItems.map((it) => (
                <div key={it.i} className="row">
                  <input style={{ width: "7rem" }} value={it.indicator}
                         onChange={(e) => setFp((p) => ({ ...p, case18: { items: p.case18.items.map((x, j) => (j === it.i ? { ...x, indicator: up(e.target.value) } : x)) } }))} />
                  <input className="grow" value={it.value}
                         onChange={(e) => setFp((p) => ({ ...p, case18: { items: p.case18.items.map((x, j) => (j === it.i ? { ...x, value: up(e.target.value) } : x)) } }))} />
                  <button type="button" onClick={() => setFp((p) => ({ ...p, case18: { items: p.case18.items.filter((_, j) => j !== it.i) } }))} title="Retirer">×</button>
                </div>
              ))}
              <button type="button" className="link" onClick={() => setFp((p) => ({ ...p, case18: { items: [...p.case18.items, { indicator: "", value: "" }] } }))}>+ Ajouter un indicateur</button>
              <small className="muted">Un indicateur hors Appendice 2 est conservé et signalé « à vérifier ».</small>
            </Field>
          </Collapsible>

          <div className="group-label">19. Informations complémentaires</div>
          <div className="two">
            <Field label="Autonomie (E/)" help="endurance" {...F(["case19.endurance"])}>
              <DurationInput value={c19.endurance} ariaLabel="Autonomie E/" invalidFromServer={at("case19.endurance").length > 0}
                             onChange={(v) => set19({ endurance: v })} />
            </Field>
            <Field label="Personne(s) à bord (P/)" help="persons_on_board">
              <input value={c19.persons_on_board} placeholder="Nombre ou TBN" onChange={(e) => set19({ persons_on_board: up(e.target.value) })} />
            </Field>
          </div>
          <Field label="Remarques (N/)">
            <input value={c19.remarks} onChange={(e) => set19({ remarks: up(e.target.value) })} />
          </Field>
        </section>

        <div className="submit-bar">
          <span className="muted small">
            {findings.length
              ? `${findings.length} anomalie(s) signalée(s) : la soumission reste possible.`
              : "Aucune anomalie détectée pour l'instant."}
          </span>
          <button type="submit" className="primary">Suivant</button>
        </div>
      </form>
      {side}
    </div>
  );
}
