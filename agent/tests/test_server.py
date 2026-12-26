import json
import time

import pytest
from conftest import answer, saved_reply
from fastapi.testclient import TestClient

from investigator import recovery, server

SEARCH = ("search_logs", {"service": "payments"})


@pytest.fixture
def client(network, tmp_path, monkeypatch):
    for name in ("runs", "decisions"):
        (tmp_path / name).mkdir()
    monkeypatch.setattr(server, "SECONDS_TO_RUN_FIX", 0)
    monkeypatch.setattr(recovery, "wait_for_recovery", lambda http: {"status": "not-recovered"})
    runs = server.Runs(tmp_path / "runs", tmp_path / "decisions", network.client(), "gemini", "test-model")
    return TestClient(server.create_app(runs))


def wait_for(client, run_id, status):
    give_up_at = time.time() + 10
    while time.time() < give_up_at:
        record = client.get(f"/runs/{run_id}").json()
        if record["status"] == status:
            return record
        time.sleep(0.05)
    raise AssertionError(f"Still {record['status']}")


def test_waits_for_a_decision_and_then_checks_recovery(client, network, tmp_path):
    network.model_replies = [saved_reply(SEARCH), saved_reply(("give_answer", answer()))]
    run_id = client.post("/runs").json()["id"]
    wait_for(client, run_id, "waiting-for-approval")

    assert client.post("/runs").status_code == 409

    decision = {"approved": True, "worked": True, "finished_at": 1}
    (tmp_path / "decisions" / f"{run_id}.json").write_text(json.dumps(decision))
    record = wait_for(client, run_id, "finished")
    assert record["recovery"] == {"status": "not-recovered"}
    assert record["instructions_version"]


def test_finishes_when_nobody_approves(client, network, monkeypatch):
    monkeypatch.setattr(server, "SECONDS_TO_APPROVE", 0)
    network.model_replies = [saved_reply(SEARCH), saved_reply(("give_answer", answer()))]

    record = wait_for(client, client.post("/runs").json()["id"], "finished")

    assert record["decision"] is None
    assert "recovery" not in record


def test_a_failed_run_does_not_block_the_next_one(client, network):
    network.model_replies = []

    record = wait_for(client, client.post("/runs").json()["id"], "finished")

    assert record["outcome"] == "internal-error"
    time.sleep(0.1)
    assert client.post("/runs").status_code == 200


def test_a_run_id_cannot_name_another_file(client):
    assert client.get("/runs/..%2f..%2fetc%2fpasswd").status_code == 404
    assert client.get("/runs/passwd").status_code == 404


def test_a_run_of_a_game_ends_with_the_answer(client, network):
    network.model_replies = [saved_reply(SEARCH), saved_reply(("give_answer", answer()))]

    record = wait_for(client, client.post("/runs?for_game=true").json()["id"], "finished")

    assert record["answer"]["fix"] == "restore-payments-permissions"
    assert "approve_before" not in record
    assert "decision" not in record


def test_the_tools_and_the_evidence_use_the_shorter_time_of_a_quick_round(client, network):
    network.model_replies = [saved_reply(("read_metric", {"name": "message_rate"})), saved_reply(("give_answer", answer()))]
    run_id = client.post("/runs?for_game=true&window_seconds=75").json()["id"]
    record = wait_for(client, run_id, "finished")
    client.get(f"/runs/{run_id}/evidence")

    asked = [request.url.params for request in network.requests if request.url.host == "prometheus"]
    assert len(asked) > 1
    assert all(abs(float(one["end"]) - float(one["start"]) - 75) < 1 for one in asked)
    assert record["window_seconds"] == 75


@pytest.mark.parametrize("seconds", [10, 241])
def test_the_time_that_a_run_can_see_has_limits(client, seconds):
    assert client.post(f"/runs?window_seconds={seconds}").status_code == 422
