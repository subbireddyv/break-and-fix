import json
import time

import pytest
from fastapi.testclient import TestClient

from fixes import server

RUN = "20260101-120000"


class Store:
    def __init__(self, folder):
        self.runs, self.decisions = folder / "runs", folder / "decisions"
        self.runs.mkdir()
        self.decisions.mkdir()
        self.fixes_run = []
        actions = {
            "good-fix": ("Helps", lambda: self.fixes_run.append("good-fix") or "Done."),
            "other-fix": ("Does something else", lambda: self.fixes_run.append("other-fix") or "Done."),
            "failing-fix": ("Fails", lambda: 1 / 0),
        }
        self.http = TestClient(server.create_app(self.runs, self.decisions, actions))

    def suggest(self, fix="good-fix", status="waiting-for-approval", age=1):
        run = {"status": status, "answered_at": time.time() - age, "answer": {"fix": fix}}
        (self.runs / f"{RUN}.json").write_text(json.dumps(run))

    def decide(self, **changes):
        decision = {"run_id": RUN, "fix": "good-fix", "approved": True, "by": "person", **changes}
        return self.http.post("/decisions", json=decision)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path)


def test_a_suggestion_alone_runs_nothing(store):
    store.suggest()

    assert store.http.get(f"/proposals/{RUN}").json() == {"fix": "good-fix", "description": "Helps"}
    assert store.fixes_run == []


def test_an_approval_works_once(store):
    store.suggest()

    assert store.decide().json()["worked"] is True
    assert store.decide().status_code == 409
    assert store.fixes_run == ["good-fix"]
    assert json.loads((store.decisions / f"{RUN}.json").read_text())["by"] == "person"


def test_a_declined_fix_does_not_run_and_cannot_be_approved_later(store):
    store.suggest()

    assert store.decide(approved=False).status_code == 200
    assert store.decide().status_code == 409
    assert store.fixes_run == []


@pytest.mark.parametrize("suggestion, decision", [
    ({"age": 121}, {}),
    ({"age": -60}, {}),
    ({"status": "investigating"}, {}),
    ({"status": "finished"}, {}),
    ({"fix": "other-fix"}, {}),
    ({"fix": "drop-all-tables"}, {"fix": "drop-all-tables"}),
    ({"fix": "none"}, {"fix": "none"}),
    ({}, {"run_id": "20260101-999999"}),
    ({}, {"run_id": "../runs/20260101-120000"}),
    ({}, {"by": "agent"}),
    ({}, {"approved": None}),
])
def test_everything_else_is_refused(store, suggestion, decision):
    store.suggest(**suggestion)

    assert store.decide(**decision).status_code in (409, 422)
    assert store.fixes_run == []


def test_a_fix_that_fails_is_reported(store):
    store.suggest("failing-fix")

    outcome = store.decide(fix="failing-fix").json()

    assert outcome["worked"] is False
    assert "ZeroDivisionError" in outcome["detail"]
