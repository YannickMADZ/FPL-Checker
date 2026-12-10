import { useState } from "react";
import { AgentReview } from "./components/AgentReview";
import { FlightPlanForm } from "./components/FlightPlanForm";
import { PlanList } from "./components/PlanList";
import { RulesPage } from "./components/RulesPage";
import { UtcClock } from "./components/UtcClock";
import type { FlightPlan, PlanView } from "./types";

type View =
  | { name: "form"; initial?: FlightPlan; planId?: string; key: number }
  | { name: "plans" }
  | { name: "queue" }
  | { name: "rules" }
  | { name: "review"; id: string; from: "plans" | "queue" };

const TITLES: Record<View["name"], string> = {
  form: "Saisie et contrôle du plan de vol", plans: "Plans de vol", queue: "File de l'agent AIM",
  rules: "Règles de contrôle", review: "Examen du plan de vol",
};

function stored(key: string): string {
  try { return localStorage.getItem(key) ?? ""; } catch { return ""; }
}

export default function App() {
  const [user, setUser] = useState(stored("fpl.user"));
  const [view, setView] = useState<View>({ name: "form", key: 0 });
  const [notice, setNotice] = useState<string | null>(null);

  const saveUser = (v: string) => {
    setUser(v);
    try { localStorage.setItem("fpl.user", v); } catch { /* stockage indisponible */ }
  };

  const submitted = (p: PlanView) => {
    setNotice(`Plan ${p.flight_plan.case7.aircraft_id} soumis à l'agent AIM (${p.open_findings} anomalie(s) ouverte(s), dont ${p.blocking_findings} bloquante(s)).`);
    setView({ name: "review", id: p.id, from: "plans" });
  };

  const edit = (p: PlanView) => setView({ name: "form", initial: p.flight_plan, planId: p.id, key: Date.now() });

  return (
    <>
      <header className="topbar">
        <div className="brand">
          <img src="/asecna-logo.png" alt="ASECNA" width={56} height={56} />
          <div><strong>FPL Checker</strong><span>Contrôle des plans de vol OACI</span></div>
        </div>
        <nav>
          <button className={view.name === "form" ? "active" : ""} onClick={() => setView({ name: "form", key: Date.now() })}>Nouveau plan</button>
          <button className={view.name === "plans" ? "active" : ""} onClick={() => setView({ name: "plans" })}>Plans de vol</button>
          <button className={view.name === "queue" ? "active" : ""} onClick={() => setView({ name: "queue" })}>File de l'agent AIM</button>
          <button className={view.name === "rules" ? "active" : ""} onClick={() => setView({ name: "rules" })}>Règles</button>
        </nav>
        <div className="top-right">
          <UtcClock />
          <label className="user">Utilisateur <input value={user} onChange={(e) => saveUser(e.target.value)} placeholder="Nom de l'opérateur ou de l'agent AIM" /></label>
        </div>
      </header>
      <div className="banner"><h1>{TITLES[view.name]}</h1></div>
      {notice && <div className="notice" onClick={() => setNotice(null)}>{notice}</div>}
      <main>
        {view.name === "form" && (
          <FlightPlanForm key={view.key} operator={user} initial={view.initial} planId={view.planId} onSubmitted={submitted} />
        )}
        {view.name === "plans" && <PlanList onOpen={(id) => setView({ name: "review", id, from: "plans" })} />}
        {view.name === "queue" && <PlanList queue onOpen={(id) => setView({ name: "review", id, from: "queue" })} />}
        {view.name === "rules" && <RulesPage />}
        {view.name === "review" && (
          <AgentReview id={view.id} agent={user} onBack={() => setView(view.from === "queue" ? { name: "queue" } : { name: "plans" })} onEdit={edit} />
        )}
      </main>
    </>
  );
}
