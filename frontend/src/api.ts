import type {
  Finding,
  RuleSettings, RuleSummary,
  Aerodrome, AircraftType, FlightPlan, Operator, PlanSummary, PlanView, ValidationResult,
} from "./types";

// En local et en Docker : "/api" (redirigé vers l'API par Vite ou nginx).
// Sur Render (frontend et API séparés) : VITE_API_URL=https://<api>.onrender.com, fixé au build.
const BASE = ((import.meta.env.VITE_API_URL as string | undefined) || "/api").replace(/\/$/, "");

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const url = BASE + path;
  let r: Response;
  try {
    r = await fetch(url, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new Error(`API injoignable (${url}) : serveur arrêté, en démarrage, ou adresse/CORS incorrects`);
  }
  // Le corps est lu en texte d'abord : une réponse vide ou HTML ne doit jamais casser l'interface
  const text = await r.text();
  let data: unknown = null;
  if (text) {
    try { data = JSON.parse(text); }
    catch {
      throw new Error(`Réponse non JSON de ${url} (HTTP ${r.status}) : vérifier VITE_API_URL, ` +
                      `la requête a peut-être atteint le site statique au lieu de l'API`);
    }
  }
  if (!r.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail ?? r.statusText;
    throw new Error(`HTTP ${r.status} : ${typeof detail === "string" ? detail : JSON.stringify(detail)}`);
  }
  if (data === null) throw new Error(`Réponse vide de ${url} (HTTP ${r.status}) : API en redémarrage ou interrompue`);
  return data as T;
}

const post = <T>(path: string, body: unknown) =>
  call<T>(path, { method: "POST", body: JSON.stringify(body) });

const case19Empty = (c: FlightPlan["case19"]) =>
  !c || Object.values(c).every((v) => (Array.isArray(v) ? v.length === 0 : !String(v ?? "").trim()));

/** Retire les dégagements vides et les indicateurs de case 18 sans valeur. */
export function cleanPlan(fp: FlightPlan): FlightPlan {
  return {
    ...fp,
    case16: { ...fp.case16, alternates: fp.case16.alternates.map((a) => a.trim()).filter(Boolean) },
    case18: {
      items: fp.case18.items.map((it) => ({ indicator: it.indicator.trim(), value: it.value.trim() }))
        .filter((it) => it.indicator && it.value),
    },
    case19: case19Empty(fp.case19) ? null : fp.case19,
  };
}

export const api = {
  validate: (fp: FlightPlan) => post<ValidationResult>("/flight-plans/validate", cleanPlan(fp)),
  parse: (message: string) => post<FlightPlan>("/fpl-message/parse", { message }),
  submit: (operator: string, fp: FlightPlan) =>
    post<PlanView>("/flight-plans", { operator, flight_plan: cleanPlan(fp) }),
  resubmit: (id: string, operator: string, fp: FlightPlan) =>
    call<PlanView>(`/flight-plans/${id}`, {
      method: "PUT", body: JSON.stringify({ operator, flight_plan: cleanPlan(fp) }),
    }),
  plan: (id: string) => call<PlanView>(`/flight-plans/${id}`),
  plans: (status?: string) => call<PlanSummary[]>(`/flight-plans${status ? `?status=${status}` : ""}`),
  queue: () => call<PlanSummary[]>("/agent/queue"),
  decide: (id: string, findingId: string, body: {
    agent: string; decision: "accepte" | "modifie" | "rejete" | "arbitre";
    option_index?: number; value?: unknown; reason?: string; reference?: string;
  }) => post<PlanView>(`/flight-plans/${id}/findings/${findingId}/decision`, body),
  approve: (id: string, agent: string, reason?: string) =>
    post<PlanView>(`/flight-plans/${id}/approve`, { agent, reason }),
  returnPlan: (id: string, agent: string, reason: string) =>
    post<PlanView>(`/flight-plans/${id}/return`, { agent, reason }),
  aerodromes: (q: string) => call<Aerodrome[]>(`/ref/aerodromes?q=${encodeURIComponent(q)}`),
  types: (q: string) => call<AircraftType[]>(`/ref/aircraft-types?q=${encodeURIComponent(q)}`),
  operators: (q: string) => call<Operator[]>(`/ref/operators?q=${encodeURIComponent(q)}`),
  rules: () => call<RuleSummary[]>("/rules"),
  firs: () => call<string[]>("/ref/firs"),
  ruleSettings: () => call<RuleSettings>("/rules/settings"),
  /** Explication documentée d'une anomalie (RAG), calculée à la demande : quelques secondes. */
  explain: (f: Finding) => post<{ explanation: string; engine: string }>("/findings/explain", f),
  help: (caseNo: string) => call<{ case: string; passages: { section: string; page: number; text: string; title: string }[]; rules: { code: string; explanation: string; source: string }[] }>(`/help/${caseNo}`),
};
