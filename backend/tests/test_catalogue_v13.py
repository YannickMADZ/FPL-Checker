"""Conformité au « Moteur de règles FPL Checker — catalogue amendé V1.3 » (09/12/2026).

1. Le catalogue intégré contient EXACTEMENT les règles du PDF (sections 1 à 6), avec leur case et leur gravité.
2. Chaque règle a un cas rejeté ; le plan de base (accepté) n'en déclenche aucune.
3. Aucune règle hors PDF ni fonction de la section 7 n'est active.
"""
from datetime import datetime, timezone

import pytest

from app.rules import CATALOG, RuleContext, run_rules
from app.rules.base import REGISTRY

from .test_amendements_261207 import by_code, timed
from .test_rules import plan

# Code -> (case, gravité) tels que publiés dans le PDF
PDF = {
    # 1. Omissions
    "CASE_OBLIGATOIRE_VIDE": ("7–16", "bloquant"),
    # 2. Syntaxe et formats
    "FORMAT_CASE7": ("7", "erreur"), "FORMAT_CASE8": ("8", "erreur"), "FORMAT_CASE9": ("9", "erreur"),
    "FORMAT_CASE10A": ("10a", "erreur"), "FORMAT_CASE10B": ("10b", "erreur"), "FORMAT_CASE13": ("13", "erreur"),
    "FORMAT_CASE15": ("15", "erreur"), "FORMAT_CASE16": ("16", "erreur"), "FORMAT_CODE": ("18", "erreur"),
    "FORMAT_DLE": ("18", "erreur"), "FORMAT_DOF": ("18", "erreur"), "FORMAT_E": ("19", "erreur"),
    "FORMAT_EET": ("18", "erreur"), "FORMAT_PER": ("18", "erreur"),
    # 3. Valeurs autorisées et référentiels
    "CODES_10A_INVALIDES": ("10a", "erreur"), "CODES_10B_INVALIDES": ("10b", "erreur"),
    "PBN_CODE_INVALIDE": ("18", "erreur"), "STS_VALEUR_INVALIDE": ("18", "erreur"),
    "INDICATEUR_HORS_APPENDICE": ("18", "a_verifier"), "AERODROME_FERME": ("13/16", "erreur"),
    "AERODROME_INCONNU": ("13/16", "a_verifier"), "EXPLOITANT_INCONNU": ("7", "a_verifier"),
    "SILLAGE_INCOHERENT": ("9", "erreur"), "TYPE_INCONNU": ("9/18", "a_verifier"),
    "EET_FIR_HORS_LISTE": ("18", "a_verifier"), "RALT_TALT_A_VERIFIER": ("18", "a_verifier"),
    # 4. Cohérence entre cases
    "EQUIP_Z_SANS_PRECISION": ("10a/18", "bloquant"), "PBN_MANQUANT": ("10a/18", "bloquant"),
    "STS_HEAD_MANQUANT": ("18", "bloquant"), "ZZZZ_DEP_MANQUANT": ("13/18", "bloquant"),
    "ZZZZ_DEST_MANQUANT": ("16/18", "bloquant"), "AFIL_DEP_MANQUANT": ("13/18", "erreur"),
    "TRANSITION_INCOHERENTE": ("8/15", "erreur"), "TRANSITION_MANQUANTE": ("8/15", "erreur"),
    "ZZZZ_TYP_MANQUANT": ("9/18", "erreur"), "EET_NON_CUMULATIF": ("16/18", "avertissement"),
    # 5. Règles locales Brazzaville
    "FPL_DEPOT_FENETRE_MANEX": ("13/18", "bloquant"), "RVSM_W_MANQUANT": ("10a/15", "erreur"),
    "FL420_HORS_RVSM": ("15", "bloquant"), "VFR_AU_DESSUS_FL145": ("8/15", "erreur"),
    # 6. DOF et date/heure du vol
    "DOF_DELAI_DEPASSE": ("13/18", "bloquant"), "DOF_DELAI_INSUFFISANT": ("13/18", "bloquant"),
    "JOUR_MEME_INCOHERENT": ("18", "erreur"), "JOUR_MEME_NON_SIGNALE": ("18", "avertissement"),
    "DOF_ABSENT_DEDUIT": ("18", "a_verifier"),
}


def test_catalog_matches_pdf_exactly():
    assert set(CATALOG) == set(PDF)
    for code, (case, severity) in PDF.items():
        assert (CATALOG[code].case, CATALOG[code].severity) == (case, severity), code


def test_every_catalog_entry_has_reference_and_explanation():
    for code, info in CATALOG.items():
        assert info.source and info.explanation and info.title, code


def test_local_rules_cite_manex_sections():
    for code, ref in {"FPL_DEPOT_FENETRE_MANEX": "IV-3-1-1", "RVSM_W_MANQUANT": "IV-3-1-2-2",
                      "FL420_HORS_RVSM": "IV-3-1-2-2", "VFR_AU_DESSUS_FL145": "IV-3-3-2",
                      "DOF_DELAI_DEPASSE": "IV-3-1-1", "DOF_DELAI_INSUFFISANT": "IV-3-1-1"}.items():
        assert "MANEX AL" in CATALOG[code].source and ref in CATALOG[code].source, code


R = datetime(2026, 12, 7, 22, 0, tzinfo=timezone.utc)


def _with(fp, **attrs):
    for path, v in attrs.items():
        case, attr = path.split("__")
        setattr(getattr(fp, case), attr, v)
    return fp


def _c19(fp, endurance):
    return fp.model_validate({**fp.model_dump(), "case19": {"endurance": endurance}})


# Un cas rejeté par règle (le plan de base, lui, ne déclenche rien)
NEG = {
    "CASE_OBLIGATOIRE_VIDE": lambda: _with(plan(), case15__route=""),
    "FORMAT_CASE7": lambda: _with(plan(), case7__aircraft_id="EQR-101"),
    "FORMAT_CASE8": lambda: _with(plan(), case8__flight_type="Q"),
    "FORMAT_CASE9": lambda: _with(plan(), case9__wake_category="Q"),
    "FORMAT_CASE10A": lambda: plan(eq="SDFGHIRWW"),
    "FORMAT_CASE10B": lambda: _with(plan(), case10__surveillance="SS"),
    "FORMAT_CASE13": lambda: _with(plan(), case13__eobt="2460"),
    "FORMAT_CASE15": lambda: plan(route="DCT IT-UA609"),
    "FORMAT_CASE16": lambda: _with(plan(), case16__total_eet="0075"),
    "FORMAT_CODE": lambda: plan(c18="PBN/A1B1 DOF/260801 CODE/F00G01"),
    "FORMAT_DLE": lambda: plan(c18="PBN/A1B1 DOF/260801 DLE/MDG30"),
    "FORMAT_DOF": lambda: plan(c18="PBN/A1B1 DOF/260231"),
    "FORMAT_E": lambda: _c19(plan(), "0040"),
    "FORMAT_EET": lambda: plan(c18="PBN/A1B1 DOF/260801 EET/FCCC010"),
    "FORMAT_PER": lambda: plan(c18="PBN/A1B1 DOF/260801 PER/CD"),
    "CODES_10A_INVALIDES": lambda: plan(eq="SDFGHIRWQ"),
    "CODES_10B_INVALIDES": lambda: _with(plan(), case10__surveillance="NS"),
    "PBN_CODE_INVALIDE": lambda: plan(c18="PBN/A1B7 DOF/260801"),
    "STS_VALEUR_INVALIDE": lambda: plan(c18="PBN/A1B1 DOF/260801 STS/VIP"),
    "INDICATEUR_HORS_APPENDICE": lambda: plan(c18="PBN/A1B1 DOF/260801 XYZ/ABC"),
    "AERODROME_FERME": lambda: plan(dest="FCBG"),
    "AERODROME_INCONNU": lambda: plan(dest="KJFK"),
    "EXPLOITANT_INCONNU": lambda: plan(id="ZZZ101"),
    "SILLAGE_INCOHERENT": lambda: plan(typ="C208", wake="M"),
    "TYPE_INCONNU": lambda: plan(typ="XX99"),
    "EET_FIR_HORS_LISTE": lambda: plan(c18="PBN/A1B1 DOF/260801 EET/QQQQ0010"),
    "RALT_TALT_A_VERIFIER": lambda: plan(c18="PBN/A1B1 DOF/260801 RALT/QQQQ"),
    "EQUIP_Z_SANS_PRECISION": lambda: plan(eq="SDFGHIRWZ"),
    "PBN_MANQUANT": lambda: plan(c18="DOF/260801"),
    "STS_HEAD_MANQUANT": lambda: _with(plan(), filing__head_of_state=True),
    "ZZZZ_DEP_MANQUANT": lambda: plan(dep="ZZZZ"),
    "ZZZZ_DEST_MANQUANT": lambda: plan(dest="ZZZZ"),
    "AFIL_DEP_MANQUANT": lambda: plan(dep="AFIL"),
    "TRANSITION_INCOHERENTE": lambda: plan(route="DCT IT VFR DCT"),
    "TRANSITION_MANQUANTE": lambda: plan(rules="Y"),
    "ZZZZ_TYP_MANQUANT": lambda: plan(typ="ZZZZ"),
    "EET_NON_CUMULATIF": lambda: plan(c18="PBN/A1B1 DOF/260801 EET/FCCC0030 FZZA0020"),
    "RVSM_W_MANQUANT": lambda: plan(eq="SDFGHIR", lvl="F350"),
    "FL420_HORS_RVSM": lambda: plan(lvl="F420"),
    "VFR_AU_DESSUS_FL145": lambda: plan(rules="V", lvl="F150"),
}
TIMED = {
    "FPL_DEPOT_FENETRE_MANEX": lambda: timed("2229", None, same_day=True),
    "DOF_DELAI_DEPASSE": lambda: timed("2201", "261212"),
    "DOF_DELAI_INSUFFISANT": lambda: timed("2229", "261207"),
    "JOUR_MEME_INCOHERENT": lambda: timed("2300", "261208", same_day=True),
    "JOUR_MEME_NON_SIGNALE": lambda: timed("2300", "261207"),
    "DOF_ABSENT_DEDUIT": lambda: timed("0900", None),
}


def test_every_pdf_rule_has_a_negative_case():
    assert set(NEG) | set(TIMED) == set(PDF)


def test_base_plan_is_accepted(repo):
    assert run_rules(plan(), repo) == []
    assert [f.code for f in run_rules(timed("2300", "261208"), repo, RuleContext(received_at=R))] == []


@pytest.mark.parametrize("code", sorted(NEG))
def test_rule_rejects(repo, code):
    found = {f.code: f for f in run_rules(NEG[code](), repo)}
    assert code in found
    f = found[code]
    assert f.case and f.field and f.source == CATALOG[code].source and f.severity == PDF[code][1]


@pytest.mark.parametrize("code", sorted(TIMED))
def test_temporal_rule_rejects(repo, code):
    f = by_code(TIMED[code](), repo)[code]
    assert f.severity == PDF[code][1]


@pytest.mark.parametrize("eobt,dof,same_day,ok", [
    ("2230", None, True, True),      # 30 min exactes : acceptée
    ("2229", None, True, False),
    ("2130", None, True, False),     # EOBT passé : refusé
    ("2200", "261212", False, True),  # 120 h exactes avec DOF/ : acceptée
])
def test_window_bounds(repo, eobt, dof, same_day, ok):
    found = set(by_code(timed(eobt, dof, same_day=same_day), repo))
    assert not ({"FPL_DEPOT_FENETRE_MANEX", "DOF_DELAI_INSUFFISANT", "DOF_DELAI_DEPASSE"} & found) == ok


def test_window_never_reported_twice(repo):
    found = by_code(timed("2229", None, same_day=True), repo)
    assert "FPL_DEPOT_FENETRE_MANEX" in found and "DOF_DELAI_INSUFFISANT" not in found
    found = by_code(timed("2229", "261207"), repo)
    assert "DOF_DELAI_INSUFFISANT" in found and "FPL_DEPOT_FENETRE_MANEX" not in found


def test_10a_format_and_codes_never_double_report(repo):
    c = {f.code for f in run_rules(plan(eq="SDFGHIRWQQ"), repo)}
    assert {"FORMAT_CASE10A", "CODES_10A_INVALIDES"} <= c          # répétition + code interdit : deux fautes
    c = {f.code for f in run_rules(plan(eq="NS"), repo)}          # « N seul » : une seule règle
    assert "CODES_10A_INVALIDES" in c and "FORMAT_CASE10A" not in c


def test_10b_length_limit(repo):
    fp = _with(plan(), case10__surveillance="LB1D1G1U1U2V1V2EH")      # 17 caractères
    assert "FORMAT_CASE10B" not in {f.code for f in run_rules(fp, repo)}
    fp = _with(plan(), case10__surveillance="LB1B2D1G1U1U2V1V2EH")    # 19, mais aucun doublon
    assert "FORMAT_CASE10B" not in {f.code for f in run_rules(fp, repo)}
    fp = _with(plan(), case10__surveillance="LB1B2D1G1U1U2V1V2EHSC")  # 21 caractères
    assert "FORMAT_CASE10B" in {f.code for f in run_rules(fp, repo)}


def test_head_of_state_never_inferred_from_callsign(repo):
    assert "STS_HEAD_MANQUANT" not in {f.code for f in run_rules(plan(id="CONGO01"), repo)}


def test_no_rule_outside_the_pdf_can_be_emitted(repo):
    """Toutes les règles enregistrées n'émettent que des codes du PDF, sur un large échantillon."""
    samples = [f() for f in NEG.values()] + [f() for f in TIMED.values()]
    for fp in samples:
        for f in run_rules(fp, repo, RuleContext(received_at=R)):
            assert f.code in PDF, f.code
    assert REGISTRY
