import httpx
import pytest
from conftest import answer, saved_reply

from investigator import instructions, investigation
from investigator.gemini import GeminiChat
from investigator.tools import Window

SEARCH = ("search_logs", {"service": "payments"})


def run(network, clock, *replies):
    network.model_replies = list(replies)
    http = network.client()
    chat = GeminiChat(http, "test-model", instructions.INSTRUCTIONS, instructions.TOOL_DECLARATIONS, "Find out why.")
    record = {}
    investigation.investigate(chat, http, Window(0, 2e9), record, clock=clock, sleep=clock.sleep)
    return record


def test_answers_with_checked_evidence(network, clock):
    record = run(network, clock, saved_reply(SEARCH), saved_reply(("give_answer", answer())))

    assert record["outcome"] == "answered"
    assert record["answer"] == answer()
    assert record["removed_evidence"] == 0
    assert record["requests"] == 2
    assert record["model_version"] == "saved-answer"


def test_returns_the_model_turn_unchanged_with_matching_results(network, clock):
    first = saved_reply(SEARCH)
    run(network, clock, first, saved_reply(("give_answer", answer())))

    _, model_turn, results = network.model_requests()[1]["contents"]
    assert model_turn == first["candidates"][0]["content"]
    assert results["parts"][0]["functionResponse"]["id"] == "call-0"
    assert results["parts"][0]["functionResponse"]["response"]["result_id"] == "r1"


def test_removes_made_up_evidence_and_counts_it(network, clock):
    real = answer()["evidence"][0]
    made_up = [
        {"result_id": "r1", "quote": "payments ERROR disk is full", "meaning": ""},
        {"result_id": "r2", "quote": real["quote"], "meaning": "There is no such result."},
        {"result_id": "r1", "quote": "payments", "meaning": "Too short to prove anything."},
    ]
    record = run(network, clock, saved_reply(SEARCH), saved_reply(("give_answer", answer(evidence=[real, *made_up]))))

    assert record["answer"]["evidence"] == [real]
    assert record["removed_evidence"] == 3
    assert len(record["original_answer"]["evidence"]) == 4


def test_answer_without_real_evidence_becomes_not_sure(network, clock):
    made_up = [{"result_id": "r1", "quote": "nothing like this was logged", "meaning": ""}]
    record = run(network, clock, saved_reply(SEARCH), saved_reply(("give_answer", answer(evidence=made_up))))

    assert record["outcome"] == "not-sure"
    assert record["answer"]["fix"] == "none"
    assert record["answer"]["service"] == "not-sure"
    assert record["original_answer"]["cause"] == "payments-errors"


def test_the_words_of_a_search_do_not_count_as_evidence(network, clock):
    network.log_lines = []
    search = ("search_logs", {"text": "connection pool exhausted"})
    quote = [{"result_id": "r1", "quote": "connection pool exhausted", "meaning": ""}]
    record = run(network, clock, saved_reply(search), saved_reply(("give_answer", answer(evidence=quote))))

    assert record["removed_evidence"] == 1


def test_not_sure_never_comes_with_a_fix(network, clock):
    record = run(network, clock, saved_reply(SEARCH), saved_reply(("give_answer", answer(cause="not-sure"))))

    assert record["outcome"] == "not-sure"
    assert record["answer"]["fix"] == "none"


def test_no_problem_never_comes_with_a_fix(network, clock):
    record = run(network, clock, saved_reply(SEARCH), saved_reply(("give_answer", answer(cause="no-problem"))))

    assert record["outcome"] == "answered"
    assert (record["answer"]["service"], record["answer"]["fix"]) == ("none", "none")


def test_choices_outside_the_lists_are_refused(network, clock):
    record = run(
        network, clock,
        saved_reply(SEARCH),
        saved_reply(("give_answer", answer(fix="drop-all-tables"))),
        saved_reply(("give_answer", answer(cause="aliens"))),
        saved_reply(("give_answer", answer(service="controls"))),
        saved_reply(("give_answer", {k: v for k, v in answer().items() if k != "service"})),
        saved_reply(("give_answer", answer())),
    )

    assert record["outcome"] == "answered"
    assert record["requests"] == 6


def test_stops_at_the_request_limit_and_forces_an_answer_first(network, clock):
    record = run(network, clock, *[saved_reply(SEARCH)] * 20)

    assert record["outcome"] == "request-limit"
    assert len(network.model_requests()) == investigation.MAX_REQUESTS
    modes = [r["toolConfig"]["functionCallingConfig"].get("allowedFunctionNames") for r in network.model_requests()]
    assert modes[-2:] == [["give_answer"], ["give_answer"]]
    assert modes[0] is None


def test_stops_at_the_tool_limit(network, clock):
    record = run(network, clock, saved_reply(*[SEARCH] * 30), saved_reply(("give_answer", answer())))

    assert len(record["tool_calls"]) == investigation.MAX_TOOL_CALLS
    assert record["outcome"] == "answered"


def test_stops_at_the_time_limit(network, clock):
    busy = httpx.Response(503, json={"error": {"message": "overloaded"}})
    clock.now = 0
    slow_sleep = clock.sleep
    clock.sleep = lambda seconds: slow_sleep(40)
    record = run(network, clock, *[busy] * 20)

    assert record["outcome"] == "time-limit"
    assert record["requests"] == 3


@pytest.mark.parametrize("error", [
    {"message": "You exceeded your quota", "details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}]},
    {"message": "Daily quota used up"},
])
def test_daily_quota_ends_the_run_at_once(network, clock, error):
    record = run(network, clock, saved_reply(SEARCH), httpx.Response(429, json={"error": error}))

    assert record["outcome"] == "quota-reached"
    assert record["requests"] == 2
    assert record["answer"] is None


def test_waits_when_the_limit_per_minute_is_reached(network, clock):
    limited = httpx.Response(429, json={"error": {"message": "slow down", "details": [{"retryDelay": "20s"}]}})
    record = run(network, clock, limited, saved_reply(SEARCH), saved_reply(("give_answer", answer())))

    assert record["outcome"] == "answered"
    assert record["requests"] == 3
    assert record["seconds"] == 21


def test_gives_up_when_the_wait_is_longer_than_the_run(network, clock):
    limited = httpx.Response(429, json={"error": {"message": "slow down", "details": [{"retryDelay": "500s"}]}})

    assert run(network, clock, limited)["outcome"] == "quota-reached"


@pytest.mark.parametrize("reply", [
    httpx.Response(400, json={"error": {"message": "bad key"}}),
    httpx.Response(403, text="<html>not json</html>"),
])
def test_a_refused_request_ends_the_run(network, clock, reply):
    record = run(network, clock, reply)

    assert record["outcome"] == "model-failed"
    assert record["requests"] == 1


def test_survives_lost_connections_and_empty_replies(network, clock):
    record = run(
        network, clock,
        httpx.ReadTimeout("slow"),
        {"candidates": [{"finishReason": "MALFORMED_FUNCTION_CALL"}]},
        {"promptFeedback": {"blockReason": "OTHER"}},
        saved_reply(SEARCH),
        saved_reply(("give_answer", answer())),
    )

    assert record["outcome"] == "answered"
    assert record["requests"] == 5
