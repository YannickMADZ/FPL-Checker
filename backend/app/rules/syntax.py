"""Omissions, syntaxe et valeurs autorisées des cases 7 à 16 (Doc 4444, Appendice 2).

Une case vide relève de la règle d'omission (bloquante) ; les règles de format ne
s'appliquent qu'aux valeurs renseignées, pour ne jamais signaler deux fois la même chose.
"""
from __future__ import annotations

import re
from datetime import datetime

from ..schema import FlightPlan
from .base import rule
from .helpers import DURATION, HHMM, ICAO, agent, ch, correction, finding, minutes, opt

SPEED = re.compile(r"^(K\d{4}|N\d{4}|M\d{3})$")
LEVEL = re.compile(r"^(F\d{3}|S\d{4}|A\d{3}|M\d{4}|VFR)$")

# Appendice 2, case 10 (p. APP 2-6 à 2-8). P4–P9 sont réservés aux RCP : non utilisables.
CODES_10A = {"A", "B", "C", "D", "E1", "E2", "E3", "F", "G", "H", "I", "J1", "J2", "J3", "J4", "J5", "J6",
             "J7", "K", "L", "M1", "M2", "M3", "O", "P1", "P2", "P3", "R", "T", "U", "V", "W", "X", "Y", "Z"}
CODES_10B = {"A", "C", "E", "H", "I", "L", "P", "S", "X", "B1", "B2", "U1", "U2", "V1", "V2", "D1", "G1"}
_TOKEN = re.compile(r"[A-Z]\d?")

# Champs obligatoires (cahier des charges §4.1) : (chemin, case, libellé)
MANDATORY = [
    ("case7.aircraft_id", "7", "Identification de l'aéronef"),
    ("case8.flight_rules", "8", "Règles de vol"),
    ("case8.flight_type", "8", "Type de vol"),
    ("case9.aircraft_type", "9", "Type d'aéronef"),
    ("case9.wake_category", "9", "Catégorie de turbulence de sillage"),
    ("case10.equipment", "10a", "Équipement COM/NAV/approche (10a)"),
    ("case10.surveillance", "10b", "Équipement de surveillance (10b)"),
    ("case13.departure", "13", "Aérodrome de départ"),
    ("case13.eobt", "13", "Heure estimée de départ (EOBT)"),
    ("case15.speed", "15", "Vitesse de croisière"),
    ("case15.level", "15", "Niveau de croisière"),
    ("case15.route", "15", "Route"),
    ("case16.destination", "16", "Aérodrome de destination"),
    ("case16.total_eet", "16", "Durée totale estimée"),
]


def _get(fp: FlightPlan, path: str) -> str:
    case, attr = path.split(".")
    return str(getattr(getattr(fp, case), attr) or "").strip()


@rule
def omissions(fp: FlightPlan, repo, ctx=None):
    out = []
    for path, case, label in MANDATORY:
        if _get(fp, path):
            continue
        # « FCOD 0040 FCBB » : la durée existe mais mal placée -> erreur de format, pas d'omission
        if path == "case16.total_eet" and fp.case16.alternates and DURATION.match(fp.case16.alternates[0]):
            continue
        out.append(finding("CASE_OBLIGATOIRE_VIDE", path, "", f"Case {case} : {label} non renseigné(e)",
                           agent(path, f"Saisir : {label.lower()}."), case=case))
    return out


@rule
def case7(fp: FlightPlan, repo, ctx=None):
    v = fp.case7.aircraft_id
    if not v or re.fullmatch(r"[A-Z0-9]{2,7}", v):
        return []
    fixed = re.sub(r"[^A-Z0-9]", "", v.upper())
    issues = (["espace"] if " " in v else []) + (["tiret"] if "-" in v else []) + \
             ([f"{len(v)} caractères (maximum 7)"] if len(v) > 7 else [])
    am = correction(f"Écrire {fixed}", ch("case7.aircraft_id", fixed)) \
        if fixed != v and re.fullmatch(r"[A-Z0-9]{2,7}", fixed) else \
        agent("case7.aircraft_id", "Saisir l'indicatif de l'exploitant + n° de vol, ou l'immatriculation.")
    detail = f"'{v}' : " + (" ; ".join(issues) + " — " if issues else "") + "au plus 7 caractères A–Z, 0–9"
    return [finding("FORMAT_CASE7", "case7.aircraft_id", v, detail, am)]


@rule
def case8(fp: FlightPlan, repo, ctx=None):
    out = []
    r, t = fp.case8.flight_rules, fp.case8.flight_type
    if r and r not in ("I", "V", "Y", "Z"):
        out.append(finding("FORMAT_CASE8", "case8.flight_rules", r, f"Règles de vol '{r}' : I, V, Y ou Z attendu",
                           agent("case8.flight_rules", "Choisir I, V, Y ou Z.")))
    if t and t not in ("S", "N", "G", "M", "X"):
        out.append(finding("FORMAT_CASE8", "case8.flight_type", t, f"Type de vol '{t}' : S, N, G, M ou X attendu",
                           agent("case8.flight_type", "Choisir S, N, G, M ou X.")))
    return out


@rule
def case9(fp: FlightPlan, repo, ctx=None):
    out, c9 = [], fp.case9
    if c9.aircraft_type and not re.fullmatch(r"[A-Z0-9]{2,4}", c9.aircraft_type):
        out.append(finding("FORMAT_CASE9", "case9.aircraft_type", c9.aircraft_type,
                           f"Type '{c9.aircraft_type}' : 2 à 4 caractères ou ZZZZ",
                           agent("case9.aircraft_type", "Saisir l'indicatif Doc 8643, ou ZZZZ + TYP/.")))
    if c9.wake_category and c9.wake_category not in ("L", "M", "H", "J"):
        t = repo.aircraft_types.get(c9.aircraft_type)
        from .helpers import candidates
        options = [opt(f"Sillage {w}", ch("case9.wake_category", w)) for w in (t.wake_categories if t else ())]
        out.append(finding("FORMAT_CASE9", "case9.wake_category", c9.wake_category,
                           f"Catégorie de sillage '{c9.wake_category}' : L, M, H ou J attendu",
                           candidates(options, "case9.wake_category", "Choisir L, M, H ou J.")))
    if c9.number is not None and not 1 <= c9.number <= 99:
        out.append(finding("FORMAT_CASE9", "case9.number", c9.number, "Nombre d'aéronefs : 1 à 99",
                           agent("case9.number", "Saisir le nombre d'aéronefs du vol.")))
    return out


def _format10(path: str, value: str, case: str, code: str, max_len: int | None = None):
    """FORMAT_CASE10A/B : caractères non reconnus, longueur (10b), répétitions. Les codes interdits et
    « N seul » relèvent de CODES_10x_INVALIDES : une même faute n'est jamais signalée deux fois."""
    if not value:
        return []
    tokens = _TOKEN.findall(value)
    leftover = _TOKEN.sub("", value)
    dups = sorted({t for t in tokens if tokens.count(t) > 1})
    parts = ([f"caractères non reconnus « {leftover} »"] if leftover else []) + \
            ([f"{len(value)} caractères (maximum {max_len})"] if max_len and len(value) > max_len else []) + \
            ([f"code(s) répété(s) {', '.join(dups)}"] if dups else [])
    if not parts:
        return []
    fixed = "".join(dict.fromkeys(tokens))
    options = [opt(f"Proposition : {fixed}", ch(path, fixed))] if fixed and fixed != value else []
    return [finding(code, path, value, f"Case {case} « {value} » : " + " ; ".join(parts),
                    agent(path, "Lettres et chiffres uniquement, chaque code inscrit une seule fois.", options))]


def _codes(value: str, allowed: set[str]):
    """CODES_10x_INVALIDES : codes non autorisés, et N combiné à d'autres codes."""
    tokens = _TOKEN.findall(value)
    bad = list(dict.fromkeys(t for t in tokens if t not in allowed))
    n_mixed = "N" in tokens and any(t != "N" for t in tokens)
    return bad, ("N (aucun équipement) ne se combine pas avec d'autres codes" if n_mixed else None)


@rule
def format10(fp: FlightPlan, repo, ctx=None):
    return _format10("case10.equipment", fp.case10.equipment or "", "10a", "FORMAT_CASE10A") + \
        _format10("case10.surveillance", fp.case10.surveillance or "", "10b", "FORMAT_CASE10B", max_len=20)


def _codes_finding(code: str, path: str, v: str, case: str, allowed: set[str], keep: set[str]):
    if not v:
        return []
    bad, problem = _codes(v, allowed)
    if not bad and not problem:
        return []
    parts = ([f"code(s) non autorisé(s) : {', '.join(bad)}"] if bad else []) + ([problem] if problem else [])
    fixed = "".join(t for t in _TOKEN.findall(v) if t in keep)
    options = [opt(f"Retirer {', '.join(bad)} → {fixed}", ch(path, fixed))] if bad and fixed else []
    return [finding(code, path, v, f"Case {case} « {v} » : " + " ; ".join(parts),
                    agent(path, "Codes autorisés : voir Appendice 2, case 10.", options))]


@rule
def case10a(fp: FlightPlan, repo, ctx=None):
    return _codes_finding("CODES_10A_INVALIDES", "case10.equipment", fp.case10.equipment or "", "10a",
                          CODES_10A | {"S", "N"}, CODES_10A | {"S"})


@rule
def case10b(fp: FlightPlan, repo, ctx=None):
    return _codes_finding("CODES_10B_INVALIDES", "case10.surveillance", fp.case10.surveillance or "", "10b",
                          CODES_10B | {"N"}, CODES_10B)


@rule
def case13(fp: FlightPlan, repo, ctx=None):
    out, c13 = [], fp.case13
    if c13.departure and not (ICAO.match(c13.departure) or c13.departure == "AFIL"):
        out.append(finding("FORMAT_CASE13", "case13.departure", c13.departure,
                           f"Départ '{c13.departure}' : indicateur OACI à 4 lettres attendu",
                           agent("case13.departure", "Saisir l'indicateur OACI, ou ZZZZ + DEP/.")))
    if c13.eobt and not HHMM.match(c13.eobt):
        fixed = re.sub(r"\D", "", c13.eobt)
        am = correction(f"Écrire {fixed}", ch("case13.eobt", fixed)) if fixed != c13.eobt and HHMM.match(fixed) \
            else agent("case13.eobt", "Saisir l'heure HHMM (UTC).")
        out.append(finding("FORMAT_CASE13", "case13.eobt", c13.eobt, f"Heure '{c13.eobt}' : HHMM attendu (0000–2359)", am))
    return out


@rule
def case15(fp: FlightPlan, repo, ctx=None):
    out, c15 = [], fp.case15
    if c15.speed and not SPEED.match(c15.speed):
        out.append(finding("FORMAT_CASE15", "case15.speed", c15.speed, f"Vitesse '{c15.speed}' mal formée",
                           agent("case15.speed", "Ex. N0450, K0830 ou M082.")))
    if c15.level and not LEVEL.match(c15.level):
        out.append(finding("FORMAT_CASE15", "case15.level", c15.level, f"Niveau '{c15.level}' mal formé",
                           agent("case15.level", "Ex. F350, A045 ou VFR.")))
    return out


@rule
def case16(fp: FlightPlan, repo, ctx=None):
    c16 = fp.case16
    raw = " ".join([f"{c16.destination}{c16.total_eet}", *c16.alternates])
    if not c16.destination:
        return []  # omission
    misplaced = not c16.total_eet and c16.alternates and DURATION.match(c16.alternates[0])
    ok = ICAO.match(c16.destination) and (DURATION.match(c16.total_eet) or not c16.total_eet) \
        and len(c16.alternates) <= 2 and all(ICAO.match(a) for a in c16.alternates)
    if ok and not misplaced:
        return []
    # Cas du journal : « FCOD 0040 FCBB » -> la durée a été séparée de la destination
    alts = list(c16.alternates)
    if not c16.total_eet and alts and DURATION.match(alts[0]):
        fixed = {"destination": c16.destination, "total_eet": alts[0], "alternates": alts[1:]}
        fixed_txt = " ".join([f"{c16.destination}{alts[0]}", *alts[1:]])
        am = correction(f"Écrire {fixed_txt}", ch("case16", fixed))
    elif re.fullmatch(r"\d{4}", c16.total_eet or "") and int(c16.total_eet[2:]) > 59:
        h, m = int(c16.total_eet[:2]), int(c16.total_eet[2:])
        carried = f"{h + m // 60:02d}{m % 60:02d}"
        am = agent("case16.total_eet", "Minutes de 00 à 59.",
                   [opt(f"Proposition : {carried[:2]}h{carried[2:]} ({carried}), à valider", ch("case16.total_eet", carried))])
    else:
        am = agent("case16", "Destination AAAA, durée HHMM accolée, puis 0 à 2 dégagements AAAA.")
    overflow = re.fullmatch(r"\d{4}", c16.total_eet or "") and int(c16.total_eet[2:]) > 59
    detail = (f"Durée totale {c16.total_eet} : minutes de 00 à 59" if overflow
              else f"'{raw}' ne respecte pas AAAAHHMM [ALTN] [ALTN2]")
    return [finding("FORMAT_CASE16", "case16.total_eet" if overflow else "case16", raw, detail, am)]


@rule
def dof(fp: FlightPlan, repo, ctx=None):
    v = fp.case18.get("DOF")
    if v is None:
        return []
    try:
        datetime.strptime(v, "%y%m%d")
        if len(v) == 6:
            return []
    except ValueError:
        pass
    return [finding("FORMAT_DOF", "case18.DOF", v, f"DOF/{v} : date AAMMJJ attendue",
                    agent("case18.DOF", "Saisir la date du vol AAMMJJ, ex. 260801."))]


# Case 15 c) : éléments de route (forme uniquement, jamais l'autorisation opérationnelle)
_PT = r"(?:[A-Z][A-Z0-9]{1,4}|\d{2}[NS]\d{3}[EW]|\d{4}[NS]\d{5}[EW]|[A-Z][A-Z0-9]{1,4}\d{6})"
_SL = r"(?:K\d{4}|N\d{4}|M\d{3})(?:F\d{3}|S\d{4}|A\d{3}|M\d{4}|VFR)"
ROUTE_TOKEN = re.compile(
    rf"^(?:DCT|VFR|IFR|T|[A-Z][A-Z0-9]{{1,6}}|{_PT}|{_PT}/{_SL}|C/{_PT}/(?:K\d{{4}}|N\d{{4}}|M\d{{3}})"
    rf"(?:F\d{{3}}|S\d{{4}}|A\d{{3}}|M\d{{4}})(?:F\d{{3}}|S\d{{4}}|A\d{{3}}|M\d{{4}}|PLUS))$")


@rule
def route(fp: FlightPlan, repo, ctx=None):
    v = fp.case15.route or ""
    if not v.strip():
        return []
    bad = [t for t in v.split() if not ROUTE_TOKEN.match(t)]
    problems = ([f"élément(s) mal formé(s) : {', '.join(bad)}"] if bad else [])
    if re.search(r"\bDCT DCT\b", v):
        problems.append("DCT répété")
    if not problems:
        return []
    return [finding("FORMAT_CASE15", "case15.route", v, "Route : " + " ; ".join(problems),
                    agent("case15.route", "Éléments séparés par une espace, en majuscules : DCT, route ATS, point, "
                          "point/N0450F350, VFR, IFR."))]


@rule
def case19_endurance(fp: FlightPlan, repo, ctx=None):
    """FORMAT_E : E/ HHMM, strictement supérieur à la durée totale de la case 16 (catalogue V1.3)."""
    c19 = fp.case19
    if c19 is None or not c19.endurance:
        return []
    e = c19.endurance
    if not DURATION.match(e):
        digits = re.sub(r"\D", "", e)
        options = []
        if re.fullmatch(r"\d{4}", digits) and int(digits[2:]) > 59:
            h, m = int(digits[:2]), int(digits[2:])
            carried = f"{h + m // 60:02d}{m % 60:02d}"
            options = [opt(f"Proposition : E/{carried}, à valider", ch("case19.endurance", carried))]
        elif DURATION.match(digits):
            options = [opt(f"Proposition : E/{digits}", ch("case19.endurance", digits))]
        return [finding("FORMAT_E", "case19.endurance", e, f"E/{e} : HHMM attendu (minutes 00 à 59)",
                        agent("case19.endurance", "Saisir l'autonomie HHMM, ex. 0430.", options))]
    total = minutes(fp.case16.total_eet)
    if total is None:
        return []   # durée de la case 16 absente ou mal formée : pas de conclusion
    if minutes(e) <= total:
        return [finding("FORMAT_E", "case19.endurance", e,
                        f"E/{e} n'est pas strictement supérieur à la durée totale estimée {fp.case16.total_eet}",
                        agent("case19.endurance", "Vérifier l'autonomie ou la durée totale estimée."))]
    return []
