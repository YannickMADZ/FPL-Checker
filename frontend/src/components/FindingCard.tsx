import { useState } from "react";
import { api } from "../api";
import type { Finding } from "../types";
import { NATURE_LABEL, SEVERITY_LABEL } from "../types";

interface Props {
  finding: Finding;
  mode: "operator" | "agent";
  busy?: boolean;
  onApply?: (optionIndex: number) => void;
  onModify?: (value: string) => void;
  onReject?: (reason: string) => void;
  onArbitrate?: (reason: string, reference: string) => void;
}

const KIND_LABEL = {
  correction: "Proposition de correction", candidats: "Valeurs proposées", agent: "À l'appréciation de l'agent AIM",
};

/** Anomalie : case, valeur saisie, motif, règle, référence précise, proposition. Rien n'est appliqué sans décision. */
export function FindingCard({ finding: f, mode, busy, onApply, onModify, onReject, onArbitrate }: Props) {
  const [value, setValue] = useState("");
  const [reason, setReason] = useState("");
  const [arbReason, setArbReason] = useState("");
  const [arbRef, setArbRef] = useState("");
  const kept = f.status === "conserve" || f.status === "arbitre";
  const [doc, setDoc] = useState<{ text?: string; loading?: boolean; error?: string }>({});
  const loadDoc = async () => {
    setDoc({ loading: true });
    try { setDoc({ text: (await api.explain(f)).explanation }); }
    catch (e) { setDoc({ error: (e as Error).message }); }
  };
  const blocking = f.severity === "bloquant";

  return (
    <div className={`finding ${f.severity} ${kept ? "kept" : ""}`}>
      <div className="finding-head">
        <span className={`sev ${f.severity}`}>{SEVERITY_LABEL[f.severity]}</span>
        <strong>{f.title || f.code}</strong>
        {f.status === "conserve" && <span className="badge ok">écart conservé</span>}
        {f.status === "arbitre" && <span className="badge ok">arbitrage documenté</span>}
      </div>
      <dl className="finding-grid">
        <dt>Case</dt><dd>{f.case} · {NATURE_LABEL[f.nature] ?? f.nature}</dd>
        <dt>Valeur saisie</dt><dd><code>{f.current || "(vide)"}</code></dd>
        <dt>Motif</dt><dd>{f.detail}</dd>
        <dt>Règle</dt><dd><code>{f.code}</code></dd>
        <dt>Référence</dt><dd>{f.source}</dd>
      </dl>
      {f.explanation && <div className="finding-expl">{f.explanation}</div>}
      <div className="finding-doc">
        {!doc.text && !doc.loading && (
          <button type="button" className="link small" onClick={loadDoc}>Explication documentée (textes officiels)</button>
        )}
        {doc.loading && <span className="muted small">Recherche dans les documents… (quelques secondes)</span>}
        {doc.text && <div className="finding-expl doc"><b>Selon les documents :</b> {doc.text}</div>}
        {doc.error && <span className="small warn">Explication indisponible : {doc.error}</span>}
      </div>
      {kept && f.kept_reason && <div className="small">Motif de l'agent : {f.kept_reason}</div>}
      {f.kept_reference && <div className="small">Pièce justificative : {f.kept_reference}</div>}

      {!kept && (
        <div className="finding-actions">
          <div className="muted small">{KIND_LABEL[f.amendment.kind]}{blocking ? " — approbation suspendue jusqu'à correction ou arbitrage documenté" : ""}</div>
          {f.amendment.options.map((o, i) => (
            <button type="button" key={i} disabled={busy} onClick={() => onApply?.(i)}>
              {mode === "agent" ? "Valider la proposition : " : "Appliquer la proposition : "}{o.label}
            </button>
          ))}
          {f.amendment.hint && <div className="muted small">{f.amendment.hint}</div>}
          {mode === "agent" && (
            <>
              <div className="row">
                <input placeholder={`Nouvelle valeur (${f.amendment.field ?? f.field})`} value={value}
                       onChange={(e) => setValue(e.target.value.toUpperCase())} />
                <button type="button" disabled={busy || !value.trim()} onClick={() => onModify?.(value.trim())}>Modifier</button>
              </div>
              {!blocking ? (
                <div className="row">
                  <input placeholder="Motif pour conserver l'écart" value={reason} onChange={(e) => setReason(e.target.value)} />
                  <button type="button" disabled={busy || !reason.trim()} onClick={() => onReject?.(reason.trim())}>Conserver l'écart</button>
                </div>
              ) : (
                <div className="arbitrage">
                  <div className="small"><b>Arbitrage documenté</b> (motif et pièce justificative obligatoires)</div>
                  <input placeholder="Motif de l'arbitrage" value={arbReason} onChange={(e) => setArbReason(e.target.value)} />
                  <input placeholder="Pièce justificative (ex. message, autorisation, référence)" value={arbRef} onChange={(e) => setArbRef(e.target.value)} />
                  <button type="button" disabled={busy || !arbReason.trim() || !arbRef.trim()}
                          onClick={() => onArbitrate?.(arbReason.trim(), arbRef.trim())}>Arbitrer l'anomalie</button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
