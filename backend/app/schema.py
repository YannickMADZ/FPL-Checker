"""Contrat de données unique : le plan de vol OACI, case par case (Doc 4444, Appendice 2).

Le schéma impose la STRUCTURE (quelles cases, quels types). Les FORMATS (AAAAHHMM,
N0450, F350…) sont contrôlés par les règles de syntaxe du moteur : une donnée mal
formée est signalée avec un amendement proposé, mais n'empêche jamais le traitement.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

# Ordre des indicateurs de la case 18 dans l'Appendice 2
CASE18_ORDER = ["STS", "PBN", "NAV", "COM", "DAT", "SUR", "DEP", "DEST", "DOF", "REG",
                "EET", "SEL", "TYP", "CODE", "DLE", "OPR", "ORGN", "PER", "ALTN",
                "RALT", "TALT", "RIF", "RMK"]


class Case7(BaseModel):
    aircraft_id: str = Field("", description="Identification de l'aéronef (≤ 7 caractères)")


class Case8(BaseModel):
    flight_rules: str = Field("", description="I, V, Y ou Z")
    flight_type: str = Field("", description="S, N, G, M ou X")


class Case9(BaseModel):
    number: int | None = Field(None, description="Nombre d'aéronefs (vols en formation)")
    aircraft_type: str = Field("", description="Indicatif Doc 8643 ou ZZZZ")
    wake_category: str = Field("", description="L, M, H ou J")


class Case10(BaseModel):
    equipment: str = Field("", description="Case 10a : équipement COM/NAV/approche, ex. SDFGHIRWXY")
    surveillance: str = Field("", description="Case 10b : équipement de surveillance, ex. S ou LB1D1")


class Case13(BaseModel):
    departure: str = Field("", description="Aérodrome de départ (OACI) ou ZZZZ / AFIL")
    eobt: str = Field("", description="Heure estimée de départ du poste, HHMM")


class Case15(BaseModel):
    speed: str = Field("", description="K0830, N0485 ou M082")
    level: str = Field("", description="F290, S1130, A045, M0840 ou VFR")
    route: str = Field("", description="Route, ex. DCT LISIT UA403 BZ")


class Case16(BaseModel):
    destination: str = Field("", description="Aérodrome de destination ou ZZZZ")
    total_eet: str = Field("", description="Durée totale estimée, HHMM")
    alternates: list[str] = Field(default_factory=list, description="0 à 2 aérodromes de dégagement")


class Case18Item(BaseModel):
    indicator: str = Field(description="Ex. PBN, DOF, REG, STS")
    value: str = ""


class Case18(BaseModel):
    items: list[Case18Item] = Field(default_factory=list)

    def get(self, indicator: str) -> str | None:
        for it in self.items:
            if it.indicator == indicator:
                return it.value
        return None

    def values(self, indicator: str) -> list[str]:
        v = self.get(indicator)
        return v.split() if v else []


class Case19(BaseModel):
    endurance: str = Field("", description="E/ autonomie HHMM")
    persons_on_board: str = Field("", description="P/ nombre de personnes ou TBN")
    emergency_radio: list[str] = Field(default_factory=list, description="U, V, E")
    survival_equipment: list[str] = Field(default_factory=list, description="P, D, M, J")
    jackets: list[str] = Field(default_factory=list, description="L, F, U, V")
    dinghies: str = ""
    aircraft_colour: str = ""
    remarks: str = ""
    pilot_in_command: str = ""


class Filing(BaseModel):
    """Informations de dépôt (hors message FPL) utilisées par les contrôles temporels.

    - date de DÉPÔT : moment où l'exploitant dépose le plan (saisi, sinon = réception) ;
    - date de RÉCEPTION : horodatage UTC automatique du système à la soumission ;
    - date du VOL : DOF/ (ou déduite) + EOBT de la case 13.
    """
    same_day: bool = Field(False, description="Vol prévu le jour même (UTC) de la réception du FPL")
    head_of_state: bool = Field(False, description="Chef d'État à bord (déclaré par l'opérateur)")
    filed_at: datetime | None = Field(None, description="Date et heure UTC de dépôt, si différente de la réception")


class FlightPlan(BaseModel):
    case7: Case7 = Field(default_factory=Case7)
    case8: Case8 = Field(default_factory=Case8)
    case9: Case9 = Field(default_factory=Case9)
    case10: Case10 = Field(default_factory=Case10)
    case13: Case13 = Field(default_factory=Case13)
    case15: Case15 = Field(default_factory=Case15)
    case16: Case16 = Field(default_factory=Case16)
    case18: Case18 = Field(default_factory=Case18)
    case19: Case19 | None = None
    filing: Filing = Field(default_factory=Filing)

    def sorted_case18(self) -> "FlightPlan":
        """Copie avec la case 18 dans l'ordre de l'Appendice 2 (indicateurs inconnus à la fin)."""
        rank = {k: i for i, k in enumerate(CASE18_ORDER)}
        items = sorted(self.case18.items, key=lambda it: rank.get(it.indicator, len(rank)))
        return self.model_copy(update={"case18": Case18(items=items)}, deep=True)
