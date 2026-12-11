import { Fragment, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { RuleSettings, RuleSummary } from "../types";
import { NATURE_LABEL, SEVERITY_LABEL } from "../types";

const NATURES: { key: string; text: string }[] = [
  { key: "omission", text: "Cases obligatoires non renseignées" },
  { key: "syntaxe", text: "Forme des données : longueur, chiffres, séparateurs" },
  { key: "reglementaire", text: "Valeurs non autorisées par l'Appendice 2 (codes réservés, listes fermées)" },
  { key: "referentiel", text: "Données absentes des Doc 8643, 7910, 8585 ou des listes de l'exploitation" },
  { key: "coherence", text: "Accord entre plusieurs cases" },
  { key: "local", text: "Règles locales Brazzaville (MANEX AL)" },
  { key: "temporel", text: "DOF et date-heure du vol par rapport à la réception (UTC)" },
];

export function RulesPage() {
  const [rules, setRules] = useState<RuleSummary[]>([]);
  const [settings, setSettings] = useState<RuleSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [nature, setNature] = useState("");
  const [severity, setSeverity] = useState("");
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    api.rules().then(setRules).catch((e) => setError(e.message));
    api.ruleSettings().then(setSettings).catch(() => setSettings(null));
  }, []);

  const shown = useMemo(() => rules.filter((r) =>
    (!nature || r.nature === nature) && (!severity || r.severity === severity) &&
    (!q || `${r.code} ${r.title} ${r.explanation} ${r.amendment} ${r.source}`.toLowerCase().includes(q.toLowerCase()))),
  [rules, nature, severity, q]);

  const count = (s: string) => rules.filter((r) => r.severity === s).length;

  return (
    <div className="rules">
      <h2>Moteur de règles</h2>
      <p className="muted">
        {rules.length} règles : {count("bloquant")} bloquantes, {count("erreur")} erreurs, {count("avertissement")} avertissements,{" "}
        {count("a_verifier")} « à vérifier ». Aucune n'empêche la soumission. Les règles <b>bloquantes</b> empêchent
        l'approbation par l'agent AIM tant qu'elles ne sont pas corrigées ; les autres peuvent être conservées avec un motif.
      </p>

      <div className="row filters">
        <input className="plain" placeholder="Rechercher (code, intitulé, référence…)" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={nature} onChange={(e) => setNature(e.target.value)}>
          <option value="">Toutes les natures</option>
          {NATURES.map((n) => <option key={n.key} value={n.key}>{NATURE_LABEL[n.key]}</option>)}
        </select>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">Toutes les gravités</option>
          {Object.entries(SEVERITY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <span className="muted small">{shown.length} affichée(s) · cliquer une ligne pour l'explication</span>
      </div>
      {error && <p className="warn">{error}</p>}

      <table className="rules-table">
        <thead>
          <tr><th>Code</th><th>Ce qui est contrôlé</th><th>Case</th><th>Gravité</th><th>Amendement proposé</th><th>Référence</th><th title="Plans de vol où la règle s'est déclenchée">Plans</th></tr>
        </thead>
        <tbody>
          {NATURES.map((n) => {
            const rows = shown.filter((r) => r.nature === n.key);
            if (!rows.length) return null;
            return (
              <Fragment key={n.key}>
                <tr className="group"><td colSpan={7}><strong>{NATURE_LABEL[n.key]}</strong> <span className="muted small">— {n.text}</span></td></tr>
                {rows.map((r) => (
                  <Fragment key={r.code}>
                    <tr className="clickable" onClick={() => setOpen(open === r.code ? null : r.code)}>
                      <td><code>{r.code}</code></td>
                      <td>{r.title}</td>
                      <td>{r.case}</td>
                      <td><span className={`sev ${r.severity}`}>{SEVERITY_LABEL[r.severity]}</span></td>
                      <td><span className="muted small">{r.amendment_kind}</span><br />{r.amendment}</td>
                      <td className="small">{r.source}</td>
                      <td className="num">{r.plans_affected}</td>
                    </tr>
                    {open === r.code && <tr className="expl"><td colSpan={7}>{r.explanation}</td></tr>}
                  </Fragment>
                ))}
              </Fragment>
            );
          })}
        </tbody>
      </table>

      {settings && (
        <>
          <h3>Paramètres de l'exploitation</h3>
          <p className="muted small">
            Référentiels chargés le {settings.loaded_at ? new Date(settings.loaded_at).toLocaleString("fr-FR", { timeZone: "UTC" }) + " UTC" : "—"} :{" "}
            {settings.counts.aircraft_types} types d'aéronefs, {settings.counts.aerodromes} aérodromes, {settings.counts.operators} exploitants.
            Pour les modifier : fichiers de <code>backend/data/</code>, puis nouvelle ingestion.
          </p>
          <div className="cards">
            <div className="card">
              <h4>Aérodromes fermés</h4>
              <ul>{settings.closed_aerodromes.map((a) => <li key={a.icao_code}><code>{a.icao_code}</code> {a.name} — {a.status_reason}</li>)}</ul>
              <p className="muted small">aerodromes_statut.csv · AERODROME_FERME</p>
            </div>
            <div className="card">
              <h4>Vols d'État</h4>
              <ul>{settings.state_prefixes.map((s) => <li key={s.prefix}><code>{s.prefix}</code> + n° — {s.country}</li>)}</ul>
              <p className="muted small">N° 1 (CONGO01, DRC001) ou case « Chef d'État à bord » : STS/HEAD obligatoire.</p>
              <p className="muted small">indicatifs_etat.csv · STS_HEAD_MANQUANT</p>
            </div>
            <div className="card">
              <h4>Types à plusieurs catégories de sillage</h4>
              <ul>{settings.multi_wake_types.map((t) => <li key={t.designator}><code>{t.designator}</code> {t.model} — {t.wake_categories.join(" ou ")}</li>)}</ul>
              <p className="muted small">Doc 8643 · SILLAGE_INCOHERENT</p>
            </div>
            <div className="card">
              <h4>FIR proposées pour EET/ ({settings.firs.length})</h4>
              <p className="small">{settings.firs.map((f) => <code key={f} className="chip">{f}</code>)}</p>
              <p className="muted small">fir_eet.csv · liste non exhaustive : une autre FIR est « à vérifier », jamais rejetée.</p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
