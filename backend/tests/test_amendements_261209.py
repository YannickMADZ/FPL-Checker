"""Cahier des charges ASECNA/SOFIA du 09/12/2026 (§4 à §10).

Pour chaque format, valeur et dépendance : un cas accepté et un cas rejeté ; cases vides,
caractères invalides, doublons, limites, fin de mois et d'année, changement de date UTC,
bornes 30 min / 120 h, absence dans une liste locale, fonctions exclues (§8), conservation
des données originales et validation humaine obligatoire.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.rules import CATALOG, RuleContext, run_rules

from .test_amendements_261207 import by_code, timed
from .test_rules import plan


def codes(fp, repo):
    return {f.code: f for f in run_rules(fp, repo)}


# ---------------------------------------------------------------- §8 fonctions exclues
EXCLUDED = ["ZZZZ_ALTN_MANQUANT", "DEGAGEMENT_EGAL_DEST", "AUTONOMIE_INSUFFISANTE",
            "FORMAT_ROUTE", "FORMAT_E19", "CODES_10_DOUBLON", "RVSM_SANS_W", "FL420_A_VERIFIER"]


def test_excluded_rules_do_not_exist():
    assert not set(EXCLUDED) & set(CATALOG)
    text = " ".join(i.explanation + i.title for i in CATALOG.values()).lower()
    for word in ("coucher du soleil", "lever du soleil", "nuit aéronautique", "dla", "20 min", "+60", "+30 min"):
        assert word not in text, word


def test_no_minimum_endurance_and_no_alternate_business_check(repo):
    fp = plan(alt=" FCPP")                    # dégagement = destination : plus de contrôle métier
    fp = fp.model_validate({**fp.model_dump(), "case19": {"endurance": "0041"}})  # > 0040 : seul critère d'autonomie
    assert codes(fp, repo) == {}
    assert "AERODROME_INCONNU" not in codes(plan(alt=" ABCD"), repo)   # dégagement hors liste : non contrôlé
    assert "AERODROME_FERME" not in codes(plan(alt=" FCBG"), repo)


# ---------------------------------------------------------------- §4.1 case 10
@pytest.mark.parametrize("eq,surv,ok", [
    ("SDFGHIRW", "S", True), ("N", "N", True), ("SS", "S", False), ("SDFGHIRWE1E1", "S", False),
    ("SDFGHIRW", "B1B1", False), ("S", "SC", True),
])
def test_case10_duplicates_are_detected_separately(repo, eq, surv, ok):
    fp = plan(eq=eq, c18="PBN/A1B1 DOF/260801")
    fp.case10.surveillance = surv
    f = codes(fp, repo).get("FORMAT_CASE10A") or codes(fp, repo).get("FORMAT_CASE10B")
    assert (f is None) == ok
    if f:
        assert f.amendment.kind == "agent" and f.amendment.options   # proposition, jamais appliquée


def test_case10_n_alone_and_s_in_both(repo):
    fp = plan(eq="NS")
    assert "CODES_10A_INVALIDES" in codes(fp, repo)
    fp = plan(eq="SDFGHIRW")
    fp.case10.surveillance = "S"          # S en 10a et en 10b : pas un doublon
    assert not {"FORMAT_CASE10A", "FORMAT_CASE10B"} & set(codes(fp, repo))


# ---------------------------------------------------------------- §4.2 listes locales
@pytest.mark.parametrize("kw,code", [
    (dict(id="ZZZ101"), "EXPLOITANT_INCONNU"), (dict(typ="XX99"), "TYPE_INCONNU"),
    (dict(dest="KJFK"), "AERODROME_INCONNU"), (dict(dep="ABCD"), "AERODROME_INCONNU"),
])
def test_absence_from_local_list_is_to_verify_not_rejected(repo, kw, code):
    f = codes(plan(**kw), repo)[code]
    assert f.severity == "a_verifier"


# ---------------------------------------------------------------- §4.3 ZZZZ / AFIL
@pytest.mark.parametrize("kw,c18,code", [
    (dict(typ="ZZZZ"), "TYP/HELIO", "ZZZZ_TYP_MANQUANT"),
    (dict(dep="ZZZZ"), "DEP/MBOMO", "ZZZZ_DEP_MANQUANT"),
    (dict(dest="ZZZZ"), "DEST/ODZALA", "ZZZZ_DEST_MANQUANT"),
    (dict(dep="AFIL"), "DEP/FCCC", "AFIL_DEP_MANQUANT"),
])
def test_zzzz_dependencies(repo, kw, c18, code):
    assert code in codes(plan(**kw), repo)
    assert code not in codes(plan(**kw, c18=f"PBN/A1B1 DOF/260801 {c18}"), repo)


# ---------------------------------------------------------------- §4.4 case 18
@pytest.mark.parametrize("c18,code", [
    ("PBN/A1B1A1", "PBN_CODE_INVALIDE"), ("PBN/A1X9", "PBN_CODE_INVALIDE"),
    ("PBN/A1B1 DOF/261301", "FORMAT_DOF"), ("PBN/A1B1 DOF/2608011", "FORMAT_DOF"),
    ("PBN/A1B1 DOF/260801 CODE/ABC12", "FORMAT_CODE"), ("PBN/A1B1 DOF/260801 PER/1", "FORMAT_PER"),
    ("PBN/A1B1 DOF/260801 DLE/MDG3", "FORMAT_DLE"), ("PBN/A1B1 DOF/260801 EET/FCCC0060", "FORMAT_EET"),
])
def test_case18_negative(repo, c18, code):
    assert code in codes(plan(c18=c18), repo)


@pytest.mark.parametrize("c18", [
    "PBN/A1B1 DOF/261231", "PBN/A1B1 DOF/240229",
    "PBN/A1B1 DOF/260801 CODE/F0A1B2 PER/C DLE/MDG0030 EET/FCCC0010 FZZA0030",
])
def test_case18_positive(repo, c18):
    assert not {"FORMAT_DOF", "FORMAT_CODE", "FORMAT_PER", "FORMAT_DLE", "FORMAT_EET",
                "PBN_CODE_INVALIDE"} & set(codes(plan(c18=c18), repo))


def test_pbn_names_each_wrong_code_and_its_source(repo):
    f = codes(plan(c18="PBN/A1L2S3 DOF/260801"), repo)["PBN_CODE_INVALIDE"]
    assert "L2" in f.detail and "S3" in f.detail and "A1" not in f.detail.split(":")[-1]
    assert "Appendice 2" in f.source and "PBN/" in f.source


def test_sts_reason_is_never_moved_automatically(repo):
    f = codes(plan(c18="PBN/A1B1 DOF/260801 STS/VIP"), repo)["STS_VALEUR_INVALIDE"]
    assert f.amendment.kind == "agent" and not f.amendment.options


def test_eet_not_concluded_when_comparison_unreliable(repo):
    c = codes(plan(c18="PBN/A1B1 DOF/260801 EET/FCCC0030 FZZA20"), repo)
    assert "FORMAT_EET" in c and "EET_NON_CUMULATIF" not in c


# ---------------------------------------------------------------- §4.5 formats
@pytest.mark.parametrize("ident,ok", [
    ("EQR101", True), ("TNALT", True), ("ABCDEFG", True), ("ABCDEFGH", False), ("TN-ALT", False), ("EQR 101", False),
])
def test_case7_length_spaces_hyphens(repo, ident, ok):
    fp = plan()
    fp.case7.aircraft_id = ident
    f = codes(fp, repo).get("FORMAT_CASE7")
    assert (f is None) == ok
    if ident == "TN-ALT":
        assert "tiret" in f.detail
    if ident == "EQR 101":
        assert "espace" in f.detail


@pytest.mark.parametrize("route,ok", [
    ("DCT IT", True), ("DCT VOPAT UG856 LV DCT", True), ("DCT 0412S01523E DCT", True),
    ("NAXAL/N0180VFR", True), ("DCT MDG/N0450F350 UA609", True), ("DCT IT T", True),
    ("dct it", False), ("DCT IT-UA609", False), ("DCT DCT IT", False), ("DCT IT/N450F35", False),
])
def test_route_syntax(repo, route, ok):
    fp = plan()
    fp.case15.route = route
    f = codes(fp, repo).get("FORMAT_CASE15")
    assert (f is None or f.field != "case15.route") == ok


@pytest.mark.parametrize("e,ok", [("0430", True), ("1200", True), ("0041", True), ("0040", False), ("0030", False),
                                  ("430", False), ("04H30", False), ("0475", False)])
def test_format_e_hhmm_and_strictly_above_total_eet(repo, e, ok):
    fp = plan()                                   # durée totale 0040
    fp = fp.model_validate({**fp.model_dump(), "case19": {"endurance": e}})
    assert ("FORMAT_E" not in codes(fp, repo)) == ok


def test_format_e_no_conclusion_when_total_unreliable(repo):
    fp = plan()
    fp = fp.model_validate({**fp.model_dump(), "case19": {"endurance": "0010"}})
    fp.case16.total_eet = "0075"
    assert "FORMAT_E" not in codes(fp, repo) and "FORMAT_CASE16" in codes(fp, repo)


def test_minutes_above_59_get_a_proposal_to_validate(repo):
    fp = plan()
    fp.case16.total_eet = "0175"
    f = codes(fp, repo)["FORMAT_CASE16"]
    assert f.amendment.kind == "agent" and "0215" in f.amendment.options[0].label
    fp = fp.model_validate({**plan().model_dump(), "case19": {"endurance": "0175"}})
    assert "0215" in codes(fp, repo)["FORMAT_E"].amendment.options[0].label


# ---------------------------------------------------------------- §5 règles locales
@pytest.mark.parametrize("eq,lvl,route,expected", [
    ("SDFGHIRW", "F350", "DCT IT", False),          # W présent
    ("SDFGHIR", "F350", "DCT IT", True),            # FL350 sans W
    ("SDFGHIR", "F290", "DCT IT", True),            # borne basse
    ("SDFGHIR", "F410", "DCT IT", True),            # borne haute
    ("SDFGHIR", "F280", "DCT IT", False),
    ("SDFGHIR", "F240", "DCT MDG/N0450F310 UA609", True),   # changement de niveau en route
])
def test_rvsm_without_w(repo, eq, lvl, route, expected):
    c = codes(plan(eq=eq, lvl=lvl, route=route), repo)
    assert ("RVSM_W_MANQUANT" in c) == expected
    if expected:
        f = c["RVSM_W_MANQUANT"]
        assert f.severity == "erreur" and f.amendment.kind == "agent"
        assert any("F280" in o.label for o in f.amendment.options)


def test_fl420_is_blocking(repo):
    f = codes(plan(lvl="F420", eq="SDFGHIRW"), repo)["FL420_HORS_RVSM"]
    assert f.severity == "bloquant" and not f.amendment.options      # jamais de niveau imposé
    assert "FL420_HORS_RVSM" not in codes(plan(lvl="F400", eq="SDFGHIRW"), repo)
    assert "FL420_HORS_RVSM" not in codes(plan(lvl="F430", eq="SDFGHIRW"), repo)


@pytest.mark.parametrize("rules,lvl,expected", [
    ("V", "F150", True), ("V", "A145", False), ("V", "VFR", False), ("I", "F150", False), ("Z", "F155", True),
])
def test_vfr_above_fl145(repo, rules, lvl, expected):
    route = "DCT IT IFR DCT" if rules == "Z" else "DCT IT"
    assert ("VFR_AU_DESSUS_FL145" in codes(plan(rules=rules, lvl=lvl, route=route), repo)) == expected


# ---------------------------------------------------------------- §5 / §6 fenêtre depuis la réception
R = datetime(2026, 12, 7, 22, 0, tzinfo=timezone.utc)


def test_window_bounds_are_accepted(repo):
    assert "DOF_DELAI_INSUFFISANT" not in by_code(timed("2230", "261207"), repo)     # 30 min exactes
    assert "DOF_DELAI_DEPASSE" not in by_code(timed("2200", "261212"), repo)         # 120 h exactes
    assert "DOF_DELAI_INSUFFISANT" in by_code(timed("2229", "261207"), repo)
    assert "DOF_DELAI_DEPASSE" in by_code(timed("2201", "261212"), repo)


def test_filing_time_is_ignored_for_window(repo):
    late = timed("2200", "261212", filed_at=R - timedelta(days=3))
    assert "DOF_DELAI_DEPASSE" not in by_code(late, repo)


@pytest.mark.parametrize("received,eobt,dof", [
    (datetime(2026, 12, 31, 23, 40, tzinfo=timezone.utc), "0015", "270101"),   # fin d'année
    (datetime(2026, 11, 30, 23, 50, tzinfo=timezone.utc), "0030", "261201"),   # fin de mois
    (datetime(2028, 2, 28, 23, 45, tzinfo=timezone.utc), "0020", "280229"),    # année bissextile
])
def test_month_year_and_utc_day_changes(repo, received, eobt, dof):
    c = by_code(timed(eobt, dof), repo, received)
    assert not {"DOF_DELAI_INSUFFISANT", "DOF_DELAI_DEPASSE", "FORMAT_DOF", "JOUR_MEME_INCOHERENT"} & set(c)


def test_missing_dof_exposes_convention_and_asks_confirmation(repo):
    f = by_code(timed("0900", None), repo)["DOF_ABSENT_DEDUIT"]
    assert f.severity == "a_verifier" and "Convention" in f.detail and "confirmer" in f.detail.lower()
    assert f.amendment.kind == "agent"         # aucune date inscrite sans validation


def test_same_day_must_match_dof_and_reception(repo):
    assert "JOUR_MEME_INCOHERENT" in by_code(timed("2300", "261208", same_day=True), repo)
    assert "JOUR_MEME_INCOHERENT" not in by_code(timed("2300", "261207", same_day=True), repo)


# ---------------------------------------------------------------- §7 et §9
def test_every_finding_has_reference_and_proposal_fields(repo):
    fp = plan(id="TN-ALT", eq="SS", lvl="F350", c18="PBN/A1X9 DOF/261301 STS/VIP")
    for f in run_rules(fp, repo, RuleContext(received_at=R)):
        assert f.case and f.field and f.source and f.detail and f.amendment.kind in ("correction", "candidats", "agent")


def test_unproven_explanation_uses_exact_wording():
    from app.services.explanations import StaticExplainer
    from app.rules.base import Amendment, Finding
    f = Finding(code="EET_FIR_HORS_LISTE", case="18", severity="a_verifier", nature="referentiel", title="t",
                detail="d", source="s", field="case18.EET", current="XXXX0010", amendment=Amendment(kind="agent"))
    assert StaticExplainer().explain(f).endswith("À vérifier par l'agent AIM")
