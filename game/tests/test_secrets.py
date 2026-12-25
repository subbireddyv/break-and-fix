"""Nothing about the failure or the agent's answer may leave the server before the visitor has answered."""

import json
from concurrent.futures import ProcessPoolExecutor

import pytest
from conftest import RIGHT, World
from fastapi.testclient import TestClient

from game.failures import FAILURES
from game.server import create_app

SECRETS_OF_THE_AGENT = ("The agent explains", "confidence", "tool_calls", "answered", "requests")
# The name of this failure is also a public choice, so finding it in the lists means nothing.
SECRET_NAMES = [name for name in FAILURES if name != "consumer-stopped"]


def replies_before_the_answer(case):
    folder, failure, run_seconds = case
    folder.mkdir()
    world = World(folder)
    world.run_seconds = run_seconds
    game = world.new_game(failure)
    client = TestClient(create_app(game), base_url="http://localhost:8080", headers={"Origin": "http://localhost:8080"})
    replies = []

    def note(response):
        headers = {name: value for name, value in response.headers.items() if name != "set-cookie"}
        replies.append((response.status_code, headers, response.text))

    note(client.get("/api/state"))
    game.tick()
    note(client.get("/api/choices"))
    note(client.post("/api/start", json={"kind": "visitor"}))
    for second in range(420):
        world.now += 1
        game.tick()
        note(client.get("/api/state"))
        note(client.get("/api/evidence"))
        if second % 50 == 0:
            note(client.post("/api/fix", json={"attempt": 1, "fix": RIGHT["fix"]}))
            note(client.get("/api/truth"))
    assert json.loads(replies[-1][2])["end"] == 240
    return replies


def test_replies_are_the_same_for_every_failure_and_every_agent(tmp_path, capfd):
    cases = [(tmp_path / f"{failure}-{seconds}", failure, seconds) for failure in FAILURES for seconds in (5, 119)]
    with ProcessPoolExecutor() as pool:
        replies = list(pool.map(replies_before_the_answer, cases))

    assert all(other == replies[0] for other in replies[1:])
    everything = str(replies[0])
    for secret in (*SECRET_NAMES, *SECRETS_OF_THE_AGENT, *(failure["what_happened"][:30] for failure in FAILURES.values())):
        assert secret not in everything
    output = capfd.readouterr()
    assert not any(name in output.out + output.err for name in FAILURES)


@pytest.mark.parametrize("part", ["status", "break", "agent", "evidence", "reset", "fix", "choices"])
@pytest.mark.parametrize("failure", FAILURES)
def test_the_log_never_names_the_failure(tmp_path, capfd, part, failure):
    world = World(tmp_path)
    world.new_game(failure)
    world.game.state("anna")
    world.game.tick()
    world.game.start("anna", "visitor")
    world.let_pass(200, "anna")
    world.broken = {part}
    world.let_pass(500, "anna")

    output = capfd.readouterr()
    assert not any(name in output.out + output.err for name in FAILURES)


def test_the_reveal_keeps_the_fix_secret_until_the_store_is_repaired(world):
    world.play_until_repair()
    shown = world.game.state("anna")

    assert shown["truth"]["cause"] == RIGHT["cause"]
    assert set(shown["truth"]) == {"cause", "service", "clues"}
    assert (shown["visitor"]["fix_right"], shown["agent"]["fix_right"]) == (None, None)
    assert "winner" not in shown

    world.game.leave("anna")
    world.game.tick()
    shown = world.game.state("anna")
    assert shown["truth"]["fix"] == RIGHT["fix"]
    assert shown["truth"]["what_happened"]
    assert (shown["visitor"]["fix_right"], shown["agent"]["fix_right"]) == (True, False)


def test_the_clues_do_not_give_the_fix_away():
    for failure in FAILURES.values():
        text = json.dumps(failure["clues"]).lower()
        assert not any(word in text for word in ("lock", "permission", "denied", "reader for new orders", "blocking"))


def test_another_browser_learns_nothing(world):
    world.play_until_repair()

    assert set(world.game.state("ben")) == {"model", "ready", "notice", "step"}
    assert world.step("ben") == "busy"
