"""Non-régression du moteur sur le journal étiqueté (449 messages)."""
import collections

from app.fpl_message import parse_fpl_message
from app.rules import apply_changes, run_rules

# Erreurs réelles du journal : (indicatif, code)
EXPECTED = collections.Counter({
    ("CONGO3C", "AERODROME_FERME"): 3,       # FCBI Sibiti Indo, piste impraticable
    ("CONGO3B", "FORMAT_CASE16"): 1,         # « FCOD 0040 FCBB »
    ("TNALT", "SILLAGE_INCOHERENT"): 1,      # C208/M au lieu de L
    ("ABS363", "RVSM_W_MANQUANT"): 1,        # A320 en F360 sans W (2e message), MANEX AL IV-3-1-2-2
    ("BYB101", "TRANSITION_INCOHERENTE"): 1, # règles I avec VFR dans la route
    ("3BNCI", "TRANSITION_MANQUANTE"): 1,    # règles Y alors que le vol débute en VFR
})


def _all(journal_messages, repo):
    for m in journal_messages:
        fp = parse_fpl_message(m)
        for f in run_rules(fp, repo):
            yield fp, f


def test_expected_errors_and_no_false_alarm(journal_messages, repo):
    found = collections.Counter((fp.case7.aircraft_id, f.code) for fp, f in _all(journal_messages, repo)
                                if f.severity != "a_verifier")
    assert found == EXPECTED


def test_no_blocking_error_in_accepted_journal(journal_messages, repo):
    assert not [f for _, f in _all(journal_messages, repo) if f.severity == "bloquant"]


def test_unknown_data_is_to_verify_not_error(journal_messages, repo):
    """Données hors listes locales (FIR, RALT/, types, indicateurs régionaux) : « à vérifier », jamais erreur
    (cahier des charges ASECNA/SOFIA 09/12/2026, §4.2). E75B (P4EMB) passe donc en « à vérifier »."""
    codes = collections.Counter(f.code for _, f in _all(journal_messages, repo) if f.severity == "a_verifier")
    assert set(codes) == {"INDICATEUR_HORS_APPENDICE", "EET_FIR_HORS_LISTE", "RALT_TALT_A_VERIFIER", "TYPE_INCONNU"}


def test_amendments_proposed(journal_messages, repo):
    by_code = {f.code: (fp, f) for fp, f in _all(journal_messages, repo)}
    fp, f = by_code["SILLAGE_INCOHERENT"]
    assert f.amendment.kind == "correction"
    assert apply_changes(fp, f.amendment.options[0].changes).case9.wake_category == "L"

    fp, f = by_code["FORMAT_CASE16"]
    fixed = apply_changes(fp, f.amendment.options[0].changes)
    assert (fixed.case16.destination, fixed.case16.total_eet, fixed.case16.alternates) == ("FCOD", "0040", ["FCBB"])
    assert not [x for x in run_rules(fixed, repo) if x.code == "FORMAT_CASE16"]

    _, f = by_code["TYPE_INCONNU"]
    labels = [o.label.split(" ")[0] for o in f.amendment.options]
    assert f.amendment.kind == "candidats" and "E75L" in labels and "E75S" in labels

    _, f = by_code["AERODROME_FERME"]
    assert f.amendment.kind == "agent"

    fp, f = by_code["TRANSITION_MANQUANTE"]
    assert apply_changes(fp, f.amendment.options[0].changes).case8.flight_rules == "Z"
