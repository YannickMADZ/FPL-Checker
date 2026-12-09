"""Niveau 3 : cohérence entre cases (Appendice 2 et règles confirmées par l'exploitant)."""
from __future__ import annotations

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
    n_altn = sum(1 for a in fp.case16.alternates if a == "ZZZZ")
    if n_altn and not c18.get("ALTN"):
        out.append(finding("ZZZZ_ALTN_MANQUANT", "case18.ALTN", "",
                           f"{n_altn} aérodrome(s) de dégagement à destination ZZZZ sans ALTN/ en case 18",
                           agent("case18.ALTN", "Saisir le nom du ou des aérodromes de dégagement après ALTN/.")))
    return out


@rule
def equipment(fp: FlightPlan, repo, ctx=None):
    out, eq, c18 = [], fp.case10.equipment or "", fp.case18
    if "R" in eq and not c18.get("PBN"):
        out.append(finding("PBN_MANQUANT", "case18.PBN", "", "Lettre R en case 10 sans PBN/ en case 18",
                           agent("case18.PBN", "Saisir les niveaux PBN après PBN/, ex. A1B1C1D1.",
                                 [opt("Retirer R de la case 10", ch("case10.equipment", eq.replace("R", "")))])))
    if "Z" in eq and not any(c18.get(k) for k in ("COM", "NAV", "DAT")):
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


@rule
def alternate_equals_destination(fp: FlightPlan, repo, ctx=None):
    dest, alts = fp.case16.destination, fp.case16.alternates
    if dest and dest != "ZZZZ" and dest in alts:
        return [finding("DEGAGEMENT_EGAL_DEST", "case16.alternates", " ".join(alts),
                        f"Le dégagement {dest} est aussi la destination",
                        agent("case16.alternates", "Choisir un autre aérodrome de dégagement.",
                              [opt(f"Retirer {dest} des dégagements",
                                   ch("case16.alternates", [a for a in alts if a != dest]))]))]
    return []


@rule
def endurance(fp: FlightPlan, repo, ctx=None):
    if not fp.case19 or not fp.case19.endurance:
        return []
    e, t = minutes(fp.case19.endurance), minutes(fp.case16.total_eet)
    if e is not None and t is not None and e <= t:
        return [finding("AUTONOMIE_INSUFFISANTE", "case19.endurance", fp.case19.endurance,
                        f"Autonomie E/{fp.case19.endurance} ≤ durée totale {fp.case16.total_eet}",
                        agent("case19.endurance", "Vérifier l'autonomie et la durée estimée."))]
    return []
