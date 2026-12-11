import { useEffect, useState } from "react";
import { api } from "../api";
import { DurationInput } from "./DurationInput";

interface Row { point: string; hhmm: string }

const parse = (v: string): Row[] =>
  (v || "").split(/\s+/).filter(Boolean).map((t) => {
    const m = /^(.+?)(\d{3,4})$/.exec(t);
    return m ? { point: m[1], hhmm: m[2] } : { point: t, hhmm: "" };
  });
const serialize = (rows: Row[]) => rows.filter((r) => r.point || r.hhmm).map((r) => `${r.point}${r.hhmm}`).join(" ");

/** EET/ : FIR ou point significatif + durée cumulative HHMM, plusieurs lignes. */
export function EetEditor({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [firs, setFirs] = useState<string[]>([]);
  const [rows, setRows] = useState<Row[]>(() => (parse(value).length ? parse(value) : [{ point: "", hhmm: "" }]));
  useEffect(() => { api.firs().then(setFirs).catch(() => setFirs([])); }, []);

  const update = (next: Row[]) => { setRows(next); onChange(serialize(next)); };
  const set = (i: number, k: keyof Row, v: string) => update(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)));

  return (
    <div className="eet">
      <datalist id="firs">{firs.map((f) => <option key={f} value={f} />)}</datalist>
      {rows.map((r, i) => (
        <div key={i} className="row eet-row">
          <input list="firs" placeholder="FIR ou point (ex. FZZA)" value={r.point} aria-label={`EET/ ligne ${i + 1} : FIR ou point`}
                 onChange={(e) => set(i, "point", e.target.value.toUpperCase().replace(/\s/g, ""))} />
          <DurationInput compact value={r.hhmm} ariaLabel={`EET/ ligne ${i + 1} : durée cumulée`} onChange={(v) => set(i, "hhmm", v)} />
          <button type="button" onClick={() => update(rows.filter((_, j) => j !== i))} title="Retirer" aria-label={`Retirer la ligne ${i + 1}`}>×</button>
        </div>
      ))}
      <button type="button" onClick={() => update([...rows, { point: "", hhmm: "" }])}>+ FIR / point</button>
      <small className="muted">Durées cumulées depuis le départ. Liste initiale de FIR ; tout autre indicateur peut être saisi (il sera « à vérifier »).</small>
    </div>
  );
}
