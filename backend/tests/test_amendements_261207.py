"""Cahier des charges AIM du 07/12/2026 : omissions, 10a/10b, case 18, ZZZZ, STS/HEAD, DOF temporel."""
from datetime import datetime, timedelta, timezone

import pytest

from app.fpl_message import parse_fpl_message
from app.rules import RuleContext, apply_changes, run_rules
from app.schema import FlightPlan

from .test_rules import plan

R = datetime(2026, 12, 7, 22, 0, tzinfo=timezone.utc)  # réception de référence : 07/12/2026 2200 UTC


def run(fp, repo, received=R):
    return run_rules(fp, repo, RuleContext(received_at=received))


def by_code(fp, repo, received=R):
    return {f.code: f for f in run(fp, repo, received)}


def timed(eobt: str, dof: str | None, **filing):
    fp = plan(c18="PBN/A1B1" + (f" DOF/{dof}" if dof else ""))
    fp.case13.eobt = eobt
    fp.filing = fp.filing.model_copy(update=filing)
    return fp


# ---------------------------------------------------------------- §4.1 omissions (bloquantes)
def test_empty_plan_lists_every_mandatory_case_as_blocking(repo):
    found = [f for f in run_rules(FlightPlan(case8={"flight_rules": "", "flight_type": ""},
                                             case9={"wake_category": ""}), repo)
             if f.code == "CASE_OBLIGATOIRE_VIDE"]
    assert {f.case for f in found} == {"7", "8", "9", "10a", "10b", "13", "15", "16"}
    assert all(f.severity == "bloquant" and f.nature == "omission" for f in found)


def test_omission_is_not_reported_twice_as_format_error(repo):
    fp = plan()
    fp.case13.eobt = ""
    codes = [f.code for f in run_rules(fp, repo)]
    assert codes.count("CASE_OBLIGATOIRE_VIDE") == 1 and "FORMAT_CASE13" not in codes


def test_case18_zero_is_not_an_omission(repo):
    fp = parse_fpl_message("(FPL-EQR101-IS\n-B733/M-SDFGHW/S\n-FCBB1000\n-N0450F240 DCT\n-FCPP0040\n-0)")
    assert not [f for f in run_rules(fp, repo) if f.code == "CASE_OBLIGATOIRE_VIDE"]


# ---------------------------------------------------------------- §3.1 cases 10a / 10b
@pytest.mark.parametrize("eq,surv,code,bad", [
    ("SDFGHP4RW", "S", "CODES_10A_INVALIDES", "P4"),       # P4–P9 réservés
    ("SDFGHQRW", "S", "CODES_10A_INVALIDES", "Q"),
    ("NDF", "S", "CODES_10A_INVALIDES", None),             # N combiné
    ("SDFGHIRW", "SB3", "CODES_10B_INVALIDES", "B3"),
    ("SDFGHIRW", "LB1D1Q", "CODES_10B_INVALIDES", "Q"),
])
def test_case10_unauthorised_codes(repo, eq, surv, code, bad):
    fp = plan()
    fp.case10.equipment, fp.case10.surveillance = eq, surv
    f = by_code(fp, repo)[code]
    assert f.case in ("10a", "10b") and f.nature == "reglementaire"
    if bad:
        assert bad in f.detail


def test_case10_valid_examples(repo):
    fp = plan()
    fp.case10.equipment, fp.case10.surveillance = "ADE3RVWJ5M1P2", "HB2U2V2G1"   # exemple Appendice 2
    assert not [f for f in run_rules(fp, repo) if f.code.startswith("CODES_10")]
    fp.case10.equipment, fp.case10.surveillance = "N", "N"
    assert not [f for f in run_rules(fp, repo) if f.code.startswith("CODES_10")]


# ---------------------------------------------------------------- §3.4 PBN/, STS/, formats
@pytest.mark.parametrize("value,bad", [("A1L2", "L2"), ("S1S3", "S3"), ("D1D5", "D5")])
def test_pbn_rejects_reserved_codes_and_names_them(repo, value, bad):
    f = by_code(plan(c18=f"PBN/{value} DOF/260801"), repo)["PBN_CODE_INVALIDE"]
    assert bad in f.detail and f.severity == "erreur"
    fixed = apply_changes(plan(c18=f"PBN/{value} DOF/260801"), f.amendment.options[0].changes)
    assert bad not in fixed.case18.get("PBN")


def test_pbn_max_eight_descriptors(repo):
    assert "PBN_CODE_INVALIDE" in by_code(plan(c18="PBN/A1B1B2B3B4B5C1C2D1 DOF/260801"), repo)
    assert "PBN_CODE_INVALIDE" not in by_code(plan(c18="PBN/A1B1B2B3B4B5C1C2 DOF/260801"), repo)


def test_sts_unknown_reason_is_never_moved_to_rmk(repo):
    # Amendement 09/12/2026 §4.4 : aucun déplacement automatique d'un motif STS/ vers RMK/
    fp = plan(c18="STS/HEAD VIP PBN/A1B1 DOF/260801")
    f = by_code(fp, repo)["STS_VALEUR_INVALIDE"]
    assert f.amendment.kind == "agent" and not f.amendment.options and "VIP" in f.detail


@pytest.mark.parametrize("c18,code", [
    ("EET/FZZA35", "FORMAT_EET"), ("EET/FZZA0075", "FORMAT_EET"),
    ("EET/FZZA0030 FCCC0020", "EET_NON_CUMULATIF"),          # durée en baisse
    ("EET/FZZA0050", "EET_NON_CUMULATIF"),                    # > durée totale 0040
    ("CODE/F0000G", "FORMAT_CODE"), ("PER/CD", "FORMAT_PER"), ("DLE/MDG30", "FORMAT_DLE"),
])
def test_case18_formats(repo, c18, code):
    assert code in by_code(plan(c18=f"PBN/A1B1 DOF/260801 {c18}"), repo)


def test_fir_outside_local_list_is_to_verify_not_error(repo):
    f = by_code(plan(c18="PBN/A1B1 DOF/260801 EET/FZZA0010 LIMM0030"), repo)["EET_FIR_HORS_LISTE"]
    assert f.severity == "a_verifier" and "LIMM" in f.detail and "FZZA" not in f.detail


def test_valid_eet_and_points(repo):
    assert not {"FORMAT_EET", "EET_NON_CUMULATIF", "EET_FIR_HORS_LISTE"} & set(
        by_code(plan(c18="PBN/A1B1 DOF/260801 EET/CAP0005 FZZA0010 FCCC0030"), repo))


# ---------------------------------------------------------------- §3.3 / §4.3 ZZZZ selon le rôle
def test_zzzz_destination_requires_dest_but_alternates_are_not_checked(repo):
    # Amendement 09/12/2026 §4.3 : pas de contrôle conditionnel ALTN/ en V1
    codes = by_code(plan(dest="ZZZZ", alt=" ZZZZ"), repo)
    assert "ZZZZ_DEST_MANQUANT" in codes and "ZZZZ_ALTN_MANQUANT" not in codes
    codes = by_code(plan(dest="ZZZZ", alt=" ZZZZ", c18="PBN/A1B1 DEST/ODZALA DOF/260801"), repo)
    assert "ZZZZ_DEST_MANQUANT" not in codes
    # ALTN/ seul ne couvre pas une destination ZZZZ
    assert "ZZZZ_DEST_MANQUANT" in by_code(plan(dest="ZZZZ", c18="PBN/A1B1 ALTN/MBOMO DOF/260801"), repo)


def test_ralt_talt_never_use_zzzz_rules(repo):
    codes = by_code(plan(c18="PBN/A1B1 DOF/260801 RALT/ZZZZ TALT/FCBB"), repo)
    assert "ZZZZ_DEST_MANQUANT" not in codes
    assert codes["RALT_TALT_A_VERIFIER"].severity == "a_verifier"
    assert "RALT_TALT_A_VERIFIER" not in by_code(plan(c18="PBN/A1B1 DOF/260801 RALT/FCPP TALT/BRAZZAVILLE"), repo)


def test_afil_requires_dep(repo):
    assert "AFIL_DEP_MANQUANT" in by_code(plan(dep="AFIL"), repo)


# ---------------------------------------------------------------- §4.4 chef d'État
def test_head_of_state_flag_requires_sts_head(repo):
    fp = plan()
    fp.filing.head_of_state = True
    f = by_code(fp, repo)["STS_HEAD_MANQUANT"]
    assert f.severity == "bloquant" and "cochée" in f.detail
    assert "STS_HEAD_MANQUANT" not in by_code(plan(c18="STS/HEAD PBN/A1B1 DOF/260801"), repo)


def test_head_of_state_is_never_assumed(repo):
    assert "STS_HEAD_MANQUANT" not in by_code(plan(id="CONGO02"), repo)
    assert "STS_HEAD_MANQUANT" not in by_code(plan(id="EQR001"), repo)


# ---------------------------------------------------------------- §3.5 / §3.6 / §4.5 temporel
def test_no_temporal_check_without_reception_time(repo):
    assert not [f for f in run_rules(timed("0000", "200101"), repo) if f.nature == "temporel"]


def test_thirty_minutes_limit_is_inclusive(repo):
    assert "DOF_DELAI_INSUFFISANT" not in by_code(timed("2230", "261207"), repo)       # +30 min : accepté
    f = by_code(timed("2229", "261207"), repo)["DOF_DELAI_INSUFFISANT"]               # +29 min : refusé
    assert f.severity == "bloquant"
    assert "DOF_DELAI_INSUFFISANT" in by_code(timed("1000", "261207"), repo)          # dans le passé


def test_120h_limit_is_inclusive_and_counted_from_reception(repo):
    assert "DOF_DELAI_DEPASSE" not in by_code(timed("2200", "261212"), repo)          # 120 h : accepté
    assert "DOF_DELAI_DEPASSE" in by_code(timed("2201", "261212"), repo)              # 120 h 01 : refusé
    # Amendement 09/12/2026 §5 : la limite part de la RÉCEPTION, la date de dépôt n'intervient plus
    early = timed("2200", "261210", filed_at=R - timedelta(days=2, minutes=1))
    assert "DOF_DELAI_DEPASSE" not in by_code(early, repo)


def test_midnight_utc_crossing(repo):
    # réception 07/12 2350 UTC, vol 08/12 0025 UTC : 35 min plus tard, jour différent
    received = datetime(2026, 12, 7, 23, 50, tzinfo=timezone.utc)
    codes = by_code(timed("0025", "261208"), repo, received)
    assert "DOF_DELAI_INSUFFISANT" not in codes and "JOUR_MEME_NON_SIGNALE" not in codes


def test_missing_dof_is_inferred_and_flagged_to_verify(repo):
    f = by_code(timed("2300", None), repo)["DOF_ABSENT_DEDUIT"]                       # le jour même
    assert f.severity == "a_verifier" and "07/12/2026 2300" in f.detail
    f = by_code(timed("0900", None), repo)["DOF_ABSENT_DEDUIT"]                       # sinon le lendemain
    assert "08/12/2026 0900" in f.detail
    assert not {"DOF_DELAI_INSUFFISANT", "FPL_DEPOT_FENETRE_MANEX"} & set(by_code(timed("0900", None), repo))


def test_same_day_checkbox(repo):
    # cochée + DOF du jour : cohérent
    assert not {"JOUR_MEME_INCOHERENT", "JOUR_MEME_NON_SIGNALE"} & set(by_code(timed("2300", "261207", same_day=True), repo))
    # cochée + DOF d'un autre jour : bloquant, avec deux corrections proposées
    fp = timed("2300", "261209", same_day=True)
    f = by_code(fp, repo)["JOUR_MEME_INCOHERENT"]
    assert f.severity == "erreur" and len(f.amendment.options) == 2
    assert apply_changes(fp, f.amendment.options[0].changes).case18.get("DOF") == "261207"
    # cochée sans DOF : vol le jour même, et la règle des 30 min s'applique toujours
    # DOF/ absent : la fenêtre MANEX AL relève de FPL_DEPOT_FENETRE_MANEX (catalogue V1.3)
    assert "FPL_DEPOT_FENETRE_MANEX" in by_code(timed("0900", None, same_day=True), repo)
    # non cochée alors que le vol est le jour même : avertissement + correction
    fp = timed("2300", "261207")
    f = by_code(fp, repo)["JOUR_MEME_NON_SIGNALE"]
    assert f.severity == "avertissement" and apply_changes(fp, f.amendment.options[0].changes).filing.same_day
