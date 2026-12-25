import pytest

from game import scoring
from game.failures import FAILURES

FAILURE = FAILURES["slow-query"]


def score(cause_right, fix_right, seconds):
    return {"cause_right": cause_right, "fix_right": fix_right, "seconds": seconds}


@pytest.mark.parametrize("visitor, agent, winner", [
    (score(True, False, 200), score(False, True, 10), "visitor"),
    (score(False, True, 10), score(True, False, 200), "agent"),
    (score(True, True, 200), score(True, False, 10), "visitor"),
    (score(True, False, 10), score(True, True, 200), "agent"),
    (score(True, True, 200), score(True, True, 10), "agent"),
    (score(True, False, 9), score(True, False, 10), "visitor"),
    (score(True, True, 10), score(True, True, 10), "tie"),
    (score(False, False, 1), score(False, False, 2), "nobody"),
    (score(False, True, 1), score(False, False, 2), "nobody"),
])
def test_cause_counts_before_fix_and_fix_before_speed(visitor, agent, winner):
    assert scoring.winner(visitor, agent) == winner


@pytest.mark.parametrize("outcome", ["quota-reached", "model-failed", "internal-error", None])
def test_nobody_wins_against_an_agent_that_could_not_play(outcome):
    assert scoring.result(score(True, True, 1), score(False, False, None), outcome) == "no-contest"


def test_an_agent_that_ran_out_of_time_has_lost():
    assert scoring.result(score(True, True, 1), score(False, False, 120), "time-limit") == "visitor"


def test_the_cause_needs_the_right_service():
    answer = {"cause": FAILURE["cause"], "service": "payments", "fix": FAILURE["fix"]}
    assert scoring.score(FAILURE, answer, 5) == score(False, True, 5)
    assert scoring.score(FAILURE, None, None) == score(False, False, None)
