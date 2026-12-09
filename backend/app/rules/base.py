"""Types communs du moteur de règles : erreurs (Finding) et amendements proposés."""
from __future__ import annotations

import hashlib
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field

from ..schema import Case18, Case18Item, FlightPlan

Severity = Literal["bloquant", "erreur", "avertissement", "a_verifier"]
AmendmentKind = Literal["correction", "candidats", "agent"]


class Change(BaseModel):
    """Modification d'un champ. `path` : 'case9.wake_category', 'case16.alternates',
    ou 'case18.<INDICATEUR>' (valeur vide = retirer l'indicateur)."""
    path: str
    value: Any


class AmendmentOption(BaseModel):
    label: str
    changes: list[Change]


class Amendment(BaseModel):
    kind: AmendmentKind
    options: list[AmendmentOption] = Field(default_factory=list)
    field: str | None = Field(None, description="Champ à saisir ou corriger à la main")
    hint: str | None = None


class Finding(BaseModel):
    id: str = ""
    code: str
    case: str
    severity: Severity = "erreur"
    nature: str = ""
    title: str = ""
    detail: str
    source: str
    field: str
    current: str = ""
    amendment: Amendment
    explanation: str | None = None

    @property
    def blocking(self) -> bool:
        return self.severity == "bloquant"

    def model_post_init(self, _):
        if not self.id:
            raw = f"{self.code}|{self.field}|{self.current}"
            self.id = hashlib.sha1(raw.encode()).hexdigest()[:12]


# --------------------------------------------------------------------------- application
def _set_case18(case18: Case18, indicator: str, value: str) -> Case18:
    items = [it.model_copy() for it in case18.items]
    for it in items:
        if it.indicator == indicator:
            if value:
                it.value = value
            else:
                items.remove(it)
            return Case18(items=items)
    if value:
        items.append(Case18Item(indicator=indicator, value=value))
    return Case18(items=items)


def apply_changes(fp: FlightPlan, changes: list[Change]) -> FlightPlan:
    """Applique des modifications et renvoie un nouveau FlightPlan (l'original est intact)."""
    data = fp.model_copy(deep=True)
    for ch in changes:
        case, _, attr = ch.path.partition(".")
        if case == "case18":
            data.case18 = _set_case18(data.case18, attr, str(ch.value or "").strip())
            continue
        obj = getattr(data, case)
        if obj is None and case == "case19":
            from ..schema import Case19
            obj = data.case19 = Case19()
        if not attr:
            setattr(data, case, type(obj).model_validate(ch.value))
        else:
            setattr(obj, attr, ch.value)
    return data.sorted_case18() if any(c.path.startswith("case18.") for c in changes) else data


# --------------------------------------------------------------------------- registre
RuleFn = Callable[..., list[Finding]]
REGISTRY: list[RuleFn] = []


def rule(fn: RuleFn) -> RuleFn:
    REGISTRY.append(fn)
    return fn
