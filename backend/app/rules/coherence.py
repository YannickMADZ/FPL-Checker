"""Niveau 3 : cohérence entre cases (Appendice 2 et règles confirmées par l'exploitant)."""
from __future__ import annotations

import re

from ..schema import FlightPlan
from .base import rule
from .helpers import agent, ch, correction, finding, minutes, opt


@rule
def sts_head(fp: FlightPlan, repo, ctx=None):
    ident = fp.case7.aircraft_id
    sts = fp.case18.values("STS")
    # Statut établi par une information disponible, jamais supposé :
    # case « Chef d'État à bord » cochée, ou indicatif présidentiel (préfixe pays + n° 1).
    reasons = (["case « Chef d'État à bord » cochée"] if fp.filing.head_of_state else []) + \
              ([f"indicatif présidentiel {ident}"] if repo.is_presidential(ident) else [])
    if reasons and "HEAD" not in sts:
        new = " ".join(["HEAD", *sts])
        return [finding("STS_HEAD_MANQUANT", "case18.STS", " ".join(sts),
                        f"Vol avec chef d'État ({' ; '.join(reasons)}) sans STS/HEAD",
                        correction(f"Ajouter STS/{new}", ch("case18.STS", new)))]
    return []


@rule
def zzzz(fp: FlightPlan, repo, ctx=None):
    out, c18 = [], fp.case18
    if fp.case9.aircraft_type == "ZZZZ" and not c18.get("TYP"):
        out.append(finding("ZZZZ_TYP_MANQUANT", "case18.TYP", "", "Type ZZZZ sans TYP/ en case 18",
                           agent("case18.TYP", "Saisir le type d'aéronef après TYP/.")))
    if fp.case13.departure == "ZZZZ" and not c18.get("DEP"):
        out.append(finding("ZZZZ_DEP_MANQUANT", "case18.DEP", "", "Départ ZZZZ sans DEP/ en case 18",
                           agent("case18.DEP", "Saisir le nom et l'emplacement de l'aérodrome après DEP/.")))
    if fp.case13.departure == "AFIL" and not c18.get("DEP"):
        out.append(finding("AFIL_DEP_MANQUANT", "case18.DEP", "", "AFIL en case 13 sans DEP/ en case 18",
                           agent("case18.DEP", "Saisir l'indicateur de l'organisme ATS après DEP/.")))
    # Le rôle de l'aérodrome détermine l'indicateur : destination -> DEST/, dégagement -> ALTN/
    if fp.case16.destination == "ZZZZ" and not c18.get("DEST"):
        out.append(finding("ZZZZ_DEST_MANQUANT", "case18.DEST", "",
                           "Aérodrome de destination ZZZZ sans DEST/ en case 18",
                           agent("case18.DEST", "Saisir le nom et l'emplacement de l'aérodrome après DEST/.")))
    # V1 : pas de contrôle conditionnel ALTN/ lié aux dégagements (cahier des charges 09/12/2026, §4.3)
    return out


@rule
def equipment(fp: FlightPlan, repo, ctx=None):
    out, eq, c18 = [], fp.case10.equipment or "", fp.case18
    if "R" in _codes_of(eq) and not c18.get("PBN"):
        out.append(finding("PBN_MANQUANT", "case18.PBN", "", "Lettre R en case 10 sans PBN/ en case 18",
                           agent("case18.PBN", "Saisir les niveaux PBN après PBN/, ex. A1B1C1D1.",
                                 [opt("Retirer R de la case 10", ch("case10.equipment", eq.replace("R", "")))])))
    if "Z" in _codes_of(eq) and not any(c18.get(k) for k in ("COM", "NAV", "DAT")):
        out.append(finding("EQUIP_Z_SANS_PRECISION", "case18.NAV", "",
                           "Lettre Z en case 10 sans COM/, NAV/ ni DAT/ en case 18",
                           agent("case18.NAV", "Préciser l'équipement après COM/, NAV/ ou DAT/.")))
    return out


@rule
def transitions(fp: FlightPlan, repo, ctx=None):
    r = fp.case8.flight_rules
    tokens = fp.case15.route.split()
    # Une transition s'écrit « VFR » / « IFR » seul, ou en niveau d'un groupe point/vitesse-niveau
    # (ex. NAXAL/N0180VFR = passage en VFR à NAXAL).
    has_vfr = any(t == "VFR" or ("/" in t and t.endswith("VFR")) for t in tokens)
    has_ifr = "IFR" in tokens
    out = []
    if r == "Y" and not has_vfr:
        alt = opt("Passer en règles Z (le vol débute en VFR)", ch("case8.flight_rules", "Z")) \
            if has_ifr or fp.case15.level == "VFR" else opt("Passer en règles I", ch("case8.flight_rules", "I"))
        out.append(finding("TRANSITION_MANQUANTE", "case15.route", fp.case15.route,
                           "Règles Y sans passage en VFR dans la route",
                           agent("case15.route", "Ajouter le point de transition suivi de VFR.", [alt])))
    if r == "Z" and not has_ifr:
        alt = opt("Passer en règles Y (le vol débute en IFR)", ch("case8.flight_rules", "Y")) \
            if has_vfr and fp.case15.level != "VFR" else opt("Passer en règles V", ch("case8.flight_rules", "V"))
        out.append(finding("TRANSITION_MANQUANTE", "case15.route", fp.case15.route,
                           "Règles Z sans passage en IFR dans la route",
                           agent("case15.route", "Ajouter le point de transition / vitesse niveau suivi de IFR.", [alt])))
    if r == "I" and (has_vfr or fp.case15.level == "VFR"):
        out.append(finding("TRANSITION_INCOHERENTE", "case8.flight_rules", r,
                           "Règles I alors que la route ou le niveau contient VFR",
                           agent("case8.flight_rules", "Vérifier les règles de vol.",
                                 [opt("Passer en règles Y", ch("case8.flight_rules", "Y"))])))
    if r == "V" and has_ifr:
        out.append(finding("TRANSITION_INCOHERENTE", "case8.flight_rules", r,
                           "Règles V alors que la route contient IFR",
                           agent("case8.flight_rules", "Vérifier les règles de vol.",
                                 [opt("Passer en règles Z", ch("case8.flight_rules", "Z"))])))
    return out



_LEVEL_IN_ROUTE = re.compile(r"/(?:K\d{4}|N\d{4}|M\d{3})(F\d{3}|S\d{4}|A\d{3}|M\d{4}|VFR)$")


def _levels(fp: FlightPlan) -> list[str]:
    """Niveau initial (case 15) puis niveaux des changements vitesse/niveau de la route."""
    out = [fp.case15.level] if fp.case15.level else []
    for t in fp.case15.route.split():
        m = _LEVEL_IN_ROUTE.search(t)
        if m:
            out.append(m.group(1))
    return out


def _feet(level: str) -> int | None:
    """Niveau en pieds (approximation pour S/M, exprimés en dizaines de mètres)."""
    if re.fullmatch(r"[FA]\d{3}", level):
        return int(level[1:]) * 100
    if re.fullmatch(r"[SM]\d{4}", level):
        return round(int(level[1:]) * 10 / 0.3048)
    return None


@rule
def rvsm(fp: FlightPlan, repo, ctx=None):
    eq = fp.case10.equipment or ""
    out = []
    rvsm_levels = [lv for lv in _levels(fp) if lv.startswith("F") and _feet(lv) and 29000 <= _feet(lv) <= 41000]
    if rvsm_levels and "W" not in _codes_of(eq):
        nonrvsm = " (STS/NONRVSM présent)" if "NONRVSM" in fp.case18.values("STS") else ""
        out.append(finding("RVSM_SANS_W", "case15.level", " ".join(rvsm_levels),
                           f"Niveau(x) {', '.join(rvsm_levels)} entre FL290 et FL410 sans W en case 10a{nonrvsm}",
                           agent("case15.level", "Piste d'examen : FL280 au plus, ou W si l'aéronef est approuvé RVSM.",
                                 [opt("Piste : niveau F280", ch("case15.level", "F280"))])))
    if "F420" in _levels(fp):
        out.append(finding("FL420_A_VERIFIER", "case15.level", "F420",
                           "FL420 : à signaler seulement hors espace RVSM ; espace non déterminable par le système",
                           agent("case15.level", "Vérifier si le vol est exploité hors espace RVSM.")))
    return out


@rule
def vfr_above_fl145(fp: FlightPlan, repo, ctx=None):
    if fp.case8.flight_rules not in ("V", "Z"):
        return []
    lv = fp.case15.level
    ft = _feet(lv) if lv else None
    if ft is None or ft <= 14500:
        return []
    return [finding("VFR_AU_DESSUS_FL145", "case15.level", lv,
                    f"Règles {fp.case8.flight_rules} (partie VFR initiale) au niveau {lv}, au-dessus du FL145",
                    agent("case15.level", "Vérifier le niveau ou les règles de vol (contrôle local MANEX AL)."))]


def _codes_of(eq: str) -> list[str]:
    return re.findall(r"[A-Z]\d?", eq)
