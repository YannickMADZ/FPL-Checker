"""API FastAPI : référentiels, contrôle, cycle de vie du plan et validation par l'agent.

Lancer : uvicorn app.api.main:app --reload   (documentation : http://localhost:8000/docs)
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import __doc__ as app_doc
from ..config import get_settings
from ..db.models import (AgentDecision, AmendmentDecision, FlightPlanRecord, FplMessageRecord,
                         ReferenceCandidate)
from ..db.session import get_session, init_db
from ..fpl_message import parse_fpl_message
from ..reference.repo import get_repo, reload_repo
from ..rules import Finding
from ..rules.catalog import CATALOG, NATURES, SEVERITY_ORDER
from ..db.models import FindingRecord
from sqlalchemy import func
from ..schema import FlightPlan
from ..services import workflow as wf
from ..services.explanations import get_explainer


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    get_repo()
    if settings.rag_enabled:   # charge les modèles avant la première requête
        get_explainer()
    yield


settings = get_settings()
app = FastAPI(title="FPL Checker", description=app_doc, version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["*"], allow_headers=["*"])


# --------------------------------------------------------------------------- modèles d'échange
class ValidationResult(BaseModel):
    findings: list[Finding]
    message: str
    counts: dict[str, int]
    received_at: datetime


class SubmitRequest(BaseModel):
    operator: str
    flight_plan: FlightPlan


class AmendmentRequest(BaseModel):
    agent: str
    decision: Literal["accepte", "modifie", "rejete", "arbitre"]
    option_index: int | None = None
    value: Any = None
    reason: str | None = None
    reference: str | None = None   # pièce justificative d'un arbitrage


class AgentRequest(BaseModel):
    agent: str
    reason: str | None = None


class ParseRequest(BaseModel):
    message: str


def _utc(dt: datetime | None) -> datetime | None:
    """SQLite perd le fuseau : toute date stockée est en UTC, on le rend explicite."""
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def _counts(findings) -> dict[str, int]:
    sev = [f["severity"] if isinstance(f, dict) else f.severity for f in findings]
    return {"bloquants": sev.count("bloquant"), "erreurs": sev.count("erreur"),
            "avertissements": sev.count("avertissement"), "a_verifier": sev.count("a_verifier")}


def _errors(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except wf.WorkflowError as e:
        raise HTTPException(409, str(e)) from e


def _plan_view(session: Session, rec: FlightPlanRecord) -> dict:
    kept = wf.kept_keys(session, rec.id)
    findings = []
    for f in wf.current_findings(session, rec):
        d = kept.get(f.finding_key)
        findings.append({
            "id": f.finding_key, "code": f.rule_code, "case": f.case_no, "severity": f.severity,
            "nature": f.nature, "title": f.title,
            "detail": f.detail, "source": f.source, "field": f.field, "current": f.current,
            "amendment": f.amendment, "explanation": f.explanation,
            "status": ("arbitre" if d.decision == "arbitre" else "conserve") if d else "ouvert",
            "kept_reason": d.reason if d else None, "kept_reference": d.reference if d else None,
        })
    msg = wf.latest_message(session, rec.id)
    history = lambda model: [  # noqa: E731
        {k: _utc(v) if isinstance(v := getattr(r, k), datetime) else v for k in r.__table__.columns.keys()}
        for r in session.scalars(select(model).where(model.flight_plan_id == rec.id)
                                 .order_by(model.decided_at))]
    return {
        "id": rec.id, "status": rec.status, "run": rec.run, "created_by": rec.created_by,
        "created_at": _utc(rec.created_at), "updated_at": _utc(rec.updated_at),
        "flight_plan": rec.payload, "findings": findings, "counts": _counts(findings),
        "open_findings": sum(1 for f in findings if f["status"] == "ouvert"),
        "blocking_findings": sum(1 for f in findings if f["severity"] == "bloquant" and f["status"] != "arbitre"),
        "control_status": wf.control_status(findings),
        "original_flight_plan": rec.original_payload,
        "received_at": _utc(rec.received_at), "filed_at": _utc(rec.filed_at),
        "message": msg.message if msg else None, "message_version": msg.version if msg else None,
        "amendment_history": history(AmendmentDecision), "agent_decisions": history(AgentDecision),
    }


# --------------------------------------------------------------------------- santé
@app.get("/health")
def health():
    repo = get_repo()
    return {"status": "ok", "reference_loaded_at": repo.loaded_at, "explainer": get_explainer().name}


# --------------------------------------------------------------------------- référentiels
@app.get("/ref/aerodromes")
def ref_aerodromes(q: str = "", limit: int = Query(15, le=100)):
    return [a.__dict__ | {"is_open": a.is_open} for a in get_repo().search_aerodromes(q, limit)]


@app.get("/ref/aircraft-types")
def ref_types(q: str = "", limit: int = Query(15, le=100)):
    return [t.__dict__ for t in get_repo().search_types(q, limit)]


@app.get("/ref/operators")
def ref_operators(q: str = "", limit: int = Query(15, le=100)):
    return [o.__dict__ for o in get_repo().search_operators(q, limit)]


@app.post("/ref/reload")
def ref_reload():
    """À appeler après `python -m app.reference.ingest` pour recharger les référentiels."""
    repo = reload_repo()
    return {"reloaded": True, "loaded_at": repo.loaded_at}


@app.get("/ref/firs")
def ref_firs():
    """Liste initiale des FIR proposées pour EET/ (non exhaustive : saisie manuelle possible)."""
    return get_repo().firs


@app.get("/time")
def server_time():
    """Horloge de référence du système (UTC)."""
    return {"utc": wf.utcnow()}


@app.get("/ref/candidates")
def ref_candidates(session: Session = Depends(get_session)):
    rows = session.scalars(select(ReferenceCandidate).order_by(ReferenceCandidate.created_at.desc()))
    return [{k: getattr(r, k) for k in r.__table__.columns.keys()} for r in rows]


@app.get("/rules")
def rules(session: Session = Depends(get_session)):
    """Vue d'ensemble du moteur : règles, gravité, nature, référence, amendement et fréquence."""
    counts = dict(session.execute(
        select(FindingRecord.rule_code, func.count(func.distinct(FindingRecord.flight_plan_id)))
        .group_by(FindingRecord.rule_code)).all())
    out = [{"code": code, "title": i.title, "case": i.case, "nature": i.nature, "severity": i.severity,
            "source": i.source, "explanation": i.explanation, "amendment_kind": i.amendment_kind,
            "amendment": i.amendment, "plans_affected": counts.get(code, 0)} for code, i in CATALOG.items()]
    out.sort(key=lambda r: (NATURES.index(r["nature"]), SEVERITY_ORDER[r["severity"]], r["code"]))
    return out


@app.get("/rules/settings")
def rules_settings():
    """Paramètres propres à l'exploitation, lus dans les référentiels chargés."""
    repo = get_repo()
    return {
        "closed_aerodromes": [a.__dict__ for a in repo.aerodromes.values() if not a.is_open],
        "state_prefixes": [{"prefix": p, "country": c} for p, c in repo.state_prefixes],
        "multi_wake_types": [t.__dict__ for t in repo.aircraft_types.values() if len(t.wake_categories) > 1],
        "firs": repo.firs,
        "counts": {"aircraft_types": len(repo.aircraft_types), "aerodromes": len(repo.aerodromes),
                   "operators": len(repo.operators)},
        "loaded_at": repo.loaded_at,
    }


@app.get("/help/{case}")
def help_case(case: str):
    return get_explainer().help(case)


@app.post("/findings/explain")
def explain_finding(f: Finding):
    """Explication documentée d'UNE anomalie (RAG si activé), demandée par l'interface au clic.
    Sans preuve documentaire, le texte se termine par « À vérifier par l'agent AIM »."""
    explainer = get_explainer()
    return {"explanation": explainer.explain(f), "engine": explainer.name}


# --------------------------------------------------------------------------- contrôle
@app.post("/flight-plans/validate", response_model=ValidationResult)
def validate(fp: FlightPlan):
    """Contrôle sans enregistrer : erreurs, amendements proposés et aperçu du message FPL."""
    received = wf.utcnow()  # réception provisoire : l'heure réelle est figée à la soumission
    findings, message = wf.evaluate(fp.sorted_case18(), received)
    return ValidationResult(findings=findings, message=message, counts=_counts(findings), received_at=received)


@app.post("/fpl-message/parse", response_model=FlightPlan)
def parse_message(req: ParseRequest):
    """Convertit un message FPL texte en plan structuré (outil de test et de reprise)."""
    try:
        return parse_fpl_message(req.message)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


# --------------------------------------------------------------------------- cycle de vie
@app.post("/flight-plans")
def create_plan(req: SubmitRequest, session: Session = Depends(get_session)):
    rec = wf.submit(session, req.flight_plan, req.operator)
    return _plan_view(session, rec)


@app.get("/flight-plans")
def list_plans(status: str | None = None, limit: int = Query(50, le=500),
               session: Session = Depends(get_session)):
    stmt = select(FlightPlanRecord).order_by(FlightPlanRecord.updated_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(FlightPlanRecord.status == status)
    out = []
    for r in session.scalars(stmt):
        out.append({"id": r.id, "status": r.status, "aircraft_id": r.aircraft_id, "departure": r.departure,
                    "destination": r.destination, "dof": r.dof, "created_by": r.created_by,
                    "updated_at": _utc(r.updated_at), "received_at": _utc(r.received_at),
                    "open_findings": len(wf.open_findings(session, r)),
                    "control_status": wf.control_status(wf.current_findings(session, r)),
                    "blocking_findings": len(wf.blocking_findings(session, r))})
    return out


@app.get("/agent/queue")
def agent_queue(session: Session = Depends(get_session)):
    return list_plans(status="soumis_agent", limit=500, session=session)


@app.get("/flight-plans/{plan_id}")
def get_plan(plan_id: str, session: Session = Depends(get_session)):
    return _plan_view(session, _errors(wf._get, session, plan_id))


@app.put("/flight-plans/{plan_id}")
def resubmit_plan(plan_id: str, req: SubmitRequest, session: Session = Depends(get_session)):
    rec = _errors(wf.resubmit, session, plan_id, req.flight_plan, req.operator)
    return _plan_view(session, rec)


@app.post("/flight-plans/{plan_id}/findings/{finding_key}/decision")
def decide(plan_id: str, finding_key: str, req: AmendmentRequest, session: Session = Depends(get_session)):
    rec = _errors(wf.decide_amendment, session, plan_id, finding_key, req.decision, req.agent,
                  option_index=req.option_index, value=req.value, reason=req.reason, reference=req.reference)
    return _plan_view(session, rec)


@app.post("/flight-plans/{plan_id}/approve")
def approve(plan_id: str, req: AgentRequest, session: Session = Depends(get_session)):
    rec = _errors(wf.approve, session, plan_id, req.agent, req.reason)
    return _plan_view(session, rec)


@app.post("/flight-plans/{plan_id}/return")
def return_plan(plan_id: str, req: AgentRequest, session: Session = Depends(get_session)):
    rec = _errors(wf.return_to_operator, session, plan_id, req.agent, req.reason or "")
    return _plan_view(session, rec)


@app.get("/flight-plans/{plan_id}/messages")
def messages(plan_id: str, session: Session = Depends(get_session)):
    rows = session.scalars(select(FplMessageRecord).where(FplMessageRecord.flight_plan_id == plan_id)
                           .order_by(FplMessageRecord.generated_at))
    return [{"run": r.run, "version": r.version, "message": r.message, "generated_at": _utc(r.generated_at)}
            for r in rows]
