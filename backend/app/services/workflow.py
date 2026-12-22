"""Cycle de vie d'un plan de vol : contrôle, amendements, validation par l'agent.

brouillon -> soumis_agent -> approuve
                   │  ▲
                   ▼  │ (nouvelle soumission)
                 renvoye

Aucune erreur n'empêche la SOUMISSION : le plan est toujours transmis à l'agent AIM, dernier
approbateur. Une anomalie BLOQUANTE suspend l'APPROBATION jusqu'à sa correction ou son ARBITRAGE
DOCUMENTÉ (motif + pièce justificative) ; les autres peuvent être conservées avec un motif.
Les valeurs originales saisies sont conservées (original_payload) : aucune correction automatique.
Le STATUT DU CONTRÔLE (résultat des règles) ne se confond pas avec la DÉCISION (statut du plan).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import (AgentDecision, AmendmentDecision, FindingRecord, FlightPlanRecord,
                         FplMessageRecord, ReferenceCandidate)
from ..fpl_message import to_fpl_message
from ..reference.repo import get_repo
from datetime import datetime, timezone

from ..rules import Change, Finding, RuleContext, apply_changes, run_rules
from ..schema import FlightPlan
from .explanations import StaticExplainer, get_explainer  # noqa: F401

REFERENCE_KINDS = {"AERODROME_INCONNU": "aerodrome", "TYPE_INCONNU": "type", "EXPLOITANT_INCONNU": "exploitant"}


class WorkflowError(ValueError):
    """Action impossible dans l'état actuel (ex. approuver un plan déjà approuvé)."""


# --------------------------------------------------------------------------- contrôle seul
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def evaluate(fp: FlightPlan, received_at: datetime | None = None) -> tuple[list[Finding], str]:
    """Contrôle complet. `received_at` (UTC) = heure de réception ; maintenant par défaut.

    Les explications jointes ici sont celles du catalogue (instantanées). L'explication documentée
    (RAG : bge-m3 + reranker + Claude, plusieurs secondes par anomalie) est calculée À LA DEMANDE,
    anomalie par anomalie (POST /findings/explain) : le contrôle en direct reste immédiat."""
    findings = run_rules(fp, get_repo(), RuleContext(received_at=received_at or utcnow()))
    static = StaticExplainer()
    for f in findings:
        f.explanation = static.explain(f)
    return findings, to_fpl_message(fp)


# --------------------------------------------------------------------------- helpers
def _get(session: Session, plan_id: str) -> FlightPlanRecord:
    rec = session.get(FlightPlanRecord, plan_id)
    if rec is None:
        raise LookupError(f"Plan de vol {plan_id} introuvable")
    return rec


def _sync_columns(rec: FlightPlanRecord, fp: FlightPlan) -> None:
    rec.payload = fp.model_dump()
    rec.aircraft_id = fp.case7.aircraft_id
    rec.departure = fp.case13.departure
    rec.destination = fp.case16.destination
    rec.dof = fp.case18.get("DOF")
    rec.filed_at = fp.filing.filed_at


def control_status(findings) -> str:
    """Résultat du contrôle automatique, distinct de la décision de l'agent AIM."""
    sev = {f.severity if hasattr(f, "severity") else f["severity"] for f in findings}
    for s, label in (("bloquant", "anomalies_bloquantes"), ("erreur", "erreurs"),
                     ("avertissement", "avertissements"), ("a_verifier", "a_verifier")):
        if s in sev:
            return label
    return "aucune_anomalie"


def _process(session: Session, rec: FlightPlanRecord) -> None:
    """Rejoue toutes les règles, enregistre les erreurs et le message FPL traité."""
    fp = FlightPlan.model_validate(rec.payload)
    received = rec.received_at.replace(tzinfo=timezone.utc) if rec.received_at and rec.received_at.tzinfo is None \
        else rec.received_at
    findings, message = evaluate(fp, received)
    rec.run += 1
    for f in findings:
        session.add(FindingRecord(flight_plan_id=rec.id, run=rec.run, finding_key=f.id, rule_code=f.code,
                                  case_no=f.case, severity=f.severity, nature=f.nature, title=f.title,
                                  detail=f.detail, source=f.source,
                                  field=f.field, current=f.current, amendment=f.amendment.model_dump(),
                                  explanation=f.explanation))
    session.add(FplMessageRecord(flight_plan_id=rec.id, run=rec.run, version="traite", message=message))
    rec.status = "soumis_agent"


def kept_keys(session: Session, plan_id: str) -> dict[str, AmendmentDecision]:
    """Écarts conservés (amendement rejeté avec motif) : ils restent valables tant que la
    même règle signale la même valeur sur le même champ."""
    rows = session.scalars(select(AmendmentDecision).where(AmendmentDecision.flight_plan_id == plan_id,
                                                           AmendmentDecision.decision.in_(("rejete", "arbitre"))))
    return {r.finding_key: r for r in rows}


def current_findings(session: Session, rec: FlightPlanRecord) -> list[FindingRecord]:
    return list(session.scalars(select(FindingRecord).where(FindingRecord.flight_plan_id == rec.id,
                                                            FindingRecord.run == rec.run)))


def open_findings(session: Session, rec: FlightPlanRecord) -> list[FindingRecord]:
    kept = kept_keys(session, rec.id)
    return [f for f in current_findings(session, rec) if f.finding_key not in kept]


def blocking_findings(session: Session, rec: FlightPlanRecord) -> list[FindingRecord]:
    """Anomalies bloquantes du dernier contrôle, ni corrigées ni arbitrées : elles suspendent l'approbation."""
    kept = kept_keys(session, rec.id)
    return [f for f in current_findings(session, rec)
            if f.severity == "bloquant" and not (f.finding_key in kept and kept[f.finding_key].decision == "arbitre")]


def latest_message(session: Session, plan_id: str) -> FplMessageRecord | None:
    return session.scalars(select(FplMessageRecord).where(FplMessageRecord.flight_plan_id == plan_id)
                           .order_by(FplMessageRecord.generated_at.desc())).first()


# --------------------------------------------------------------------------- opérateur
def submit(session: Session, fp: FlightPlan, operator: str) -> FlightPlanRecord:
    rec = FlightPlanRecord(created_by=operator, payload={}, aircraft_id="", departure="", destination="",
                           received_at=utcnow())   # réception : horodatage automatique UTC
    _sync_columns(rec, fp.sorted_case18())
    rec.original_payload = fp.model_dump(mode="json")   # valeurs saisies, jamais modifiées ensuite
    session.add(rec)
    session.flush()
    _process(session, rec)
    session.commit()
    return rec


def resubmit(session: Session, plan_id: str, fp: FlightPlan, operator: str) -> FlightPlanRecord:
    rec = _get(session, plan_id)
    if rec.status not in ("renvoye", "brouillon"):
        raise WorkflowError(f"Le plan est « {rec.status} » : seul un plan renvoyé peut être resoumis")
    rec.received_at = utcnow()   # nouvelle réception après renvoi
    _sync_columns(rec, fp.sorted_case18())
    rec.original_payload = fp.model_dump(mode="json")
    _process(session, rec)
    session.commit()
    return rec


# --------------------------------------------------------------------------- agent
def _require_pending(rec: FlightPlanRecord) -> None:
    if rec.status != "soumis_agent":
        raise WorkflowError(f"Le plan est « {rec.status} » : action réservée aux plans soumis à l'agent")


def decide_amendment(session: Session, plan_id: str, finding_key: str, decision: str, agent: str,
                     option_index: int | None = None, value=None, reason: str | None = None,
                     reference: str | None = None) -> FlightPlanRecord:
    """accepte (option proposée), modifie (valeur saisie), rejete (écart non bloquant conservé, motif
    obligatoire) ou arbitre (anomalie bloquante levée : motif ET pièce justificative obligatoires).
    Aucune correction n'est appliquée sans cette décision explicite ; après une modification du plan,
    toutes les règles sont rejouées."""
    rec = _get(session, plan_id)
    _require_pending(rec)
    f = next((x for x in current_findings(session, rec) if x.finding_key == finding_key), None)
    if f is None:
        raise LookupError("Erreur introuvable dans le dernier contrôle (le plan a peut-être changé)")

    changes: list[Change] = []
    if decision == "accepte":
        options = f.amendment.get("options", [])
        if option_index is None or not 0 <= option_index < len(options):
            raise WorkflowError("Choisir l'une des options proposées (option_index)")
        changes = [Change.model_validate(c) for c in options[option_index]["changes"]]
    elif decision == "modifie":
        path = f.amendment.get("field") or f.field
        changes = [Change(path=path, value=value)]
    elif decision == "rejete":
        if f.severity == "bloquant":
            raise WorkflowError("Anomalie bloquante : la corriger, ou l'arbitrer avec un motif et une pièce "
                                "justificative (décision « arbitre »)")
        if not (reason or "").strip():
            raise WorkflowError("Un motif est obligatoire pour conserver un écart")
    elif decision == "arbitre":
        if f.severity != "bloquant":
            raise WorkflowError("L'arbitrage documenté est réservé aux anomalies bloquantes")
        if not (reason or "").strip() or not (reference or "").strip():
            raise WorkflowError("Arbitrage documenté : motif et pièce justificative (référence) obligatoires")
    else:
        raise WorkflowError("decision doit valoir accepte, modifie, rejete ou arbitre")

    session.add(AmendmentDecision(flight_plan_id=rec.id, run=rec.run, finding_key=finding_key,
                                  rule_code=f.rule_code, decision=decision,
                                  changes=[c.model_dump() for c in changes] or None,
                                  reason=reason, reference=reference, decided_by=agent))
    if changes:
        fp = apply_changes(FlightPlan.model_validate(rec.payload), changes)
        _sync_columns(rec, fp)
        _process(session, rec)  # nouveau contrôle du plan amendé
    session.commit()
    return rec


def approve(session: Session, plan_id: str, agent: str, reason: str | None = None) -> FlightPlanRecord:
    """Approbation finale. Les écarts encore ouverts sont conservés avec le motif fourni."""
    rec = _get(session, plan_id)
    _require_pending(rec)
    blocking = blocking_findings(session, rec)
    if blocking:
        codes = ", ".join(sorted({f.rule_code for f in blocking}))
        raise WorkflowError(f"Approbation suspendue : {len(blocking)} anomalie(s) bloquante(s) à corriger ou à "
                            f"arbitrer ({codes})")
    remaining = open_findings(session, rec)
    if remaining and not (reason or "").strip():
        codes = ", ".join(sorted({f.rule_code for f in remaining}))
        raise WorkflowError(f"{len(remaining)} écart(s) non traité(s) ({codes}) : "
                            "donner un motif pour les conserver, ou traiter chaque amendement")
    for f in remaining:
        session.add(AmendmentDecision(flight_plan_id=rec.id, run=rec.run, finding_key=f.finding_key,
                                      rule_code=f.rule_code, decision="rejete", reason=reason,
                                      decided_by=agent))
    # Données approuvées absentes des bases -> à vérifier puis ajouter aux référentiels
    kept = kept_keys(session, rec.id) | {f.finding_key: None for f in remaining}
    for f in current_findings(session, rec):
        if f.rule_code in REFERENCE_KINDS and f.finding_key in kept:
            session.add(ReferenceCandidate(kind=REFERENCE_KINDS[f.rule_code], value=f.current,
                                           flight_plan_id=rec.id, approved_by=agent))
    fp = FlightPlan.model_validate(rec.payload)
    session.add(FplMessageRecord(flight_plan_id=rec.id, run=rec.run, version="definitif",
                                 message=to_fpl_message(fp)))
    session.add(AgentDecision(flight_plan_id=rec.id, agent=agent, decision="approuve", reason=reason))
    rec.status = "approuve"
    session.commit()
    return rec


def return_to_operator(session: Session, plan_id: str, agent: str, reason: str) -> FlightPlanRecord:
    rec = _get(session, plan_id)
    _require_pending(rec)
    if not (reason or "").strip():
        raise WorkflowError("Un motif est obligatoire pour renvoyer le plan")
    session.add(AgentDecision(flight_plan_id=rec.id, agent=agent, decision="renvoye", reason=reason))
    rec.status = "renvoye"
    session.commit()
    return rec
