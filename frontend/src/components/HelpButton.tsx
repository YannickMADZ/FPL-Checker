import { useState } from "react";
import { api } from "../api";

type Help = Awaited<ReturnType<typeof api.help>>;

/** Icône « ? » : instruction officielle de la case (RAG si activé, sinon catalogue des règles). */
export function HelpButton({ caseNo }: { caseNo: string }) {
  const [help, setHelp] = useState<Help | null>(null);
  const [open, setOpen] = useState(false);

  const toggle = async () => {
    if (!open && !help) {
      try { setHelp(await api.help(caseNo)); } catch { setHelp({ case: caseNo, passages: [], rules: [] }); }
    }
    setOpen(!open);
  };

  return (
    <>
      <button type="button" className="help" onClick={toggle} title={`Aide case ${caseNo}`}>?</button>
      {open && help && (
        <div className="help-box">
          {help.passages.map((p, i) => (
            <blockquote key={i}>
              <div className="muted small">{p.title} — {p.section}, p. {p.page}</div>
              {p.text.slice(0, 700)}{p.text.length > 700 ? "…" : ""}
            </blockquote>
          ))}
          {help.rules.map((r) => (
            <div key={r.code} className="small"><code>{r.code}</code> {r.explanation} <span className="muted">({r.source})</span></div>
          ))}
          {!help.passages.length && !help.rules.length && <div className="muted">Aucune aide pour cette case.</div>}
        </div>
      )}
    </>
  );
}
