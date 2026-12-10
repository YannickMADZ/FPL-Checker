import { z } from "zod";

// Formats de l'Appendice 2, vérifiés pendant la frappe. Ce ne sont QUE des indications :
// elles ne bloquent jamais la soumission (le serveur refait tous les contrôles).
export const FORMATS: Record<string, { schema: z.ZodString; hint: string }> = {
  "case7.aircraft_id": { schema: z.string().regex(/^[A-Z0-9]{2,7}$/), hint: "au plus 7 caractères A–Z, 0–9, sans tiret ni espace" },
  "case9.aircraft_type": { schema: z.string().regex(/^[A-Z0-9]{2,4}$/), hint: "Indicatif Doc 8643 ou ZZZZ" },
  "case13.departure": { schema: z.string().regex(/^[A-Z]{4}$/), hint: "4 lettres (ou ZZZZ, AFIL)" },
  "case13.eobt": { schema: z.string().regex(/^([01]\d|2[0-3])[0-5]\d$/), hint: "HHMM, ex. 1400" },
  "case15.speed": { schema: z.string().regex(/^(K\d{4}|N\d{4}|M\d{3})$/), hint: "N0450, K0830 ou M082" },
  "case15.level": { schema: z.string().regex(/^(F\d{3}|S\d{4}|A\d{3}|M\d{4}|VFR)$/), hint: "F350, A045, VFR…" },
  "case16.destination": { schema: z.string().regex(/^[A-Z]{4}$/), hint: "4 lettres (ou ZZZZ)" },
  "case16.total_eet": { schema: z.string().regex(/^\d{2}[0-5]\d$/), hint: "HHMM, ex. 0040" },
};

export function formatHint(path: string, value: string): string | null {
  const f = FORMATS[path];
  if (!f || value === "") return null;
  return f.schema.safeParse(value).success ? null : f.hint;
}
