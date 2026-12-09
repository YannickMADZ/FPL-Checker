import { useEffect, useState } from "react";
import { api } from "../api";
import type { PlanView } from "../types";
import { FindingCard } from "./FindingCard";
import { utcLabel } from "../utc";

interface Props { id: string; agent: string; onBack: () => void; onEdit: (p: PlanView) => void }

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

  return (
    <div className="layout">
      <div className="form">
        <div className="row">
          <button onClick={onBack}>← Retour</button>
          <h2>{plan.flight_plan.case7.aircraft_id} — {plan.flight_plan.case13.departure} → {plan.flight_plan.case16.destination}</h2>
          <span className="badge">{plan.status}</span>
        </div>
        <p className="muted small">
          Soumis par {plan.created_by} · réception {utcLabel(plan.received_at)}
          {plan.filed_at ? ` · dépôt ${utcLabel(plan.filed_at)}` : ""} · contrôle n° {plan.run} ·{" "}
          {plan.open_findings} écart(s) ouvert(s) dont <strong className={plan.blocking_findings ? "warn" : ""}>{plan.blocking_findings} bloquant(s)</strong>
        </p>
        {!agent.trim() && <p className="hint">Indiquez votre nom d'agent AIM en haut de page pour agir.</p>}

        {plan.findings.length === 0 && <p className="ok">{plan.run > 1 ? "Aucun écart restant (voir l'historique)." : "Aucune erreur détectée."}</p>}
        {plan.findings.map((f) => (
          <FindingCard key={f.id} finding={f} mode="agent" busy={busy || !canAct}
            onApply={(i) => run(() => api.decide(id, f.id, { agent, decision: "accepte", option_index: i }))}
            onModify={(v) => run(() => api.decide(id, f.id, { agent, decision: "modifie", value: v }))}
            onReject={(r) => run(() => api.decide(id, f.id, { agent, decision: "rejete", reason: r }))} />
        ))}

        {pending && (
          <div className="decision">
            <h3>Décision finale de l'agent AIM</h3>
            {plan.blocking_findings > 0 && (
              <p className="warn small">Approbation impossible : {plan.blocking_findings} erreur(s) bloquante(s) à corriger (valider une correction ou modifier la valeur). Le renvoi à l'opérateur reste possible.</p>
            )}
            <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)}
              placeholder={plan.open_findings ? "Motif obligatoire pour approuver avec les écarts restants, ou pour renvoyer" : "Motif (obligatoire pour renvoyer)"} />
            <div className="row">
              <button className="primary" disabled={busy || !canAct || plan.blocking_findings > 0 || (plan.open_findings > 0 && !reason.trim())}
                onClick={() => run(() => api.approve(id, agent, reason || undefined))}>Approuver le message</button>
              <button disabled={busy || !canAct || !reason.trim()}
                onClick={() => run(() => api.returnPlan(id, agent, reason))}>Renvoyer à l'opérateur</button>
            </div>
          </div>
        )}
        {plan.status === "renvoye" && <button onClick={() => onEdit(plan)}>Corriger et resoumettre</button>}
        {error && <p className="warn">{error}</p>}

        {(plan.amendment_history.length > 0 || plan.agent_decisions.length > 0) && (
          <details>
            <summary>Historique</summary>
            <ul className="small">
              {plan.amendment_history.map((d, i) => <li key={`a${i}`}>{d.decided_at} — {d.decided_by} : {d.decision} {d.rule_code} {d.reason ? `(« ${d.reason} »)` : ""}</li>)}
              {plan.agent_decisions.map((d, i) => <li key={`d${i}`}>{d.decided_at} — {d.agent} : <b>{d.decision}</b> {d.reason ? `(« ${d.reason} »)` : ""}</li>)}
            </ul>
          </details>
        )}
      </div>
      <aside className="side">
        <h3>Message FPL {plan.message_version === "definitif" ? "définitif" : "traité"}</h3>
        <pre className="fpl">{plan.message}</pre>
        {plan.message && <button onClick={() => navigator.clipboard?.writeText(plan.message ?? "")}>Copier</button>}
      </aside>
    </div>
  );
}
