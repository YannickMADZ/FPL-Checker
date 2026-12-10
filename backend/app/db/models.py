"""Tables applicatives (SQLAlchemy 2). SQLite en développement, PostgreSQL en production."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class FlightPlanRecord(Base):
    __tablename__ = "flight_plans"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
    created_by: Mapped[str] = mapped_column(String(100))
    aircraft_id: Mapped[str] = mapped_column(String(20), index=True)
    departure: Mapped[str] = mapped_column(String(10))
    destination: Mapped[str] = mapped_column(String(10))
    dof: Mapped[str | None] = mapped_column(String(10), nullable=True)
    payload: Mapped[dict] = mapped_column(JSON)          # FlightPlan complet (avec amendements acceptés)
    # Valeurs ORIGINALES saisies par l'opérateur (dernière soumission) : jamais modifiées par un amendement
    original_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # brouillon | soumis_agent | approuve | renvoye
    status: Mapped[str] = mapped_column(String(20), index=True, default="brouillon")
    run: Mapped[int] = mapped_column(Integer, default=0)  # n° du dernier contrôle
    # Horodatages UTC : réception automatique par le système, dépôt déclaré par l'exploitant
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    filed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    findings: Mapped[list["FindingRecord"]] = relationship(back_populates="flight_plan",
                                                           cascade="all, delete-orphan")


class FindingRecord(Base):
    """Une erreur détectée lors d'un contrôle (validation_results)."""
    __tablename__ = "validation_results"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    flight_plan_id: Mapped[str] = mapped_column(ForeignKey("flight_plans.id"), index=True)
    run: Mapped[int] = mapped_column(Integer)
    finding_key: Mapped[str] = mapped_column(String(20))   # stable : règle + champ + valeur
    rule_code: Mapped[str] = mapped_column(String(40))
    case_no: Mapped[str] = mapped_column(String(10))
    severity: Mapped[str] = mapped_column(String(20))       # bloquant | erreur | avertissement | a_verifier
    nature: Mapped[str] = mapped_column(String(20), default="")
    title: Mapped[str] = mapped_column(String(120), default="")
    detail: Mapped[str] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(Text, nullable=True)
    field: Mapped[str] = mapped_column(String(60))
    current: Mapped[str] = mapped_column(Text, default="")
    amendment: Mapped[dict] = mapped_column(JSON)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    flight_plan: Mapped[FlightPlanRecord] = relationship(back_populates="findings")


class AmendmentDecision(Base):
    """Décision prise sur un amendement proposé (par l'opérateur ou l'agent)."""
    __tablename__ = "amendments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    flight_plan_id: Mapped[str] = mapped_column(ForeignKey("flight_plans.id"), index=True)
    run: Mapped[int] = mapped_column(Integer)
    finding_key: Mapped[str] = mapped_column(String(20))
    rule_code: Mapped[str] = mapped_column(String(40))
    # accepte | modifie | rejete (écart conservé) | arbitre (bloquant levé par arbitrage documenté)
    decision: Mapped[str] = mapped_column(String(20))
    changes: Mapped[list | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference: Mapped[str | None] = mapped_column(Text, nullable=True)  # pièce justificative de l'arbitrage
    decided_by: Mapped[str] = mapped_column(String(100))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AgentDecision(Base):
    __tablename__ = "agent_decisions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    flight_plan_id: Mapped[str] = mapped_column(ForeignKey("flight_plans.id"), index=True)
    agent: Mapped[str] = mapped_column(String(100))
    decision: Mapped[str] = mapped_column(String(20))        # approuve | renvoye
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class FplMessageRecord(Base):
    __tablename__ = "fpl_messages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    flight_plan_id: Mapped[str] = mapped_column(ForeignKey("flight_plans.id"), index=True)
    run: Mapped[int] = mapped_column(Integer)
    version: Mapped[str] = mapped_column(String(20))         # traite | definitif
    message: Mapped[str] = mapped_column(Text)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ReferenceCandidate(Base):
    """Donnée approuvée par l'agent mais absente des référentiels : à vérifier puis ajouter."""
    __tablename__ = "reference_candidates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    kind: Mapped[str] = mapped_column(String(20))            # aerodrome | type | exploitant
    value: Mapped[str] = mapped_column(String(40))
    flight_plan_id: Mapped[str] = mapped_column(ForeignKey("flight_plans.id"))
    approved_by: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="a_verifier")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
