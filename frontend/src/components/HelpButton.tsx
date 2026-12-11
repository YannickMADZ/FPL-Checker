import { useEffect, useState } from "react";
import { api } from "../api";

type Help = Awaited<ReturnType<typeof api.help>>;

/** Aide officielle de la case : passages des documents (RAG si activé) et règles du catalogue. */
export function HelpPanel({ caseNo }: { caseNo: string }) {
  const [help, setHelp] = useState<Help | null>(null);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (open && !help) {
      setError(null);
      api.help(caseNo).then(setHelp).catch((e) => setError((e as Error).message || "serveur injoignable"));
    }
  }, [open, help, caseNo, attempt]);

  if (!open) return <button type="button" className="link small" onClick={() => setOpen(true)}>Aide détaillée de la case {caseNo}</button>;
  // Erreur réseau ou serveur : ne jamais la présenter comme une absence d'aide
  if (error) return (
    <div className="small warn">Aide indisponible : {error}.{" "}
      <button type="button" className="link" onClick={() => setAttempt((a) => a + 1)}>Réessayer</button></div>
  );
  if (!help) return <div className="muted small">Chargement…</div>;
  return (
    <div className="help-detail">
      {help.passages.map((p, i) => (
        <blockquote key={i}>
          <div className="muted small">{p.title} — {p.section}, p. {p.page}</div>
          {p.text.slice(0, 700)}{p.text.length > 700 ? "…" : ""}
        </blockquote>
      ))}
      {help.rules.map((r) => (
        <div key={r.code} className="small"><code>{r.code}</code> {r.explanation} <span className="muted">({r.source})</span></div>
      ))}
      {!help.passages.length && !help.rules.length && <div className="muted small">Aucune aide pour cette case.</div>}
    </div>
  );
}

/** Icône « ? » autonome (page des règles et revue de l'agent). */
export function HelpButton({ caseNo }: { caseNo: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="qmark" onClick={() => setOpen(!open)} title={`Aide case ${caseNo}`}>?</button>
      {open && <div className="help-box"><HelpPanel caseNo={caseNo} /></div>}
    </>
  );
}
