import type { Case18Item, Change, FlightPlan } from "./types";

const ORDER = ["STS", "PBN", "NAV", "COM", "DAT", "SUR", "DEP", "DEST", "DOF", "REG", "EET", "SEL",
  "TYP", "CODE", "DLE", "OPR", "ORGN", "PER", "ALTN", "RALT", "TALT", "RIF", "RMK"];
export const CASE18_INDICATORS = ORDER;

export function sortCase18(items: Case18Item[]): Case18Item[] {
  const rank = (i: string) => (ORDER.indexOf(i) === -1 ? ORDER.length : ORDER.indexOf(i));
  return [...items].sort((a, b) => rank(a.indicator) - rank(b.indicator));
}

export function setCase18(items: Case18Item[], indicator: string, value: string): Case18Item[] {
  const v = String(value ?? "").trim();
  const exists = items.some((it) => it.indicator === indicator);
  let next = exists
    ? items.map((it) => (it.indicator === indicator ? { ...it, value: v } : it))
    : [...items, { indicator, value: v }];
  if (!v) next = next.filter((it) => it.indicator !== indicator);
  return sortCase18(next);
}

/** Même logique que app/rules/base.py::apply_changes, côté formulaire. */
export function applyChanges(fp: FlightPlan, changes: Change[]): FlightPlan {
  const next: FlightPlan = structuredClone(fp);
  for (const ch of changes) {
    const [caseKey, attr] = ch.path.split(".", 2) as [keyof FlightPlan, string | undefined];
    if (caseKey === "case18") {
      next.case18 = { items: setCase18(next.case18.items, attr ?? "", String(ch.value ?? "")) };
    } else if (!attr) {
      (next as unknown as Record<string, unknown>)[caseKey] = ch.value;
    } else {
      const obj = (next[caseKey] ?? {}) as Record<string, unknown>;
      obj[attr] = ch.value;
      (next as unknown as Record<string, unknown>)[caseKey] = obj;
    }
  }
  const alts = next.case16.alternates ?? [];
  next.case16.alternates = [alts[0] ?? "", alts[1] ?? ""];
  return next;
}
