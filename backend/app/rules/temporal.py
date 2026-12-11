"""Contrôles temporels de DOF/ (cahier des charges AIM, §3.5, §3.6, §4.5).

Trois instants à ne pas confondre, tous en UTC :
- RÉCEPTION : horodatage automatique du système à la soumission (ctx.received_at) ;
- DÉPÔT     : moment où l'exploitant dépose le plan (fp.filing.filed_at, sinon = réception) ;
- VOL       : DOF/ + EOBT (case 13). Sans DOF/, première occurrence de l'EOBT après la réception
              (le jour même, sinon le lendemain), ou le jour de réception si « vol le jour même ».

Fenêtre (MANEX AL, cahier des charges ASECNA/SOFIA 09/12/2026, §5-§6) : le vol doit se situer
entre 30 min et 120 h APRÈS LA RÉCEPTION, bornes exactes acceptées. La date de dépôt est conservée
pour information mais n'intervient plus dans la fenêtre. Les changements de date sont gérés par l'arithmétique UTC (EOBT 0010 le lendemain).
Sans heure de réception (ex. journal historique), ces contrôles ne s'appliquent pas.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from ..schema import FlightPlan
from .base import rule
from .helpers import HHMM, agent, ch, correction, finding, opt

MAX_AHEAD = timedelta(hours=120)
MIN_AHEAD = timedelta(minutes=30)


@dataclass
class RuleContext:
    received_at: datetime | None = None   # UTC


def utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _dof_date(v: str | None) -> date | None:
    try:
        return datetime.strptime(v, "%y%m%d").date() if v and len(v) == 6 else None
    except ValueError:
        return None


def flight_datetime(fp: FlightPlan, received: datetime) -> tuple[datetime | None, bool]:
    """(date-heure UTC du vol, date déduite ?)."""
    if not HHMM.match(fp.case13.eobt or ""):
        return None, False
    t = time(int(fp.case13.eobt[:2]), int(fp.case13.eobt[2:]), tzinfo=timezone.utc)
    raw = fp.case18.get("DOF")
    if raw is not None:
        d = _dof_date(raw)
        return (datetime.combine(d, t), False) if d else (None, False)
    flight = datetime.combine(received.date(), t)
    if not fp.filing.same_day and flight < received:
        flight += timedelta(days=1)
    return flight, True


def _fmt(dt: datetime) -> str:
    return dt.strftime("%d/%m/%Y %H%M UTC")


def _delta(td: timedelta) -> str:
    mins = int(td.total_seconds() // 60)
    sign = "-" if mins < 0 else ""
    mins = abs(mins)
    return f"{sign}{mins // 1440} j {mins % 1440 // 60} h {mins % 60:02d} min" if mins >= 1440 \
        else f"{sign}{mins // 60} h {mins % 60:02d} min"


@rule
def temporal(fp: FlightPlan, repo, ctx: RuleContext | None = None):
    if ctx is None or ctx.received_at is None:
        return []
    received = utc(ctx.received_at)
    flight, inferred = flight_datetime(fp, received)
    if flight is None:
        return []  # EOBT ou DOF mal formés : déjà signalés par les règles de syntaxe
    out = []
    dof_value = flight.strftime("%y%m%d")

    if inferred and not fp.filing.same_day:
        out.append(finding("DOF_ABSENT_DEDUIT", "case18.DOF", "",
                           f"DOF/ absent. Convention du système : première occurrence de l'EOBT après la réception "
                           f"({_fmt(received)}), soit le {_fmt(flight)}. Date à confirmer.",
                           agent("case18.DOF", "Confirmer la date du vol avec l'exploitant ; aucune date n'est "
                                 "inscrite sans validation.",
                                 [opt(f"Ajouter DOF/{dof_value}", ch("case18.DOF", dof_value))])))

    if inferred:
        # DOF/ absent : fenêtre MANEX AL IV-3-1-1 sur l'EOBT retenue (jour même ou date déduite)
        if not MIN_AHEAD <= flight - received <= MAX_AHEAD:
            out.append(finding("FPL_DEPOT_FENETRE_MANEX", "case13.eobt", fp.case13.eobt,
                               f"EOBT {_fmt(flight)} : {_delta(flight - received)} après la réception "
                               f"({_fmt(received)}) ; fenêtre 30 min – 120 h",
                               agent("case13.eobt", "Corriger l'EOBT (UTC) ou renseigner DOF/.")))
    elif flight - received < MIN_AHEAD:
        out.append(finding("DOF_DELAI_INSUFFISANT", "case13.eobt", f"{dof_value} {fp.case13.eobt}",
                           f"Vol le {_fmt(flight)} : {_delta(flight - received)} après la réception "
                           f"({_fmt(received)}), minimum 30 min",
                           agent("case13.eobt", "Corriger l'EOBT (UTC) ou la date DOF/.")))
    elif flight - received > MAX_AHEAD:
        out.append(finding("DOF_DELAI_DEPASSE", "case18.DOF", dof_value,
                           f"Vol le {_fmt(flight)} : {_delta(flight - received)} après la réception "
                           f"({_fmt(received)}), maximum 120 h",
                           agent("case18.DOF", "Corriger DOF/, ou déposer le plan plus près de la date du vol.")))

    same_date = flight.date() == received.date()
    if fp.filing.same_day and not same_date:
        today = received.strftime("%y%m%d")
        out.append(finding("JOUR_MEME_INCOHERENT", "case18.DOF", dof_value,
                           f"« Vol le jour même » coché, mais vol le {flight:%d/%m/%Y} "
                           f"et réception le {received:%d/%m/%Y} (UTC)",
                           agent("case18.DOF", "Aligner DOF/ ou décocher la case.",
                                 [opt(f"Mettre DOF/{today}", ch("case18.DOF", today)),
                                  opt("Décocher « Vol le jour même »", ch("filing.same_day", False))])))
    if not fp.filing.same_day and same_date:
        out.append(finding("JOUR_MEME_NON_SIGNALE", "filing.same_day", "",
                           f"Vol le {flight:%d/%m/%Y}, même date UTC que la réception : case non cochée",
                           correction("Cocher « Vol le jour même »", ch("filing.same_day", True))))
    return out
