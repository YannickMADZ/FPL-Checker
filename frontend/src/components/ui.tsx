import { useState, type ReactNode } from "react";
import type { Code } from "../codes";
import { FIELD_HELP } from "../fieldHelp";
import type { Finding } from "../types";
import { SEVERITY_LABEL } from "../types";
import { FindingCard } from "./FindingCard";
import { HelpPanel } from "./HelpButton";

/** Anomalies d'un champ, affichées sous le champ (comme SOFIA), détail complet au clic. */
export function FieldIssues({ findings, onApply }: { findings: Finding[]; onApply?: (f: Finding, i: number) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!findings.length) return null;
  return (
    <div className="issues">
      {findings.map((f) => (
        <div key={f.id}>
          <button type="button" className={`issue ${f.severity}`} onClick={() => setOpen(open === f.id ? null : f.id)}
                  aria-expanded={open === f.id}>
            <b>{SEVERITY_LABEL[f.severity]} :</b> {f.detail} <span className="issue-more">{open === f.id ? "masquer" : "détail"}</span>
          </button>
          {open === f.id && <FindingCard finding={f} mode="operator" onApply={(i) => onApply?.(f, i)} />}
        </div>
      ))}
    </div>
  );
}

/** « ? » sous le champ : aide courte, puis aide officielle de la case à la demande. */
export function HelpToggle({ k }: { k: string }) {
  const [open, setOpen] = useState(false);
  const h = FIELD_HELP[k];
  if (!h) return null;
  return (
    <div className="help-toggle">
      <button type="button" className="qmark" onClick={() => setOpen(!open)} aria-expanded={open}
              title="Aide">? <span>{open ? "⌃" : "⌄"}</span></button>
      {open && (
        <div className="help-box">
          <p>{h.text}</p>
          <div className="muted small">Référence : {h.ref}</div>
          <HelpPanel caseNo={h.caseNo} />
        </div>
      )}
    </div>
  );
}

interface FieldProps {
  label: string;
  required?: boolean;
  help?: string;
  findings?: Finding[];
  onApply?: (f: Finding, i: number) => void;
  children: ReactNode;
  htmlFor?: string;
}

export function Field({ label, required, help, findings = [], onApply, children, htmlFor }: FieldProps) {
  const worst = findings[0]?.severity;
  return (
    <div className={`field ${worst ? `has-${worst}` : ""}`}>
      <label className="flabel" htmlFor={htmlFor}>{label}{required && <span className="req" aria-label="obligatoire">*</span>}</label>
      {children}
      <FieldIssues findings={findings} onApply={onApply} />
      {help && <HelpToggle k={help} />}
    </div>
  );
}

export function Segmented({ options, value, onChange, name, disabled }: {
  options: Code[]; value: string; onChange: (v: string) => void; name: string; disabled?: boolean;
}) {
  return (
    <div className="segmented" role="radiogroup" aria-label={name}>
      {options.map(([code, label]) => (
        <label key={code} className={value === code ? "on" : ""} title={label}>
          <input type="radio" name={name} value={code} checked={value === code} disabled={disabled}
                 onChange={() => onChange(code)} />
          <b>{code}</b><span>{label}</span>
        </label>
      ))}
    </div>
  );
}

export function Collapsible({ title, required, defaultOpen = false, badge, children }: {
  title: string; required?: boolean; defaultOpen?: boolean; badge?: ReactNode; children: ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className={`collapsible ${open ? "open" : ""}`}>
      <button type="button" className="collapsible-head" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span>{title}{required && <span className="req">*</span>} {badge}</span>
        <span className="pm">{open ? "−" : "+"}</span>
      </button>
      {open && <div className="collapsible-body">{children}</div>}
    </div>
  );
}

/**
 * Liste de cases à cocher liée à une valeur texte. La case cochée AJOUTE le code à la fin de la valeur,
 * la case décochée le RETIRE ; tout autre caractère saisi est conservé (rien n'est corrigé en silence).
 */
export function CodeChecklist({ codes, value, onChange, pattern, joiner = "", exclusive, columns = 2 }: {
  codes: Code[]; value: string; onChange: (v: string) => void; pattern: RegExp; joiner?: string;
  exclusive?: string; columns?: number;
}) {
  const present: string[] = value.match(pattern) ?? [];
  const known = new Set(codes.map(([c]) => c));
  const unknown = [...new Set(present.filter((t) => !known.has(t)))];
  const toggle = (code: string, on: boolean) => {
    if (on) {
      if (exclusive && code === exclusive) return onChange(code);
      const base = exclusive ? value.replace(pattern, (t) => (t === exclusive ? "" : t)) : value;
      return onChange(joiner ? [base.trim(), code].filter(Boolean).join(joiner) : base + code);
    }
    const next = value.replace(pattern, (t) => (t === code ? "" : t));
    onChange(joiner ? next.split(/\s+/).filter(Boolean).join(joiner) : next);
  };
  return (
    <div className="checklist" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
      {codes.map(([code, label]) => (
        <label key={code} className="check">
          <input type="checkbox" checked={present.includes(code)} onChange={(e) => toggle(code, e.target.checked)} />
          <span><b>{code}</b> — {label}</span>
        </label>
      ))}
      {unknown.length > 0 && <div className="small hint" style={{ gridColumn: "1 / -1" }}>Saisi hors liste : {unknown.join(", ")}</div>}
    </div>
  );
}
