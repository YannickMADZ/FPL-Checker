"""Moteur de règles : signale toutes les erreurs et propose un amendement pour chacune.

Il ne bloque jamais : `run_rules` renvoie une liste (éventuellement vide) d'erreurs,
le traitement continue toujours jusqu'à l'agent.
"""
from __future__ import annotations

from ..schema import FlightPlan
from . import case18, coherence, reference, syntax, temporal  # noqa: F401  (enregistre les règles)
from .base import REGISTRY, Amendment, AmendmentOption, Change, Finding, apply_changes
from .catalog import CATALOG, SEVERITY_ORDER
from .temporal import RuleContext

__all__ = ["run_rules", "apply_changes", "Finding", "Amendment", "AmendmentOption", "Change", "CATALOG",
           "RuleContext", "SEVERITY_ORDER"]


def _case_key(f: Finding):
    first = "".join(c for c in f.case.split("/")[0] if c.isdigit())
    return (int(first) if first else 99, f.case, SEVERITY_ORDER.get(f.severity, 9), f.code)


def run_rules(fp: FlightPlan, repo, ctx: RuleContext | None = None) -> list[Finding]:
    """Toutes les règles. `ctx.received_at` (UTC) active les contrôles temporels de DOF/."""
    findings: list[Finding] = []
    for fn in REGISTRY:
        findings.extend(fn(fp, repo, ctx))
    # une même erreur (même règle, même champ, même valeur) n'apparaît qu'une fois
    unique = {f.id: f for f in findings}
    return sorted(unique.values(), key=_case_key)
