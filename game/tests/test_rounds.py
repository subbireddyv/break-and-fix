import pytest
from conftest import CHOICES, RIGHT, RIGHT_FIX, WRONG_FIX, World

from game.engine import NotNow


def finish(world):
    world.game.leave("anna")
    world.game.tick()
    assert world.step() == "finished"
    world.let_pass(100, "anna")


def test_a_whole_round_with_a_second_fix(world):
    world.play_until_repair()
    world.game.approve_fix("anna", 1, WRONG_FIX)
    world.let_pass(10, "anna")
    assert not world.game.state("anna")["can_try_a_fix"]
    world.let_pass(30, "anna")
    assert world.game.state("anna")["fixes"][0]["result"] == "not-recovered"

    world.game.approve_fix("anna", 2, RIGHT_FIX)
    world.let_pass(25, "anna")
    shown = world.game.state("anna")
    assert (shown["repaired_by"], shown["fixes"][1]["result"]) == (RIGHT_FIX, "recovered")
    assert not shown["can_try_a_fix"]

    finish(world)
    shown = world.game.state("anna")
    assert shown["winner"] == "visitor"
    [saved] = world.results()
    assert (saved["outcome"], saved["kind"], saved["failure"]) == ("played", "visitor", "slow-query")
    assert saved["visitor"]["seconds"] == 30
    assert world.failure is None


def test_the_saved_round_holds_nothing_about_the_person(world):
    world.play_until_repair(player="secret-cookie")
    world.let_pass(700, "secret-cookie")

    [saved] = world.results()
    assert "secret-cookie" not in str(saved)


def test_the_failure_waits_for_four_normal_minutes(world):
    world.game.state("anna")
    world.game.tick()
    world.let_pass(100, "anna")
    world.game.start("anna", "visitor")
    world.let_pass(135, "anna")
    assert "break" not in world.calls

    world.let_pass(10, "anna")
    assert "break" in world.calls
    assert world.game.state("anna")["seconds_left"] > 40


def test_a_second_round_waits_for_four_new_normal_minutes(world):
    world.play_until_repair()
    finish(world)
    calls = len(world.calls)
    world.game.start("anna", "visitor")
    world.let_pass(130, "anna")
    assert "break" not in world.calls[calls:]
    world.let_pass(30, "anna")
    assert "break" in world.calls[calls:]


def test_orders_flow_only_while_somebody_uses_the_page(world):
    world.let_pass(5)
    assert world.calls == []
    world.let_pass(5, "anna")
    assert world.calls == ["orders on"]
    world.let_pass(170)
    assert world.orders == "running"
    world.let_pass(20)
    assert world.calls == ["orders on", "orders off"]


def test_orders_also_stop_after_a_crash_of_the_game(world):
    world.let_pass(5, "anna")
    world.new_game()
    world.let_pass(170)
    assert world.orders == "running"
    world.let_pass(20)
    assert world.orders == "stopped"


def test_orders_that_somebody_else_started_are_not_stopped(world):
    world.start_orders()
    world.let_pass(5, "anna")
    world.let_pass(300)
    assert world.orders == "running"


def test_a_reload_continues_the_round_and_its_clock(world):
    world.play_until_evidence()
    world.let_pass(100, "anna")
    world.game.evidence("anna")
    assert world.game.state("anna")["seconds_left"] == 200


def test_a_closed_page_resets_the_store_after_three_minutes(world):
    world.play_until_evidence()
    world.let_pass(170)
    assert "reset" not in world.calls
    world.let_pass(20)
    assert "reset" in world.calls
    assert world.failure is None
    assert world.results()[0]["outcome"] == "abandoned"
    assert world.step() == "start"


def test_a_hidden_tab_keeps_the_round(world):
    world.play_until_evidence()
    for _ in range(4):
        world.let_pass(65)
        assert world.step() == "investigating"


@pytest.mark.parametrize("seconds", [3, 280, 320])
def test_stopping_a_round_always_resets_a_broken_store(world, seconds):
    world.game.state("anna")
    world.game.tick()
    world.game.start("anna", "visitor")
    world.let_pass(seconds, "anna")
    world.game.leave("anna")
    world.let_pass(60, "anna")

    assert world.step() == "start"
    assert world.failure is None
    assert ("reset" in world.calls) == ("break" in world.calls)


@pytest.mark.parametrize("part", ["break", "agent", "evidence"])
def test_an_error_ends_the_round_and_resets_the_store(world, part):
    world.game.state("anna")
    world.game.tick()
    world.game.start("anna", "visitor")
    world.broken = {part}
    world.let_pass(600, "anna")

    assert world.failure is None
    assert "reset" in world.calls
    assert world.step() == "start"
    assert world.game.state("anna")["notice"]
    assert world.results()[0]["outcome"] == "failed"


def test_a_reset_is_repeated_until_it_works(world):
    world.play_until_evidence()
    world.broken = {"reset"}
    world.game.leave("anna")
    world.let_pass(20, "anna")
    assert world.failure is not None
    assert world.results() == []

    world.broken = set()
    world.let_pass(2, "anna")
    assert world.failure is None
    assert len(world.results()) == 1


def test_a_crash_in_the_middle_of_a_round_is_repaired_at_the_next_start(world):
    world.play_until_evidence()
    world.new_game()
    world.game.tick()

    assert world.calls[-1] == "reset"
    assert [round["outcome"] for round in world.results()] == ["interrupted"]
    assert world.game.state("anna")["notice"]
    world.new_game().tick()
    assert len(world.results()) == 1


def test_a_crash_after_the_end_does_not_change_the_outcome(world):
    world.play_until_repair()
    world.game.leave("anna")
    world.game.tick()
    world.new_game().tick()
    assert world.results()[0]["outcome"] == "played"


def test_nothing_is_reset_at_the_start_when_no_round_was_broken(world):
    world.let_pass(3)
    assert "reset" not in world.calls


@pytest.mark.parametrize("outcome", ["quota-reached", "model-failed", "internal-error"])
def test_the_visitor_plays_on_when_the_agent_cannot(world, outcome):
    world.run_changes = {"outcome": outcome, "answer": None}
    world.play_until_repair()
    world.game.approve_fix("anna", 1, RIGHT_FIX)
    world.let_pass(25, "anna")
    finish(world)

    shown = world.game.state("anna")
    assert (shown["winner"], shown["repaired_by"], shown["agent"]["outcome"]) == ("no-contest", RIGHT_FIX, outcome)


def test_an_agent_that_never_finishes_does_not_block_the_round(world):
    world.run_seconds = 10_000
    world.play_until_evidence()
    world.game.answer("anna", RIGHT)
    world.let_pass(60, "anna")
    assert world.step() == "waiting-for-agent"
    world.let_pass(90, "anna")
    assert world.step() == "repairing"


def test_a_late_answer_counts_but_there_is_nothing_left_to_repair(world):
    world.play_until_evidence()
    world.let_pass(600, "anna")
    assert world.game.state("anna")["seconds_left"] == 0
    world.game.answer("anna", RIGHT)
    world.game.tick()

    shown = world.game.state("anna")
    assert (shown["step"], shown["ended_by_time_limit"], shown["repaired_by"]) == ("finished", True, None)
    assert shown["visitor"]["cause_right"]


def test_no_answer_ends_the_round(world):
    world.play_until_evidence()
    world.let_pass(950, "anna")
    assert world.step() == "start"
    assert world.results()[0]["outcome"] == "no-answer"


def test_the_time_limit_is_not_counted_as_a_repair(world):
    world.play_until_repair()
    world.let_pass(520, "anna")
    shown = world.game.state("anna")
    assert (shown["step"], shown["repaired_by"], shown["ended_by_time_limit"]) == ("finished", None, True)


def test_a_slow_recovery_belongs_to_the_right_fix(world):
    world.play_until_repair()
    world.repairs = set()
    world.game.approve_fix("anna", 1, RIGHT_FIX)
    world.let_pass(40, "anna")
    world.repaired_at = world.now
    world.game.approve_fix("anna", 2, WRONG_FIX)
    world.let_pass(25, "anna")

    shown = world.game.state("anna")
    assert shown["repaired_by"] == RIGHT_FIX
    assert [fix["result"] for fix in shown["fixes"]] == ["recovered", "not-recovered"]


def test_only_three_fixes_and_no_double_click(world):
    world.play_until_repair()
    world.repairs = set()
    for attempt in (1, 2, 3):
        world.game.approve_fix("anna", attempt, WRONG_FIX)
        with pytest.raises(NotNow):
            world.game.approve_fix("anna", attempt, WRONG_FIX)
        world.let_pass(1, "anna")
        with pytest.raises(NotNow):
            world.game.approve_fix("anna", attempt + 1, WRONG_FIX)
        world.let_pass(40, "anna")
    with pytest.raises(NotNow):
        world.game.approve_fix("anna", 4, RIGHT_FIX)
    assert [call for call in world.calls if call.startswith("fix")] == [f"fix {n} {WRONG_FIX}" for n in (1, 2, 3)]


def test_no_fix_before_the_answer_or_from_another_browser(world):
    world.play_until_evidence()
    with pytest.raises(NotNow):
        world.game.approve_fix("anna", 1, RIGHT_FIX)
    world.game.answer("anna", RIGHT)
    world.game.tick()
    with pytest.raises(NotNow):
        world.game.approve_fix("ben", 1, RIGHT_FIX)
    with pytest.raises(NotNow):
        world.game.approve_fix("anna", 1, "drop-all-tables")
    world.let_pass(3, "anna")
    assert not any(call.startswith("fix") for call in world.calls)


def test_a_fix_that_fails_uses_an_attempt(world):
    world.play_until_repair()
    world.broken = {"fix"}
    world.game.approve_fix("anna", 1, RIGHT_FIX)
    world.let_pass(1, "anna")
    fix = world.game.state("anna")["fixes"][0]
    assert (fix["worked"], fix["detail"]) == (False, "The fix could not be completed.")


@pytest.mark.parametrize("answer", [
    {**RIGHT, "cause": "slow-query"}, {**RIGHT, "service": "kafka"}, {**RIGHT, "fix": "other"},
])
def test_only_listed_answers_count(world, answer):
    world.play_until_evidence()
    with pytest.raises(NotNow):
        world.game.answer("anna", answer)


def test_an_answer_is_final(world):
    world.play_until_evidence()
    world.game.answer("anna", {**RIGHT, "cause": "not-sure"})
    with pytest.raises(NotNow):
        world.game.answer("anna", RIGHT)
    assert world.game.state("anna")["answer"]["cause"] == "not-sure"


@pytest.mark.parametrize("cause, service", [("not-sure", "not-sure"), ("no-problem", "none")])
def test_without_a_known_problem_there_is_no_fix(world, cause, service):
    world.play_until_evidence()
    world.game.answer("anna", {**RIGHT, "cause": cause})
    assert world.game.state("anna")["answer"] == {"cause": cause, "service": service, "fix": "none"}


def test_only_one_round_at_a_time(world):
    world.play_until_evidence()
    for player in ("anna", "ben"):
        with pytest.raises(NotNow):
            world.game.start(player, "visitor")


@pytest.mark.parametrize("marked", ["model", "model_version", "choices"])
def test_a_round_with_the_stand_in_is_never_saved_as_real(tmp_path, monkeypatch, marked):
    world = World(tmp_path)
    if marked == "choices":
        monkeypatch.setitem(CHOICES, "model", "stand-in")
    else:
        world.run_changes = {marked: "stand-in"}
    world.new_game()
    world.play_until_repair()
    finish(world)
    assert [path.parent.name for path in (tmp_path / "results").rglob("*.gz")] == ["stand-in"]
    assert world.results()[0]["kind"] == "stand-in"


def test_a_test_round_is_kept_apart(world):
    world.play_until_evidence(kind="test")
    world.game.answer("anna", RIGHT)
    world.game.tick()
    finish(world)
    assert [path.parent.name for path in (world.folder / "results").rglob("*.gz")] == ["test"]
