import { useEffect, useState } from "react";
import { api } from "../api";
import type { FlightPlan, PlanView } from "../types";
import { CONTROL_LABEL, DECISION_LABEL } from "../types";
import { utcLabel } from "../utc";
import { FindingCard } from "./FindingCard";

interface Props { id: string; agent: string; onBack: () => void; onEdit: (p: PlanView) => void }

/** Aplatit un plan en « case.champ » -> valeur lisible, pour comparer saisie d'origine et plan amendé. */
function flatten(fp: FlightPlan | null): Record<string, string> {
  if (!fp) return {};
  const out: Record<string, string> = {};
  for (const [c, obj] of Object.entries(fp)) {
    if (c === "case18") for (const it of (obj as FlightPlan["case18"]).items) out[`18 ${it.indicator}/`] = it.value;
    else if (obj && typeof obj === "object")
      for (const [k, v] of Object.entries(obj)) out[`${c.replace("case", "")} ${k}`] = Array.isArray(v) ? v.join(" ") : String(v ?? "");
  }
  return out;
}

export function AgentReview({ id, agent, onBack, onEdit }: Props) {
  const [plan, setPlan] = useState<PlanView | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reason, setReason] = useState("");

  useEffect(() => { api.plan(id).then(setPlan).catch((e) => setError(e.message)); }, [id]);

  const run = async (fn: () => Promise<PlanView>) => {
    setBusy(true); setError(null);
    try { setPlan(await fn()); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  if (!plan) return <p>{error ?? "Chargement…"}</p>;
  const pending = plan.status === "soumis_agent";
  const canAct = pending && !!agent.trim();
  const orig = flatten(plan.original_flight_plan);
  const cur = flatten(plan.flight_plan);
  const diffs = [...new Set([...Object.keys(orig), ...Object.keys(cur)])]
    .filter((k) => !k.startsWith("filing") && (orig[k] ?? "") !== (cur[k] ?? ""));

  return (
    <div className="layout">
      <div className="form">
        <div className="row">
          <button className="secondary" onClick={onBack}>← Retour</button>
          <h2>{plan.flight_plan.case7.aircraft_id} — {plan.flight_plan.case13.departure} → {plan.flight_plan.case16.destination}</h2>
        </div>
        <div className="status-pair">
          <div><div className="muted small">Statut du contrôle automatique</div>
            <div className={`control ${plan.control_status}`}>{CONTROL_LABEL[plan.control_status] ?? plan.control_status}</div></div>
          <div><div className="muted small">Décision</div>
            <div className={`decision-badge ${plan.status}`}>{DECISION_LABEL[plan.status] ?? plan.status}</div></div>
        </div>
        <p className="muted small">
          Soumis par {plan.created_by} · réception {utcLabel(plan.received_at)}
          {plan.filed_at ? ` · dépôt déclaré ${utcLabel(plan.filed_at)}` : ""} · contrôle n° {plan.run} ·{" "}
          {plan.open_findings} anomalie(s) ouverte(s) dont <strong className={plan.blocking_findings ? "warn" : ""}>{plan.blocking_findings} bloquante(s)</strong>
        </p>
        {!agent.trim() && <p className="hint">Indiquez votre nom d'agent AIM en haut de page pour agir.</p>}

        {diffs.length > 0 && (
          <section className="panel">
            <h3>Valeurs saisies et valeurs amendées</h3>
            <table className="recap"><thead><tr><th>Champ</th><th>Saisie d'origine</th><th>Valeur actuelle</th></tr></thead><tbody>
              {diffs.map((k) => <tr key={k}><th>{k}</th><td><code>{orig[k] || "—"}</code></td><td><code>{cur[k] || "—"}</code></td></tr>)}
            </tbody></table>
            <p className="muted small">La saisie d'origine est conservée ; seules les propositions validées par l'agent AIM modifient le plan.</p>
          </section>
        )}

        {plan.findings.length === 0 && <p className="ok">{plan.run > 1 ? "Aucune anomalie restante (voir l'historique)." : "Aucune anomalie détectée."}</p>}
        {plan.findings.map((f) => (
          <FindingCard key={f.id} finding={f} mode="agent" busy={busy || !canAct}
            onApply={(i) => run(() => api.decide(id, f.id, { agent, decision: "accepte", option_index: i }))}
            onModify={(v) => run(() => api.decide(id, f.id, { agent, decision: "modifie", value: v }))}
            onReject={(r) => run(() => api.decide(id, f.id, { agent, decision: "rejete", reason: r }))}
            onArbitrate={(r, ref) => run(() => api.decide(id, f.id, { agent, decision: "arbitre", reason: r, reference: ref }))} />
        ))}

        {pending && (
          <div className="decision">
            <h3>Décision finale de l'agent AIM</h3>
            {plan.blocking_findings > 0 && (
              <p className="warn small">Approbation suspendue : {plan.blocking_findings} anomalie(s) bloquante(s) à corriger ou à arbitrer (motif + pièce justificative). Le renvoi à l'opérateur reste possible.</p>
            )}
            <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)}
              placeholder={plan.open_findings ? "Motif obligatoire pour approuver avec les anomalies restantes, ou pour renvoyer" : "Motif (obligatoire pour renvoyer)"} />
            <div className="row">
              <button className="primary" disabled={busy || !canAct || plan.blocking_findings > 0 || (plan.open_findings > 0 && !reason.trim())}
                onClick={() => run(() => api.approve(id, agent, reason || undefined))}>Approuver le message</button>
              <button className="secondary" disabled={busy || !canAct || !reason.trim()}
                onClick={() => run(() => api.returnPlan(id, agent, reason))}>Renvoyer à l'opérateur</button>
            </div>
          </div>
        )}
        {plan.status === "renvoye" && <button className="primary" onClick={() => onEdit(plan)}>Corriger et resoumettre</button>}
        {error && <p className="warn">{error}</p>}

        {(plan.amendment_history.length > 0 || plan.agent_decisions.length > 0) && (
          <details className="panel">
            <summary>Historique</summary>
            <ul className="small">
              {plan.amendment_history.map((d, i) => <li key={`a${i}`}>{utcLabel(d.decided_at)} — {d.decided_by} : {d.decision} {d.rule_code} {d.reason ? `(« ${d.reason} »)` : ""}{d.reference ? ` — pièce : ${d.reference}` : ""}</li>)}
              {plan.agent_decisions.map((d, i) => <li key={`d${i}`}>{utcLabel(d.decided_at)} — {d.agent} : <b>{d.decision}</b> {d.reason ? `(« ${d.reason} »)` : ""}</li>)}
            </ul>
          </details>
        )}
      </div>
      <aside className="side">
        <h3>Message FPL {plan.message_version === "definitif" ? "définitif" : "traité"}</h3>
        <pre className="fpl">{plan.message}</pre>
        {plan.message && <button className="secondary" onClick={() => navigator.clipboard?.writeText(plan.message ?? "")}>Copier</button>}
      </aside>
    </div>
  );
}
