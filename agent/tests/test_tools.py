import json

import httpx
import pytest

from investigator import tools

WINDOW = tools.Window(1_000_000_000, 1_000_000_240)


def use(name, arguments, body=None):
    requests = []

    def reply(request):
        requests.append(request)
        return httpx.Response(200, json=body or {"data": {"result": []}, "traces": []})

    text, worked = tools.use(httpx.Client(transport=httpx.MockTransport(reply)), WINDOW, name, arguments)
    return text, worked, requests


@pytest.mark.parametrize("name, arguments", [
    ("read_metric", {}),
    ("read_metric", {"name": "up"}),
    ("read_metric", {"name": ["memory_used"]}),
    ("search_logs", {"service": 'x"} or {a="b'}),
    ("search_logs", {"level": "debug"}),
    ("search_logs", {"text": "a" * 101}),
    ("search_logs", {"text": 5}),
    ("find_traces", {"longer_than_ms": "1ms} || {"}),
    ("find_traces", {"longer_than_ms": True}),
    ("find_traces", {"failed": "yes"}),
    ("read_trace", {"trace_id": "../search"}),
    ("read_trace", {}),
    ("delete_logs", {}),
])
def test_bad_arguments_send_nothing(name, arguments):
    _, worked, requests = use(name, arguments)

    assert not worked
    assert requests == []


def test_search_text_cannot_leave_its_quotes():
    _, _, [request] = use("search_logs", {"text": '" } | line_format "x'})

    assert request.url.params["query"] == (
        '{service_name=~"inventory|orders|payments"} |= ' + json.dumps('" } | line_format "x'))


@pytest.mark.parametrize("name, arguments, start", [
    ("read_metric", {"name": "memory_used"}, "1000000000"),
    ("search_logs", {}, "1000000000000000000"),
    ("find_traces", {}, "1000000000"),
])
def test_every_tool_reads_only_inside_the_window(name, arguments, start):
    _, worked, [request] = use(name, arguments)

    assert worked
    assert request.method == "GET"
    assert request.url.params["start"] == start


def test_steps_outside_the_window_are_left_out():
    def trace(seconds):
        return {"traceID": f"{seconds:x}", "rootServiceName": "<not received yet>", "spanSets": [{"spans": [
            {"name": "query", "startTimeUnixNano": str(seconds * 10**9), "durationNanos": "5000000",
             "attributes": [{"key": "service.name", "value": {"stringValue": "orders"}}]}]}]}

    text, _, _ = use("find_traces", {}, {"traces": [trace(999_999_000), trace(1_000_000_100), trace(1_000_000_500)]})

    assert text == f"trace={1_000_000_100:x} 01:48:20 orders query 5ms"


def test_long_results_are_cut():
    lines = [[str(10**18 + number), "x" * 5000] for number in range(100)]
    text, _, _ = use("search_logs", {}, {"data": {"result": [{"stream": {}, "values": lines}]}})

    assert len(text) <= tools.MAX_RESULT_CHARACTERS + 50
    assert text.endswith("The rest is not shown.")


def test_a_failing_source_is_reported_without_details():
    def fail(request):
        raise httpx.ConnectError("no route to http://loki:3100")

    text, worked = tools.use(httpx.Client(transport=httpx.MockTransport(fail)), WINDOW, "search_logs", {})

    assert (text, worked) == ("The tool failed: ConnectError", False)
