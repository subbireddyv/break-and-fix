"""Everything the tools show the model must also be in the evidence of the visitor."""

import httpx
import pytest

from investigator import tools, visitor

START = 1_700_000_000.25
WINDOW = tools.Window(START, START + tools.WINDOW_SECONDS)
OUTSIDE = START - 5
TRACE = "0af7651916cd43dd8448eb211c80319c"


def nanoseconds(seconds):
    return str(int(seconds * 1e9))


def step(name, start, milliseconds, query=None, error=None):
    attributes = [{"key": "jdbc.query[0]", "value": {"stringValue": query}}] if query else []
    status = {"code": "STATUS_CODE_ERROR", "message": error} if error else {}
    return {"name": name, "startTimeUnixNano": nanoseconds(start), "attributes": attributes, "status": status,
            "endTimeUnixNano": str(int(start * 1e9) + milliseconds * 1_000_000), "durationNanos": milliseconds * 1_000_000}


def found(step):
    """The same step in the form of a search result, where everything that was asked for is an attribute."""
    status = step["status"]
    extra = {"service.name": "orders", "status": "error" if status else "unset", "statusMessage": status.get("message", "")}
    attributes = [{"key": key, "value": {"stringValue": value}} for key, value in extra.items()]
    return {**step, "attributes": step["attributes"] + attributes}


STEPS = [step("before", OUTSIDE, 1), step("save", START + 7, 40, query="update  stock"),
         step("charge", START + 9, 12, error="not allowed")]


def monitoring(request):
    path = request.url.path
    if "query_range" in path and "loki" in path:
        return {"data": {"result": [{
            "stream": {"service_name": "orders", "severity_text": "INFO", "trace_id": TRACE},
            "values": [[nanoseconds(START + n), f"Accepted   order {n}"] for n in range(100)],
        }]}}
    if "query_range" in path:
        values = [[START + n * 10, "NaN" if n == 3 else str(n / 7)] for n in range(25) if n != 5]
        return {"data": {"result": [{"metric": {"service": "orders"}, "values": values}]}}
    if path == "/api/search":
        return {"traces": [{"traceID": TRACE.lstrip("0"), "spanSets": [{"spans": [found(one) for one in STEPS]}]}]}
    if "/traces/" in path:
        resource = {"attributes": [{"key": "service.name", "value": {"stringValue": "orders"}}]}
        return {"trace": {"resourceSpans": [{"resource": resource, "scopeSpans": [{"spans": STEPS}]}]}}
    return {"data": {"result": []}}


@pytest.fixture
def http():
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=monitoring(request))))


@pytest.fixture
def evidence(http):
    return visitor.evidence(http, WINDOW)


def test_every_metric_value_is_the_same(http, evidence):
    assert [metric["name"] for metric in evidence["metrics"]] == list(tools.METRICS)
    for metric in evidence["metrics"]:
        text = tools.read_metric(http, WINDOW, {"name": metric["name"]})
        lines = []
        for service, values in metric["series"].items():
            clocks = [tools._clock(metric["start"] + n * metric["step"]) for n in range(len(values))]
            lines.append(f"{service}: " + " ".join(f"{c}={v:.4g}" for c, v in zip(clocks, values) if v is not None))
        assert "\n".join(lines) == text
        assert metric["series"]["orders"].count(None) == 2


def test_every_log_line_is_the_same(http, evidence):
    seen = {f"{tools._clock(at / 1000, milliseconds=True)} {service} {level} {text} trace={trace}"
            for at, service, level, text, trace in evidence["logs"]}
    shown_to_model = tools.search_logs(http, WINDOW, {}).splitlines()

    assert len(seen) == 100
    assert seen.issuperset(shown_to_model[:tools.MAX_LOG_LINES])


def test_every_step_of_a_trace_is_the_same_and_inside_the_window(http, evidence):
    [trace] = evidence["traces"]
    lines = []
    for at, service, name, milliseconds, query, error in trace["steps"]:
        text = f"{tools._clock(at / 1000, milliseconds=True)} {service} {name} {milliseconds:.0f}ms"
        lines.append(text + (f" [{query}]" if query else "") + (f" failed: {error}" if error else ""))

    assert trace["id"] == TRACE
    assert "\n".join(lines) == tools.read_trace(http, WINDOW, {"trace_id": TRACE})
    assert "before" not in str(trace)


def test_the_visitor_gets_the_complaint_and_lists_of_the_model():
    from investigator import instructions
    from investigator.choices import CAUSES, FIXES

    lists = visitor.choices()
    answer = instructions.ANSWER_TOOL["parameters"]["properties"]

    assert lists["complaint"] == instructions.COMPLAINT
    assert [*lists["causes"], lists["not_sure"]] == answer["cause"]["enum"]
    assert lists["services"] == answer["service"]["enum"]
    assert [*lists["fixes"], lists["no_fix"]] == answer["fix"]["enum"]
    assert (lists["causes"], lists["fixes"]) == (CAUSES, FIXES)
