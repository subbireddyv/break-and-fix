import json
import time

import pytest
from test_approval import RUN, Store


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path)

    def run(**changes):
        record = {"status": "finished", "for_game": True, "started_at": time.time() - 60, "answer": None, **changes}
        (store.runs / f"{RUN}.json").write_text(json.dumps(record))

    def fix(name="good-fix", attempt=1, run_id=RUN):
        return store.http.post("/visitor-decisions", json={"run_id": run_id, "attempt": attempt, "fix": name})

    store.run, store.fix = run, fix
    return store


def test_a_visitor_may_choose_a_fix_the_agent_did_not_suggest(store):
    store.run(answer={"fix": "good-fix"})

    assert store.fix("other-fix").json()["worked"] is True
    assert store.fixes_run == ["other-fix"]
    assert json.loads((store.decisions / f"{RUN}-visitor-1.json").read_text())["by"] == "visitor"


def test_each_attempt_works_once_and_there_are_three(store):
    store.run()

    assert [store.fix(attempt=n).status_code for n in (1, 1, 3, 2, 3, 4)] == [200, 409, 409, 200, 200, 409]
    assert len(store.fixes_run) == 3


@pytest.mark.parametrize("run, fix", [
    ({"for_game": False}, {}),
    ({"for_game": None}, {}),
    ({"status": "investigating"}, {}),
    ({"status": "waiting-for-approval"}, {}),
    ({"started_at": time.time() - 700}, {}),
    ({"started_at": time.time() + 700}, {}),
    ({}, {"name": "drop-all-tables"}),
    ({}, {"attempt": 0}),
    ({}, {"attempt": 2}),
    ({}, {"run_id": "20260101-999999"}),
    ({}, {"run_id": "../runs/20260101-120000"}),
])
def test_everything_else_is_refused(store, run, fix):
    store.run(**run)

    assert store.fix(**fix).status_code == 409
    assert store.fixes_run == []


def test_the_approve_command_does_not_accept_a_run_of_a_game(store):
    store.run(answer={"fix": "good-fix"}, answered_at=time.time())

    assert store.decide().status_code == 409
    assert store.fixes_run == []


def test_lists_what_each_fix_does(store):
    assert store.http.get("/fixes").json()["good-fix"] == "Helps"
