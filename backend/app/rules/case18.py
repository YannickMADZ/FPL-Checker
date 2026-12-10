"""Case 18 : indicateurs et valeurs autorisés (Doc 4444, Appendice 2, p. APP 2-13 à 2-16).

Principe : une valeur n'est déclarée non conforme que si l'Appendice 2 en donne la liste
fermée (PBN/, STS/) ou le format (DOF/, EET/, DLE/, CODE/, PER/). Une donnée simplement
inconnue d'une liste locale (FIR, RALT/, TALT/, indicateur régional) est « à vérifier ».
"""
from __future__ import annotations

import re

from ..schema import CASE18_ORDER, FlightPlan
from .base import rule
from .helpers import ICAO, agent, ch, correction, finding, minutes, opt

PBN_CODES = {"A1", "B1", "B2", "B3", "B4", "B5", "B6", "C1", "C2", "C3", "C4", "D1", "D2", "D3", "D4",
             "L1", "O1", "O2", "O3", "O4", "S1", "S2", "T1", "T2"}
STS_VALUES = {"ALTRV", "ATFMX", "FFR", "FLTCK", "HAZMAT", "HEAD", "HOSP", "HUM", "MARSA", "MEDEVAC",
              "NONRVSM", "SAR", "STATE"}
EET_ITEM = re.compile(r"^([A-Z0-9]{2,11}?)(\d{2})([0-5]\d)$")


@rule
def pbn(fp: FlightPlan, repo, ctx=None):
    v = fp.case18.get("PBN")
    if v is None:
        return []
    compact = v.replace(" ", "")
    codes = [compact[i:i + 2] for i in range(0, len(compact), 2)]
    bad = [c for c in codes if c not in PBN_CODES]
    dups = sorted({c for c in codes if codes.count(c) > 1})
    problems = []
    if bad:
        problems.append(f"code(s) non autorisé(s) : {', '.join(bad)}")
    if dups:
        problems.append(f"code(s) répété(s) : {', '.join(dups)}")
    if len(codes) > 8:
        problems.append(f"{len(codes)} descripteurs (maximum 8)")
    if not problems:
        return []
    kept = list(dict.fromkeys(c for c in codes if c in PBN_CODES))[:8]
    options = [opt(f"Garder PBN/{''.join(kept)}", ch("case18.PBN", "".join(kept)))] if kept else []
    return [finding("PBN_CODE_INVALIDE", "case18.PBN", v, f"PBN/{v} : " + " ; ".join(problems),
                    agent("case18.PBN", "Codes autorisés : A1, B1–B6, C1–C4, D1–D4, L1, O1–O4, S1, S2, T1, T2.",
                          options))]


@rule
def sts(fp: FlightPlan, repo, ctx=None):
    values = fp.case18.values("STS")
    bad = [s for s in values if s not in STS_VALUES]
    if not bad:
        return []
    # Aucun déplacement automatique vers RMK/ (cahier des charges 09/12/2026, §4.4)
    return [finding("STS_VALEUR_INVALIDE", "case18.STS", " ".join(values),
                    f"STS/ : motif(s) non autorisé(s) : {', '.join(bad)}",
                    agent("case18.STS", "Motifs admis : ALTRV, ATFMX, FFR, FLTCK, HAZMAT, HEAD, HOSP, HUM, MARSA, "
                          "MEDEVAC, NONRVSM, SAR, STATE. L'agent AIM décide de la suite à donner au motif signalé."))]


@rule
def eet(fp: FlightPlan, repo, ctx=None):
    v = fp.case18.get("EET")
    if not v:
        return []
    out, previous, durations = [], -1, []
    bad = [tok for tok in v.split() if not EET_ITEM.match(tok)]
    if bad:
        out.append(finding("FORMAT_EET", "case18.EET", v, f"EET/ : élément(s) mal formé(s) : {', '.join(bad)}",
                           agent("case18.EET", "Point ou FIR suivi de 4 chiffres, ex. FZZA0035.")))
    unknown_firs = []
    for tok in v.split():
        m = EET_ITEM.match(tok)
        if not m:
            continue
        name, mins = m.group(1), int(m.group(2)) * 60 + int(m.group(3))
        durations.append((tok, mins))
        if ICAO.match(name) and name not in repo.firs and name not in unknown_firs:
            unknown_firs.append(name)
    # Comparaison non fiable (élément mal formé) : aucune conclusion sur le caractère cumulatif
    decreasing = [] if bad else [b[0] for a, b in zip(durations, durations[1:]) if b[1] < a[1]]
    total = minutes(fp.case16.total_eet)
    over = [] if bad or total is None else [t for t, m in durations if m > total]
    if decreasing or over:
        parts = ([f"durée en baisse à {', '.join(decreasing)}"] if decreasing else []) + \
                ([f"durée supérieure à la durée totale {fp.case16.total_eet} : {', '.join(over)}"] if over else [])
        out.append(finding("EET_NON_CUMULATIF", "case18.EET", v, "EET/ : " + " ; ".join(parts),
                           agent("case18.EET", "Les durées sont cumulatives depuis le départ.")))
    if unknown_firs:
        out.append(finding("EET_FIR_HORS_LISTE", "case18.EET", " ".join(unknown_firs),
                           f"EET/ : {', '.join(unknown_firs)} hors de la liste locale des FIR (non rejeté)",
                           agent("case18.EET", "Vérifier l'indicateur dans le Doc 7910 ou l'AIP.")))
    return out


@rule
def dle(fp: FlightPlan, repo, ctx=None):
    v = fp.case18.get("DLE")
    if not v:
        return []
    bad = [tok for tok in v.split() if not EET_ITEM.match(tok)]
    return [finding("FORMAT_DLE", "case18.DLE", v, f"DLE/ : élément(s) mal formé(s) : {', '.join(bad)}",
                    agent("case18.DLE", "Point significatif suivi de hhmm, ex. MDG0030."))] if bad else []


@rule
def code(fp: FlightPlan, repo, ctx=None):
    v = fp.case18.get("CODE")
    if v is None or re.fullmatch(r"[0-9A-F]{6}", v):
        return []
    return [finding("FORMAT_CODE", "case18.CODE", v, f"CODE/{v} : six caractères hexadécimaux attendus",
                    agent("case18.CODE", "Ex. F00001."))]


@rule
def per(fp: FlightPlan, repo, ctx=None):
    v = fp.case18.get("PER")
    if v is None:
        return []
    first = v.split()[0] if v.split() else ""
    if re.fullmatch(r"[A-Z]", first):
        return []
    return [finding("FORMAT_PER", "case18.PER", v, f"PER/{v} : une lettre unique attendue",
                    agent("case18.PER", "Catégorie de performances Doc 8168, ex. C."))]


@rule
def foreign_indicators(fp: FlightPlan, repo, ctx=None):
    """Indicateurs absents de l'Appendice 2 glissés dans une valeur (ex. RVR/ dans OPR/)."""
    found = []
    for it in fp.case18.items:
        if it.indicator == "RMK":
            continue
        for m in re.finditer(r"(?:^|\s)([A-Z]{3,5})/", it.value):
            if m.group(1) not in CASE18_ORDER:
                found.append(f"{m.group(1)}/ (dans {it.indicator}/)")
    if not found:
        return []
    return [finding("INDICATEUR_HORS_APPENDICE", "case18", " ".join(found),
                    f"Indicateur(s) hors Appendice 2 : {', '.join(found)}",
                    agent("case18.RMK", "Confirmer l'usage local, ou déplacer l'information vers RMK/."))]


@rule
def ralt_talt(fp: FlightPlan, repo, ctx=None):
    """RALT/ et TALT/ : indicateur Doc 7910 OU nom. ZZZZ n'y est pas prévu (pas de règle DEP/DEST/ALTN)."""
    out = []
    for ind, role in (("RALT", "dégagement en route"), ("TALT", "dégagement au décollage")):
        v = fp.case18.get(ind)
        if not v:
            continue
        unknown = [t for t in v.split() if ICAO.match(t) and t != "ZZZZ" and t not in repo.aerodromes]
        zzzz = "ZZZZ" in v.split()
        if unknown or zzzz:
            parts = ([f"{', '.join(unknown)} absent(s) du Doc 7910 local"] if unknown else []) + \
                    (["ZZZZ n'est pas prévu : écrire le nom de l'aérodrome"] if zzzz else [])
            out.append(finding("RALT_TALT_A_VERIFIER", f"case18.{ind}", v, f"{ind}/ ({role}) : " + " ; ".join(parts),
                               agent(f"case18.{ind}", "Indicateur Doc 7910, ou nom de l'aérodrome.")))
    return out
