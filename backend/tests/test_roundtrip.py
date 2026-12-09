"""Aller-retour : message du journal -> FlightPlan -> message identique (à la mise en page près)."""
from app.fpl_message import parse_fpl_message, to_fpl_message

from .conftest import normalize


def test_journal_has_449_messages(journal_messages):
    assert len(journal_messages) == 449


def test_roundtrip_all_journal_messages(journal_messages):
    failures = [m for m in journal_messages
                if normalize(to_fpl_message(parse_fpl_message(m))) != normalize(m)]
    assert not failures, f"{len(failures)} messages non reproduits, ex. :\n{failures[0]}"


def test_generator_format():
    msg = ("(FPL-JSC522-ZG\n-E145/M-SBDFGHIRWXY/S\n-FCBD1400\n"
           "-N0352VFR DCT LISIT/N0352F250 IFR UA403 BZ\n-FCBB0028 FCPP\n"
           "-PBN/A1B2C2 DOF/260801 REG/TNALI OPR/JETSTREAM AVIATION CONGO)")
    fp = parse_fpl_message(msg)
    assert fp.case9.aircraft_type == "E145" and fp.case15.level == "VFR"
    assert fp.case18.get("OPR") == "JETSTREAM AVIATION CONGO"
    assert to_fpl_message(fp) == msg


def test_lines_never_exceed_69_chars(journal_messages):
    for m in journal_messages:
        assert all(len(line) <= 69 for line in to_fpl_message(parse_fpl_message(m)).splitlines())


def test_lenient_parse_of_malformed_case16():
    fp = parse_fpl_message("(FPL-CONGO3B-IG\n-H25B/M-SDFGHILRWXY/H\n-FCBB1520\n-N0452F260 UA403 VONTI OTK\n"
                           "-FCOD 0040 FCBB\n-PBN/A1B2B3B4C2C3D2 DOF/260807)")
    assert fp.case16.destination == "FCOD" and fp.case16.total_eet == ""
    assert fp.case16.alternates == ["0040", "FCBB"]
