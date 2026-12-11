import { useEffect, useId, useRef, useState } from "react";
import { isZero, label, parseDuration, parseParts, split, type Parsed } from "../duration";

interface Props {
  value: string;                        // valeur HHMM retenue (celle du plan)
  onChange: (hhmm: string) => void;
  ariaLabel: string;                    // ex. « Durée totale estimée »
  compact?: boolean;                    // lignes EET/ et DLE/ : pas de choix de mode
  invalidFromServer?: boolean;          // une anomalie serveur existe déjà pour ce champ
}

/**
 * Saisie d'une durée HHMM, réutilisée pour la case 16, E/, EET/ et DLE/.
 * - Deux champs HH et MM (largeur fluide en ch/em, saut automatique HH → MM).
 * - Saisie guidée tolérante (« 1h30 », « 1:30 », « 01 30 », « 0130 », « 130 »).
 * Rien n'est deviné : une saisie ambiguë propose des lectures à confirmer, des minutes ≥ 60 une
 * proposition à valider. La saisie brute reste affichée à côté de la valeur retenue.
 */
export function DurationInput({ value, onChange, ariaLabel, compact, invalidFromServer }: Props) {
  const id = useId();
  const [mode, setMode] = useState<"champs" | "guidee">("champs");
  const [hh, setHh] = useState(() => split(value).hh);
  const [mm, setMm] = useState(() => split(value).mm);
  const [raw, setRaw] = useState(value);
  const [parsed, setParsed] = useState<Parsed>(() => (value ? parseParts(split(value).hh, split(value).mm) : { kind: "empty" }));
  const last = useRef(value);
  const mmRef = useRef<HTMLInputElement>(null);
  const hhRef = useRef<HTMLInputElement>(null);

  // Valeur modifiée de l'extérieur (message FPL chargé, proposition validée) : on resynchronise l'affichage.
  useEffect(() => {
    if (value === last.current) return;
    last.current = value;
    const s = split(value);
    setHh(s.hh); setMm(s.mm); setRaw(value);
    setParsed(value ? parseParts(s.hh, s.mm) : { kind: "empty" });
  }, [value]);

  const emit = (v: string) => { last.current = v; onChange(v); };

  const fromParts = (h: string, m: string) => {
    setHh(h); setMm(m);
    const p = parseParts(h, m);
    setParsed(p);
    // ok ou minutes ≥ 60 : la forme HHMM est transmise telle quelle (aucun report silencieux)
    emit(p.kind === "ok" || p.kind === "minutes_overflow" ? p.hhmm : p.kind === "empty" ? "" : `${h}${m}`);
  };

  const fromGuided = (text: string) => {
    setRaw(text);
    const p = parseDuration(text);
    setParsed(p);
    if (p.kind === "ok" || p.kind === "minutes_overflow") {
      const s = split(p.hhmm); setHh(s.hh); setMm(s.mm); emit(p.hhmm);
    } else emit("");                     // rien n'est retenu tant que la saisie n'est pas confirmée
  };

  const accept = (hhmm: string) => {
    const s = split(hhmm);
    setHh(s.hh); setMm(s.mm); setParsed(parseParts(s.hh, s.mm)); emit(hhmm);
  };

  const msgId = `${id}-msg`;
  const bad = parsed.kind === "invalid" || parsed.kind === "minutes_overflow";
  const retained = parsed.kind === "ok" || parsed.kind === "minutes_overflow" ? parsed.hhmm : "";

  return (
    <div className={`duration-input ${compact ? "compact" : ""}`}>
      {!compact && (
        <div className="dur-mode" role="radiogroup" aria-label={`Mode de saisie : ${ariaLabel}`}>
          {(["champs", "guidee"] as const).map((m) => (
            <label key={m} className={mode === m ? "on" : ""}>
              <input type="radio" name={`${id}-mode`} checked={mode === m} onChange={() => setMode(m)} />
              {m === "champs" ? "HH / MM" : "Saisie guidée"}
            </label>
          ))}
        </div>
      )}

      {mode === "champs" || compact ? (
        <div className="dur-parts" role="group" aria-label={ariaLabel}>
          <input ref={hhRef} className={`dur-part ${bad || invalidFromServer ? "bad" : ""}`} value={hh} placeholder="HH"
                 inputMode="numeric" maxLength={2} aria-label={`${ariaLabel} : heures`} aria-describedby={msgId}
                 onChange={(e) => {
                   const v = e.target.value.replace(/\s/g, "");
                   fromParts(v, mm);
                   if (/^\d{2}$/.test(v) && e.nativeEvent instanceof InputEvent) mmRef.current?.focus();
                 }} />
          <span aria-hidden="true">h</span>
          <input ref={mmRef} className={`dur-part ${bad || invalidFromServer ? "bad" : ""}`} value={mm} placeholder="MM"
                 inputMode="numeric" maxLength={2} aria-label={`${ariaLabel} : minutes`} aria-describedby={msgId}
                 onChange={(e) => fromParts(hh, e.target.value.replace(/\s/g, ""))}
                 onKeyDown={(e) => { if (e.key === "Backspace" && !mm) hhRef.current?.focus(); }} />
          <span aria-hidden="true">min</span>
        </div>
      ) : (
        <input className={`dur-guided ${bad || invalidFromServer ? "bad" : ""}`} value={raw} placeholder="1h30, 1:30, 01 30, 0130, 130"
               aria-label={`${ariaLabel} : saisie guidée`} aria-describedby={msgId}
               onChange={(e) => fromGuided(e.target.value)} />
      )}

      <div id={msgId} className="dur-msg" aria-live="polite">
        <span className="dur-norm">HHMM : <code>{retained || "····"}</code>
          {mode === "guidee" && raw && !compact && <span className="muted"> · saisie : « {raw} »</span>}</span>
        {parsed.kind === "minutes_overflow" && (
          <span className="dur-err">
            Erreur : minutes de 00 à 59 ({parsed.m} saisies).{" "}
            <button type="button" className="link" onClick={() => accept(parsed.proposal)}>
              Valider la proposition {label(parsed.proposal)} ({parsed.proposal})
            </button>
          </span>
        )}
        {parsed.kind === "invalid" && <span className="dur-err">Erreur : {parsed.reason}</span>}
        {parsed.kind === "ambiguous" && (
          <span className="dur-warn">
            Saisie ambiguë, rien n'est retenu : confirmez{" "}
            {parsed.candidates.map((c) => (
              <button key={c.hhmm} type="button" className="chip-btn" onClick={() => accept(c.hhmm)}>{c.label}</button>
            ))}
          </span>
        )}
        {isZero(parsed) && <span className="dur-warn">Durée nulle (0000) : à vérifier.</span>}
      </div>
    </div>
  );
}
