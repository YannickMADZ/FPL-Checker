// Miroir des modèles de l'API (backend/app/schema.py et app/rules/base.py)

export interface Case18Item { indicator: string; value: string }

export interface FlightPlan {
  case7: { aircraft_id: string };
  case8: { flight_rules: string; flight_type: string };
  case9: { number: number | null; aircraft_type: string; wake_category: string };
  case10: { equipment: string; surveillance: string };
  case13: { departure: string; eobt: string };
  case15: { speed: string; level: string; route: string };
  case16: { destination: string; total_eet: string; alternates: string[] };
  case18: { items: Case18Item[] };
  case19: {
    endurance: string; persons_on_board: string; emergency_radio: string[];
    survival_equipment: string[]; jackets: string[]; dinghies: string;
    aircraft_colour: string; remarks: string; pilot_in_command: string;
  } | null;
  filing: { same_day: boolean; head_of_state: boolean; filed_at: string | null };
}

export type Severity = "bloquant" | "erreur" | "avertissement" | "a_verifier";
export const SEVERITY_LABEL: Record<Severity, string> = {
  bloquant: "Bloquant", erreur: "Erreur", avertissement: "Avertissement", a_verifier: "À vérifier",
};
export const NATURE_LABEL: Record<string, string> = {
  omission: "Omission", syntaxe: "Syntaxe", reglementaire: "Réglementaire", referentiel: "Référentiel",
  coherence: "Cohérence", local: "Règle locale (MANEX AL)", temporel: "Temporel",
};

export interface Change { path: string; value: unknown }
export interface AmendmentOption { label: string; changes: Change[] }
export interface Amendment {
  kind: "correction" | "candidats" | "agent";
  options: AmendmentOption[];
  field: string | null;
  hint: string | null;
}

export interface Finding {
  id: string;
  code: string;
  case: string;
  severity: Severity;
  nature: string;
  title: string;
  detail: string;
  source: string;
  field: string;
  current: string;
  amendment: Amendment;
  explanation: string | null;
  status?: "ouvert" | "conserve" | "arbitre";
  kept_reason?: string | null;
  kept_reference?: string | null;
}

/** Résultat du contrôle automatique : il ne vaut jamais décision d'approbation. */
export type ControlStatus = "aucune_anomalie" | "a_verifier" | "avertissements" | "erreurs" | "anomalies_bloquantes";
export const CONTROL_LABEL: Record<ControlStatus, string> = {
  aucune_anomalie: "Aucune anomalie détectée", a_verifier: "Points à vérifier", avertissements: "Avertissements",
  erreurs: "Erreurs à traiter", anomalies_bloquantes: "Anomalies bloquantes",
};
export const DECISION_LABEL: Record<string, string> = {
  brouillon: "Brouillon", soumis_agent: "En attente de décision de l'agent AIM", approuve: "Approuvé par l'agent AIM",
  renvoye: "Renvoyé à l'opérateur",
};

export const controlStatus = (findings: Finding[]): ControlStatus => {
  const s = new Set(findings.map((f) => f.severity));
  if (s.has("bloquant")) return "anomalies_bloquantes";
  if (s.has("erreur")) return "erreurs";
  if (s.has("avertissement")) return "avertissements";
  if (s.has("a_verifier")) return "a_verifier";
  return "aucune_anomalie";
};

export interface Counts { bloquants: number; erreurs: number; avertissements: number; a_verifier: number }

export interface ValidationResult {
  findings: Finding[];
  message: string;
  counts: Counts;
  received_at: string;
}

export interface PlanSummary {
  id: string; status: string; aircraft_id: string; departure: string; destination: string;
  dof: string | null; created_by: string; updated_at: string; open_findings: number;
  blocking_findings: number; received_at: string | null; control_status?: ControlStatus;
}

export interface Decision {
  decision: string; reason: string | null; reference?: string | null; decided_by?: string; agent?: string;
  rule_code?: string; decided_at: string;
}

export interface PlanView {
  id: string; status: string; run: number; created_by: string;
  flight_plan: FlightPlan; findings: Finding[]; open_findings: number; blocking_findings: number;
  counts: Counts; received_at: string | null; filed_at: string | null;
  control_status: ControlStatus; original_flight_plan: FlightPlan | null;
  message: string | null; message_version: string | null;
  amendment_history: Decision[]; agent_decisions: Decision[];
}

export interface Aerodrome { icao_code: string; name: string; country: string; is_open: boolean; status_reason: string | null }
export interface AircraftType { designator: string; model: string; wake_categories: string[] }
export interface Operator { designator: string; name: string; telephony: string | null }

export interface RuleSummary {
  code: string; title: string; case: string; nature: string;
  severity: Severity; source: string; explanation: string;
  amendment_kind: string; amendment: string; plans_affected: number;
}

export interface RuleSettings {
  closed_aerodromes: Aerodrome[];
  state_prefixes: { prefix: string; country: string }[];
  multi_wake_types: AircraftType[];
  firs: string[];
  counts: { aircraft_types: number; aerodromes: number; operators: number };
  loaded_at: string | null;
}

export const emptyCase19 = (): NonNullable<FlightPlan["case19"]> => ({
  endurance: "", persons_on_board: "", emergency_radio: [], survival_equipment: [], jackets: [],
  dinghies: "", aircraft_colour: "", remarks: "", pilot_in_command: "",
});

export const emptyPlan = (): FlightPlan => ({
  case7: { aircraft_id: "" },
  case8: { flight_rules: "I", flight_type: "S" },
  case9: { number: null, aircraft_type: "", wake_category: "M" },
  case10: { equipment: "", surveillance: "" },
  case13: { departure: "", eobt: "" },
  case15: { speed: "", level: "", route: "" },
  case16: { destination: "", total_eet: "", alternates: ["", ""] },
  case18: { items: [] },
  case19: emptyCase19(),
  filing: { same_day: false, head_of_state: false, filed_at: null },
});
