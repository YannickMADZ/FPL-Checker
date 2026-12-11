"""Tests unitaires : pour chaque règle, un cas accepté et un cas rejeté."""
import pytest

from app.fpl_message import parse_fpl_message
from app.rules import apply_changes, run_rules

BASE = ("(FPL-{id}-{rules}S\n-{typ}/{wake}-{eq}/S\n-{dep}1000\n-N0450{lvl} {route}\n"
        "-{dest}0040{alt}\n-{c18})")


def plan(**kw):
    v = dict(id="EQR101", rules="I", typ="B733", wake="M", eq="SDFGHIRW", dep="FCBB", lvl="F240",
             route="DCT IT", dest="FCPP", alt=" FCBB", c18="PBN/A1B1 DOF/260801")
    v.update(kw)
    return parse_fpl_message(BASE.format(**v))


def codes(fp, repo):
    return [f.code for f in run_rules(fp, repo)]


def test_valid_plan_has_no_error(repo):
    assert codes(plan(), repo) == []


@pytest.mark.parametrize("kw,code", [
    (dict(id="ZZZ101"), "EXPLOITANT_INCONNU"),
    (dict(typ="XX99"), "TYPE_INCONNU"),
    (dict(typ="C208", wake="M"), "SILLAGE_INCOHERENT"),
    (dict(dest="ABCD"), "AERODROME_INCONNU"),
    (dict(dest="FCBG"), "AERODROME_FERME"),
    (dict(typ="ZZZZ"), "ZZZZ_TYP_MANQUANT"),
    (dict(dep="ZZZZ"), "ZZZZ_DEP_MANQUANT"),
    (dict(dest="ZZZZ"), "ZZZZ_DEST_MANQUANT"),
    (dict(c18="DOF/260801"), "PBN_MANQUANT"),
    (dict(eq="SDFGHIRWZ"), "EQUIP_Z_SANS_PRECISION"),
    (dict(rules="Y"), "TRANSITION_MANQUANTE"),
    (dict(route="DCT IT VFR DCT"), "TRANSITION_INCOHERENTE"),
    (dict(c18="PBN/A1B1 DOF/261399"), "FORMAT_DOF"),
])
def test_rule_rejects(repo, kw, code):
    assert code in codes(plan(**kw), repo)


@pytest.mark.parametrize("kw", [
    dict(id="CONGO01", c18="STS/HEAD PBN/A1B1 DOF/260801"),
    dict(id="CONGO02"),                                  # vol d'État non présidentiel
    dict(id="CONGO01"),       # catalogue V1.3 : statut jamais déduit d'un indicatif non validé
    dict(id="DRC001", c18="STS/HEAD FLTCK PBN/A1B1 DOF/260801"),
    dict(typ="BE20", wake="L"), dict(typ="BE20", wake="M"),  # deux catégories admises
    dict(typ="ZZZZ", c18="PBN/A1B1 DOF/260801 TYP/2F15"),
    dict(rules="Y", route="DCT VONTI VFR DCT"),
    dict(rules="Y", route="DCT NAXAL/N0180VFR DCT"),        # transition dans le groupe point/niveau
    dict(rules="Z", lvl="VFR", route="DCT VONTI/N0190F110 IFR A403 BZ"),
    dict(id="TNALT"),                                    # immatriculation : pas de contrôle exploitant
])
def test_rule_accepts(repo, kw):
    assert codes(plan(**kw), repo) == []


def test_sts_head_amendment_keeps_other_sts(repo):
    fp = plan(id="CONGO01", c18="STS/FLTCK PBN/A1B1 DOF/260801")
    fp.filing.head_of_state = True       # information explicite : seule source admise (catalogue V1.3)
    f = next(x for x in run_rules(fp, repo) if x.code == "STS_HEAD_MANQUANT")
    fixed = apply_changes(fp, f.amendment.options[0].changes)
    assert fixed.case18.values("STS") == ["HEAD", "FLTCK"]
    assert [it.indicator for it in fixed.case18.items][:2] == ["STS", "PBN"]  # ordre de l'Appendice 2


def test_unknown_type_zzzz_option_adds_typ(repo):
    fp = plan(typ="XX99")
    f = next(x for x in run_rules(fp, repo) if x.code == "TYPE_INCONNU")
    zzzz = next(o for o in f.amendment.options if o.label.startswith("ZZZZ"))
    fixed = apply_changes(fp, zzzz.changes)
    assert fixed.case9.aircraft_type == "ZZZZ" and fixed.case18.get("TYP") == "XX99"
    assert codes(fixed, repo) == []


def test_format_case15(repo):
    fp = plan()
    fp.case15.level = "X999"
    assert "FORMAT_CASE15" in codes(fp, repo)
