// Toutes les comparaisons temporelles du système se font en UTC.
const pad = (n: number) => String(n).padStart(2, "0");

export const utcLabel = (d: Date | string | null | undefined): string => {
  if (!d) return "—";
  // une date sans fuseau venant de l'API est en UTC
  const x = typeof d === "string" ? new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(d) ? d : `${d}Z`) : d;
  return `${pad(x.getUTCDate())}/${pad(x.getUTCMonth() + 1)}/${x.getUTCFullYear()} ${pad(x.getUTCHours())}${pad(x.getUTCMinutes())} UTC`;
};

/** DOF/ YYMMDD <-> valeur d'un <input type="date"> (YYYY-MM-DD, calendrier grégorien). */
export const dofToIso = (v: string) => (/^\d{6}$/.test(v) ? `20${v.slice(0, 2)}-${v.slice(2, 4)}-${v.slice(4, 6)}` : "");
export const isoToDof = (v: string) => (/^\d{4}-\d{2}-\d{2}$/.test(v) ? v.slice(2).replace(/-/g, "") : "");
export const todayUtcDof = () => {
  const d = new Date();
  return `${String(d.getUTCFullYear()).slice(2)}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}`;
};

/** <input type="datetime-local"> interprété comme UTC <-> ISO. */
export const isoToLocalInput = (iso: string | null) => (iso ? iso.slice(0, 16) : "");
export const localInputToIso = (v: string) => (v ? `${v}:00Z` : null);
