// Parseur et normaliseur des durées HHMM (case 16, E/, EET/, DLE/).
// Règle d'or : rien n'est deviné ni corrigé en silence. Une saisie ambiguë donne des CANDIDATS à confirmer,
// des minutes ≥ 60 donnent une PROPOSITION à valider ; la valeur normalisée ne fait que mettre en forme.

export type Parsed =
  | { kind: "empty" }
  | { kind: "ok"; hhmm: string; h: number; m: number }
  | { kind: "minutes_overflow"; hhmm: string; h: number; m: number; proposal: string }
  | { kind: "ambiguous"; candidates: { hhmm: string; label: string }[] }
  | { kind: "invalid"; reason: string };

const pad2 = (n: number) => String(n).padStart(2, "0");

/** Forme HHMM de (h, m), sans report des minutes : 1 h 75 → « 0175 ». */
export function normalize(h: number, m: number): string | null {
  if (!Number.isInteger(h) || !Number.isInteger(m) || h < 0 || m < 0 || h > 99 || m > 99) return null;
  return pad2(h) + pad2(m);
}

/** Lecture « HH h MM » d'une forme normalisée. */
export const label = (hhmm: string) => `${hhmm.slice(0, 2)}h${hhmm.slice(2)}`;

/** Report des minutes au-delà de 59, présenté comme PROPOSITION : 1 h 75 → « 0215 ». */
export function carry(h: number, m: number): string | null {
  return normalize(h + Math.floor(m / 60), m % 60);
}

function result(h: number, m: number): Parsed {
  const hhmm = normalize(h, m);
  if (hhmm === null) return { kind: "invalid", reason: "Heures de 00 à 99, minutes de 00 à 59." };
  if (m > 59) {
    const proposal = carry(h, m);
    return proposal
      ? { kind: "minutes_overflow", hhmm, h, m, proposal }
      : { kind: "invalid", reason: "Minutes de 00 à 59." };
  }
  return { kind: "ok", hhmm, h, m };
}

/**
 * Saisie guidée tolérante : « 1h30 », « 1 h 30 », « 1:30 », « 01 30 », « 0130 », « 130 », « 2h ».
 * « 90 » ou « 45 » (un ou deux chiffres seuls) sont ambigus : minutes ou heures ? → candidats à confirmer.
 */
export function parseDuration(input: string): Parsed {
  const t = input.trim().toLowerCase().replace(/\s+/g, " ");
  if (!t) return { kind: "empty" };
  let r: RegExpExecArray | null;
  if ((r = /^(\d{1,2}) ?(?:h|:) ?(\d{1,2})? ?(?:min|mn|m)?$/.exec(t))) return result(+r[1], r[2] ? +r[2] : 0);
  if ((r = /^(\d{1,2}) (\d{1,2})$/.exec(t))) return result(+r[1], +r[2]);
  if ((r = /^(\d{1,3}) ?(?:min|mn)$/.exec(t))) {
    const n = +r[1];
    if (n <= 59) return result(0, n);
    const c = carry(0, n);       // conversion explicite, mais toujours soumise à confirmation
    return c ? { kind: "ambiguous", candidates: [{ hhmm: c, label: `${n} minutes → ${label(c)}` }] }
      : { kind: "invalid", reason: "Durée trop longue (99 h 59 au plus)." };
  }
  if ((r = /^(\d{2})(\d{2})$/.exec(t))) return result(+r[1], +r[2]);
  if ((r = /^(\d)(\d{2})$/.exec(t))) return result(+r[1], +r[2]);
  if ((r = /^(\d{1,2})$/.exec(t))) {
    const n = +r[1];
    const candidates: { hhmm: string; label: string }[] = [];
    const asMin = carry(0, n);
    if (asMin) candidates.push({ hhmm: asMin, label: `${n} minute${n > 1 ? "s" : ""} → ${label(asMin)}` });
    const asHours = normalize(n, 0);
    if (asHours) candidates.push({ hhmm: asHours, label: `${n} heure${n > 1 ? "s" : ""} → ${label(asHours)}` });
    return { kind: "ambiguous", candidates };
  }
  return { kind: "invalid", reason: "Formats acceptés : 1h30, 1:30, 01 30, 0130, 130." };
}

/** Contrôle des deux champs séparés HH et MM (chiffres seulement). */
export function parseParts(hh: string, mm: string): Parsed {
  if (!hh.trim() && !mm.trim()) return { kind: "empty" };
  if (!/^\d{0,2}$/.test(hh.trim()) || !/^\d{0,2}$/.test(mm.trim()))
    return { kind: "invalid", reason: "Chiffres uniquement : HH de 00 à 99, MM de 00 à 59." };
  return result(+(hh.trim() || 0), +(mm.trim() || 0));
}

/** Découpe une valeur HHMM stockée pour l'afficher dans les champs HH et MM, sans la modifier. */
export function split(value: string): { hh: string; mm: string } {
  if (/^\d{4}$/.test(value)) return { hh: value.slice(0, 2), mm: value.slice(2) };
  if (/^\d{3}$/.test(value)) return { hh: value.slice(0, 1), mm: value.slice(1) };
  return { hh: value.length > 2 ? value.slice(0, -2) : "", mm: value.length > 2 ? value.slice(-2) : value };
}

export const isZero = (p: Parsed) => p.kind === "ok" && p.h === 0 && p.m === 0;
