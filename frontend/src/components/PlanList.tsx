import { useEffect, useState } from "react";
import { api } from "../api";
import type { PlanSummary } from "../types";
import { CONTROL_LABEL } from "../types";

const STATUS: Record<string, string> = {
  soumis_agent: "Soumis à l'agent", approuve: "Approuvé", renvoye: "Renvoyé", brouillon: "Brouillon",
};

export function PlanList({ queue, onOpen }: { queue?: boolean; onOpen: (id: string) => void }) {
  const [rows, setRows] = useState<PlanSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = () => (queue ? api.queue() : api.plans()).then(setRows).catch((e) => setError(e.message));
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, [queue]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div>
      <div className="row"><h2>{queue ? "File de l'agent AIM" : "Plans de vol"}</h2><button onClick={load}>Actualiser</button></div>
      {error && <p className="warn">{error}</p>}
      <div className="table-wrap"><table>
        <thead><tr><th>Indicatif</th><th>Départ</th><th>Destination</th><th>DOF</th><th>Opérateur</th><th>Bloquants</th><th>Ouvertes</th><th>Contrôle</th><th>Décision</th><th /></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td><code>{r.aircraft_id}</code></td><td>{r.departure}</td><td>{r.destination}</td><td>{r.dof ?? ""}</td>
              <td>{r.created_by}</td><td className={r.blocking_findings ? "warn" : "ok"}><strong>{r.blocking_findings}</strong></td>
              <td className={r.open_findings ? "warn" : "ok"}>{r.open_findings}</td>
              <td><span className={`control ${r.control_status ?? ""}`}>{r.control_status ? CONTROL_LABEL[r.control_status] : "—"}</span></td>
              <td>{STATUS[r.status] ?? r.status}</td>
              <td><button onClick={() => onOpen(r.id)}>Ouvrir</button></td>
            </tr>
          ))}
          {!rows.length && <tr><td colSpan={10} className="muted">Aucun plan.</td></tr>}
        </tbody>
      </table></div>
    </div>
  );
}
