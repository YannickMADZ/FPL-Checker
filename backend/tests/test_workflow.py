"""Cycle de vie complet via l'API : rien ne bloque, l'agent approuve en dernier."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

# Vol demain à 13h00 UTC : les contrôles temporels (DOF/) sont satisfaits
TOMORROW = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%y%m%d")
MSG = ("(FPL-TNALT-VG\n-C208/M-SDGLORY/E\n-FCBS1300\n-N0160VFR DCT\n-FCBD0030 FCBB\n"
       f"-PBN/C2 DOF/{TOMORROW} REG/TNALT OPR/JETSTREAM AVIATION CONGO)")


@pytest.fixture()
def client(reference_db):
    from app.api.main import app
    with TestClient(app) as c:
        yield c


def _submit(client, msg=MSG):
    fp = client.post("/fpl-message/parse", json={"message": msg}).json()
    return client.post("/flight-plans", json={"operator": "op1", "flight_plan": fp}).json()


def test_plan_with_errors_still_reaches_agent(client):
    p = _submit(client)
    assert p["status"] == "soumis_agent" and p["open_findings"] == 1
    assert p["message"].startswith("(FPL-TNALT-VG")
    assert any(x["id"] == p["id"] for x in client.get("/agent/queue").json())


def test_accept_amendment_rechecks_then_approve(client):
    p = _submit(client)
    fk = p["findings"][0]["id"]
    p = client.post(f"/flight-plans/{p['id']}/findings/{fk}/decision",
                    json={"agent": "ag1", "decision": "accepte", "option_index": 0}).json()
    assert p["run"] == 2 and p["open_findings"] == 0 and "-C208/L-" in p["message"]
    p = client.post(f"/flight-plans/{p['id']}/approve", json={"agent": "ag1"}).json()
    assert p["status"] == "approuve" and p["message_version"] == "definitif"


def test_approve_requires_reason_for_kept_deviations(client):
    p = _submit(client, MSG.replace("C208/M", "E75B/M"))
    r = client.post(f"/flight-plans/{p['id']}/approve", json={"agent": "ag1"})
    assert r.status_code == 409
    p = client.post(f"/flight-plans/{p['id']}/approve",
                    json={"agent": "ag1", "reason": "Type confirmé par l'exploitant"}).json()
    assert p["status"] == "approuve" and p["findings"][0]["status"] == "conserve"
    cands = client.get("/ref/candidates").json()
    assert any(c["value"] == "E75B" and c["kind"] == "type" for c in cands)


def test_reject_needs_reason_and_keeps_deviation(client):
    p = _submit(client)
    fk = p["findings"][0]["id"]
    url = f"/flight-plans/{p['id']}/findings/{fk}/decision"
    assert client.post(url, json={"agent": "ag1", "decision": "rejete"}).status_code == 409
    p = client.post(url, json={"agent": "ag1", "decision": "rejete", "reason": "Vérifié"}).json()
    assert p["open_findings"] == 0 and p["findings"][0]["status"] == "conserve"


def test_modify_value_by_agent(client):
    p = _submit(client, MSG.replace("FCBD0030", "ABCD0030"))
    f = next(x for x in p["findings"] if x["code"] == "AERODROME_INCONNU")
    p = client.post(f"/flight-plans/{p['id']}/findings/{f['id']}/decision",
                    json={"agent": "ag1", "decision": "modifie", "value": "FCBD"}).json()
    assert "-FCBD0030" in p["message"]


def test_return_and_resubmit(client):
    p = _submit(client)
    pid = p["id"]
    assert client.post(f"/flight-plans/{pid}/return", json={"agent": "ag1"}).status_code == 409
    p = client.post(f"/flight-plans/{pid}/return", json={"agent": "ag1", "reason": "Sillage à corriger"}).json()
    assert p["status"] == "renvoye"
    fp = p["flight_plan"]
    fp["case9"]["wake_category"] = "L"
    p = client.put(f"/flight-plans/{pid}", json={"operator": "op1", "flight_plan": fp}).json()
    assert p["status"] == "soumis_agent" and p["open_findings"] == 0


def test_validate_endpoint_never_blocks(client):
    r = client.post("/flight-plans/validate", json={"case7": {"aircraft_id": "??"}})
    assert r.status_code == 200 and r.json()["counts"]["erreurs"] > 0


def test_rules_overview(client):
    _submit(client)  # C208/M -> SILLAGE_INCOHERENT
    rules = client.get("/rules").json()
    assert len(rules) >= 40
    assert {r["nature"] for r in rules} == {"omission", "syntaxe", "reglementaire", "referentiel",
                                            "coherence", "local", "temporel"}
    assert {r["severity"] for r in rules} == {"bloquant", "erreur", "avertissement", "a_verifier"}
    sillage = next(r for r in rules if r["code"] == "SILLAGE_INCOHERENT")
    assert sillage["plans_affected"] >= 1 and sillage["amendment"]
    s = client.get("/rules/settings").json()
    assert {a["icao_code"] for a in s["closed_aerodromes"]} == {"FCBI", "FCBG"}
    assert any(t["designator"] == "BE20" for t in s["multi_wake_types"])


def test_blocking_error_prevents_approval_until_corrected(client):
    fp = client.post("/fpl-message/parse", json={"message": MSG.replace("-PBN/C2 ", "-STS/STATE PBN/C2 ")
                     .replace("TNALT-VG", "CONGO01-IG").replace("C208/M", "C208/L")}).json()
    fp["filing"]["head_of_state"] = True     # statut explicite (catalogue V1.3)
    p = client.post("/flight-plans", json={"operator": "op1", "flight_plan": fp}).json()
    blocking = [f for f in p["findings"] if f["severity"] == "bloquant"]
    assert p["status"] == "soumis_agent" and [f["code"] for f in blocking] == ["STS_HEAD_MANQUANT"]
    pid, fk = p["id"], blocking[0]["id"]
    # ni conservation avec motif, ni approbation
    assert client.post(f"/flight-plans/{pid}/findings/{fk}/decision",
                       json={"agent": "ag1", "decision": "rejete", "reason": "x"}).status_code == 409
    assert client.post(f"/flight-plans/{pid}/approve", json={"agent": "ag1", "reason": "x"}).status_code == 409
    # correction acceptée -> approbation possible
    p = client.post(f"/flight-plans/{pid}/findings/{fk}/decision",
                    json={"agent": "ag1", "decision": "accepte", "option_index": 0}).json()
    assert p["blocking_findings"] == 0 and "STS/HEAD STATE" in p["message"]
    kept_reason = {"agent": "ag1", "reason": "Écarts non bloquants vérifiés"}
    assert client.post(f"/flight-plans/{pid}/approve", json=kept_reason).json()["status"] == "approuve"


def test_reception_time_is_recorded_and_used(client):
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%y%m%d")
    p = _submit(client, MSG.replace(f"DOF/{TOMORROW}", f"DOF/{yesterday}"))
    assert p["received_at"] is not None
    assert any(f["code"] == "DOF_DELAI_INSUFFISANT" and f["severity"] == "bloquant" for f in p["findings"])


# ---------------------------------------------------------------- amendement 09/12/2026 (§7, §10)
def test_original_values_are_kept_after_amendment(client):
    p = _submit(client)
    fk = p["findings"][0]["id"]
    p = client.post(f"/flight-plans/{p['id']}/findings/{fk}/decision",
                    json={"agent": "ag1", "decision": "accepte", "option_index": 0}).json()
    assert p["flight_plan"]["case9"]["wake_category"] == "L"
    assert p["original_flight_plan"]["case9"]["wake_category"] == "M"     # saisie d'origine intacte


def test_no_correction_without_explicit_decision(client):
    p = _submit(client)
    assert p["flight_plan"]["case9"]["wake_category"] == "M" and p["run"] == 1


def test_control_status_is_distinct_from_decision(client):
    p = _submit(client)
    assert p["status"] == "soumis_agent" and p["control_status"] == "erreurs"


def test_blocking_needs_documented_arbitration(client):
    p = _submit(client, MSG.replace("-FCBD0030", "-ZZZZ0030"))
    blk = [f for f in p["findings"] if f["severity"] == "bloquant"]
    assert blk and p["control_status"] == "anomalies_bloquantes"
    url = f"/flight-plans/{p['id']}/findings/{blk[0]['id']}/decision"
    assert client.post(f"/flight-plans/{p['id']}/approve", json={"agent": "ag1", "reason": "x"}).status_code == 409
    assert client.post(url, json={"agent": "ag1", "decision": "rejete", "reason": "x"}).status_code == 409
    assert client.post(url, json={"agent": "ag1", "decision": "arbitre", "reason": "Accord CCR"}).status_code == 409
    p = client.post(url, json={"agent": "ag1", "decision": "arbitre", "reason": "Accord CCR",
                               "reference": "Message CCR Brazzaville n° 123"}).json()
    f = next(x for x in p["findings"] if x["id"] == blk[0]["id"])
    assert f["status"] == "arbitre" and f["kept_reference"].startswith("Message CCR")
    assert p["blocking_findings"] == 0
    p = client.post(f"/flight-plans/{p['id']}/approve", json={"agent": "ag1", "reason": "Écarts vus"}).json()
    assert p["status"] == "approuve"


def test_arbitration_is_reserved_to_blocking(client):
    p = _submit(client)
    url = f"/flight-plans/{p['id']}/findings/{p['findings'][0]['id']}/decision"
    r = client.post(url, json={"agent": "ag1", "decision": "arbitre", "reason": "x", "reference": "y"})
    assert r.status_code == 409


def test_live_validation_never_calls_the_rag(client, monkeypatch):
    """Le contrôle en direct doit rester instantané : aucune explication documentée n'y est calculée."""
    import app.services.explanations as ex

    def boom():
        raise AssertionError("get_explainer appelé pendant /flight-plans/validate")
    monkeypatch.setattr("app.services.workflow.get_explainer", boom, raising=False)
    r = client.post("/flight-plans/validate", json=client.post("/fpl-message/parse", json={"message": MSG}).json())
    assert r.status_code == 200 and r.json()["findings"][0]["explanation"]
    assert ex  # module importé


def test_explain_endpoint_returns_one_explanation(client):
    fp = client.post("/fpl-message/parse", json={"message": MSG}).json()
    f = client.post("/flight-plans/validate", json=fp).json()["findings"][0]
    r = client.post("/findings/explain", json=f)
    assert r.status_code == 200 and r.json()["explanation"] and r.json()["engine"] in ("statique", "rag")
