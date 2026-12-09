import { useState } from "react";
import type { Finding } from "../types";
import { NATURE_LABEL, SEVERITY_LABEL } from "../types";

interface Props {
  finding: Finding;
  mode: "operator" | "agent";
  busy?: boolean;
  onApply?: (optionIndex: number) => void;
  onModify?: (value: string) => void;
  onReject?: (reason: string) => void;
}

const KIND_LABEL = { correction: "Correction proposée", candidats: "Valeurs proposées", agent: "À l'appréciation de l'agent AIM" };

export function FindingCard({ finding: f, mode, busy, onApply, onModify, onReject }: Props) {
  const [value, setValue] = useState("");
  const [reason, setReason] = useState("");
  const kept = f.status === "conserve";
  const blocking = f.severity === "bloquant";

  return (
    <div className={`finding ${f.severity} ${kept ? "kept" : ""}`}>
      <div className="finding-head">
        <span className={`sev ${f.severity}`}>{SEVERITY_LABEL[f.severity]}</span>
        <strong>{f.title || f.code}</strong>
        <span className="muted small">case {f.case} · {NATURE_LABEL[f.nature] ?? f.nature} · <code>{f.code}</code></span>
        {kept && <span className="badge ok">écart conservé</span>}
      </div>
      <div className="finding-detail">{f.detail}</div>
      {f.current && <div className="small">Valeur saisie : <code>{f.current}</code></div>}
      {f.explanation && <div className="finding-expl">{f.explanation}</div>}
      <div className="muted small">Référence : {f.source}</div>
      {kept && f.kept_reason && <div className="small">Motif : {f.kept_reason}</div>}

      {!kept && (
        <div className="finding-actions">
          <div className="muted small">{KIND_LABEL[f.amendment.kind]}{blocking ? " — à corriger avant approbation" : ""}</div>
          {f.amendment.options.map((o, i) => (
            <button type="button" key={i} disabled={busy} onClick={() => onApply?.(i)}>
              {mode === "agent" ? "Valider : " : "Appliquer : "}{o.label}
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
              {!blocking && (
                <div className="row">
                  <input placeholder="Motif pour conserver l'écart" value={reason}
                         onChange={(e) => setReason(e.target.value)} />
                  <button type="button" disabled={busy || !reason.trim()} onClick={() => onReject?.(reason.trim())}>
                    Conserver l'écart
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
