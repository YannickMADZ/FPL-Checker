import { useEffect, useState } from "react";
import { api } from "../api";

type Help = Awaited<ReturnType<typeof api.help>>;

/** Aide officielle de la case : passages des documents (RAG si activé) et règles du catalogue. */
export function HelpPanel({ caseNo }: { caseNo: string }) {
  const [help, setHelp] = useState<Help | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (open && !help) api.help(caseNo).then(setHelp).catch(() => setHelp({ case: caseNo, passages: [], rules: [] }));
  }, [open, help, caseNo]);

  if (!open) return <button type="button" className="link small" onClick={() => setOpen(true)}>Aide détaillée de la case {caseNo}</button>;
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
