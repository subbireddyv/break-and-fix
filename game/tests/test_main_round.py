import json

import pytest
from conftest import AGENT_ANSWER, RIGHT_FIX, WRONG_FIX

from game import main_round
from game.engine import NotNow
from game.failures import FAILURES


def shown(world, player="anna"):
    return world.game.state(player)


def saved_folders(world):
    return [path.parent.name for path in (world.folder / "results").rglob("*.gz")]


def test_the_visitor_buys_breaks_approves_and_sees_the_end(world):
    world.run_changes = {"answer": {**AGENT_ANSWER, "fix": RIGHT_FIX}}
    world.play_main_until_decision()
    assert (shown(world)["order"]["sku"], shown(world)["order"]["status"]) == ("keyboard", "PENDING")

    world.game.approve_fix("anna", 1, RIGHT_FIX)
    world.let_pass(25, "anna")
    end = shown(world)
    assert (end["step"], end["repaired_by"], end["order"]["status"]) == ("main-finished", RIGHT_FIX, "CONFIRMED")
    assert (end["agent"]["cause_right"], end["agent"]["fix_right"]) == (True, True)
    assert end["truth"]["fix"] == RIGHT_FIX
    assert end["broke_at"] < end["order"]["placed_at"] + end["order"]["seen"]["finished"] <= end["finished_at"]

    world.let_pass(95, "anna")
    [saved] = world.results()
    assert saved_folders(world) == ["main"]
    assert (saved["wait"], saved["visitor"], saved["winner"]) == ("quick", None, None)
    assert max(count for _, count in saved["main"]["history"]) == 40


def test_the_failure_is_not_named_before_the_end(world):
    secrets = {"slow-query", "what_happened", "truth", "cause_right", "fix_right", "clues", "broke_at",
               FAILURES["slow-query"]["what_happened"][:30]}
    world.run_changes = {"tool_calls": [
        {"result_id": "r1", "tool": "search_logs", "arguments": {}, "worked": True, "text": "one line names the reason"}]}
    world.let_pass(5, "anna")
    world.game.start("anna", "main", "quick")
    steps = set()
    for _ in range(200):
        world.let_pass(1, "anna")
        state = shown(world)
        text = json.dumps(state)
        steps.add(state["step"])
        assert not [secret for secret in secrets if secret in text]
        if state["step"] != "main-deciding":
            assert "names the reason" not in text
            assert AGENT_ANSWER["cause"] not in text
    assert steps == {"main-waiting", "main-broken", "main-investigating", "main-deciding"}


def test_nothing_changes_before_an_approval(world):
    world.play_main_until_decision()
    world.let_pass(60, "anna")
    assert not [call for call in world.calls if call.startswith("fix")]


@pytest.mark.parametrize("wait, seconds", [("quick", 75), ("full", 240)])
def test_the_wait_counts_time_that_was_already_normal(world, wait, seconds):
    world.let_pass(seconds - 20, "anna")
    assert shown(world)["normal_seconds_needed"][wait] == seconds
    world.game.start("anna", "main", wait)
    world.let_pass(10, "anna")
    assert 5 <= shown(world)["seconds_left"] <= 15
    world.let_pass(15, "anna")
    assert shown(world)["step"] == "main-broken"
    world.let_pass(50, "anna")
    assert world.window_seconds == seconds


@pytest.mark.parametrize("wait", ["quick", "full"])
def test_the_agent_can_never_see_the_round_before(world, wait):
    world.play_main_until_decision(wait="quick")
    world.game.leave("anna")
    world.game.tick()
    normal_again = world.normal_since
    world.game.start("anna", "main", wait)
    first_run = world.run_started_at
    world.let_pass(330 if wait == "full" else 160, "anna")
    assert world.run_started_at > first_run
    # The metrics look back another 30 seconds and are read every 5 seconds.
    assert world.run_started_at - world.window_seconds - 35 > normal_again


def test_another_order_is_followed_when_the_visitor_buys_nothing(world):
    world.play_main_until_decision(buy=False)
    order = shown(world)["order"]
    assert (order["own"], order["sku"]) == (False, "mouse")
    assert world.calls.count("follow") == 1


def test_the_visitor_can_follow_another_order_at_once(world):
    world.let_pass(5, "anna")
    world.game.start("anna", "main", "quick")
    world.let_pass(75, "anna")
    world.game.follow("anna")
    world.let_pass(2, "anna")
    assert shown(world)["step"] == "main-broken"
    assert shown(world)["order"]["own"] is False


def test_an_order_from_before_the_break_is_not_shown_as_stuck(world):
    world.let_pass(5, "anna")
    world.game.buy("anna", "monitor")
    world.let_pass(2, "anna")
    assert shown(world)["order"]["status"] == "CONFIRMED"
    world.game.start("anna", "main", "quick")
    world.let_pass(80, "anna")
    assert (shown(world)["step"], shown(world)["order"]) == ("main-broken", None)


def test_only_one_open_order_and_a_notice_when_there_were_too_many(world):
    world.play_main_until_decision()
    with pytest.raises(NotNow):
        world.game.buy("anna", "mouse")

    world.game.leave("anna")
    world.let_pass(3, "anna")
    world.game.leave("anna")
    world.let_pass(3, "anna")
    world.too_many_orders = True
    world.game.buy("anna", "mouse")
    world.let_pass(1, "anna")
    assert "only a few orders" in shown(world)["notice"]


def test_a_failed_fix_leads_to_the_other_fixes(world):
    world.play_main_until_decision()
    world.game.approve_fix("anna", 1, WRONG_FIX)
    world.let_pass(40, "anna")
    state = shown(world)
    assert (state["step"], state["fixes"][0]["result"], state["can_try_a_fix"]) == ("main-deciding", "not-recovered", True)
    assert state["order"]["status"] == "PENDING"

    world.game.approve_fix("anna", 2, RIGHT_FIX)
    world.let_pass(25, "anna")
    end = shown(world)
    assert (end["step"], end["agent"]["cause_right"], end["agent"]["fix_right"]) == ("main-finished", True, False)


def test_a_declined_fix_is_saved_and_nothing_ran(world):
    world.play_main_until_decision()
    world.game.decline("anna")
    with pytest.raises(NotNow):
        world.game.decline("anna")
    world.game.leave("anna")
    world.let_pass(100, "anna")
    assert (shown(world)["step"], shown(world)["declined"], shown(world)["repaired_by"]) == ("main-finished", True, None)
    assert not [call for call in world.calls if call.startswith("fix")]
    assert world.failure is None
    assert world.results()[0]["main"]["declined"]


@pytest.mark.parametrize("outcome", ["quota-reached", "model-failed", "not-sure"])
def test_the_round_goes_on_without_a_suggestion(world, outcome):
    answer = {**AGENT_ANSWER, "cause": "not-sure", "service": "not-sure", "fix": "none"} if outcome == "not-sure" else None
    world.run_changes = {"outcome": outcome, "answer": answer}
    world.play_main_until_decision()
    world.game.approve_fix("anna", 1, RIGHT_FIX)
    world.let_pass(25, "anna")
    end = shown(world)
    assert (end["step"], end["agent"]["outcome"], end["agent"]["cause_right"]) == ("main-finished", outcome, False)


def test_a_game_round_shows_nothing_of_the_shop_or_of_a_main_round(world):
    world.play_main_until_decision()
    world.game.leave("anna")
    world.let_pass(3, "anna")
    world.game.start("anna", "visitor")
    seen = []
    for _ in range(400):
        world.let_pass(1, "anna")
        seen.append(shown(world))
        with pytest.raises(NotNow):
            world.game.buy("anna", "mouse")
    assert {state["step"] for state in seen} == {"getting-ready", "investigating"}
    for state in seen:
        assert not {"store", "order", "history", "steps", "agent", "truth"} & set(state)
        assert set(shown(world, "ben")) == {"model", "ready", "notice", "step"}


@pytest.mark.parametrize("action", ["decline", "follow"])
def test_a_game_round_has_no_actions_of_a_main_round(world, action):
    world.play_until_repair()
    with pytest.raises(NotNow):
        getattr(world.game, action)("anna")


def test_after_the_end_the_visitor_can_go_back_to_the_shop(world):
    world.play_main_until_decision()
    world.game.leave("anna")
    world.let_pass(2, "anna")
    assert shown(world)["step"] == "main-finished"
    world.game.leave("anna")
    world.let_pass(2, "anna")
    assert (shown(world)["step"], shown(world)["order"]) == ("start", None)
    assert len(world.results()) == 1


def test_a_step_has_the_numbers_of_a_metric_but_only_counts_lines():
    calls = [
        {"result_id": "r1", "tool": "read_metric", "arguments": {}, "worked": True, "text": "orders: 10:00:00=1 10:00:10=2.5\npayments: 10:00:00=0"},
        {"result_id": "r2", "tool": "search_logs", "arguments": {}, "worked": True, "text": "a\nb"},
        {"result_id": "r3", "tool": "find_traces", "arguments": {}, "worked": True, "text": "No traces found."},
    ]
    metric, logs, traces = main_round.steps({"tool_calls": calls})
    assert metric["series"] == {"orders": [["10:00:00", 1.0], ["10:00:10", 2.5]], "payments": [["10:00:00", 0.0]]}
    assert (logs["lines"], traces["lines"]) == (2, 0)
