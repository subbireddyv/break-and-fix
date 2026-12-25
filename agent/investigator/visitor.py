"""What the visitor of the game sees: the same data as the tools show the model, from the same minutes.

The model asks for one thing at a time and gets text. The visitor gets everything at once, in a form for charts.
"""

import time
from concurrent.futures import ThreadPoolExecutor

from investigator import recovery, tools
from investigator.choices import CAUSES, CONFIDENCE, FIXES, NO_FIX, NO_PROBLEM, NO_SERVICE, NOT_SURE
from investigator.instructions import COMPLAINT
from investigator.tools import METRICS, SERVICES, Window

MAX_LOG_LINES = 5000
MAX_TRACES = 1000
READERS = 8
# Enough to show whether the store recovers.
LIVE_METRICS = ("kafka_messages_waiting", "message_rate", "message_errors", "message_time")
MAX_LIVE_SECONDS = 15 * 60


def choices():
    """The same complaint and lists that the model gets."""
    return {
        "complaint": COMPLAINT,
        "causes": CAUSES,
        "services": [*SERVICES, NO_SERVICE, NOT_SURE],
        "fixes": FIXES,
        "not_sure": NOT_SURE,
        "no_problem": NO_PROBLEM,
        "no_service": NO_SERVICE,
        "no_fix": NO_FIX,
        "confidence": CONFIDENCE,
    }


def evidence(http, window):
    lines = _log_lines(http, window)
    trace_ids = {line[4] for line in lines if line[4]} | _traces_found(http, window)
    with ThreadPoolExecutor(READERS) as pool:
        traces = pool.map(lambda trace_id: _trace(http, window, trace_id), sorted(trace_ids))
    return {
        "start": window.start,
        "end": window.end,
        "metrics": [_metric(http, window, name) for name in METRICS],
        # Each line: milliseconds, service, level, text, trace id.
        "logs": lines,
        # Each step: milliseconds, service, name, duration in milliseconds, query, error.
        "traces": sorted((trace for trace in traces if trace["steps"]), key=lambda trace: trace["steps"][0][0]),
    }


def live(http, since):
    now = time.time()
    window = Window(max(since, now - MAX_LIVE_SECONDS), now)
    return {"problems": recovery.problems(http), "metrics": [_metric(http, window, name) for name in LIVE_METRICS]}


def _metric(http, window, name):
    """Turns the text of the tool back into numbers, so that both sides see the same rounding and gaps."""
    text = tools.read_metric(http, window, {"name": name})
    count = int((window.end - window.start) // tools.STEP_SECONDS) + 1
    clocks = [tools._clock(window.start + number * tools.STEP_SECONDS) for number in range(count)]
    series = {}
    for line in text.splitlines():
        service, _, values = line.partition(": ")
        if "=" in values:
            by_clock = dict(value.split("=") for value in values.split())
            series[service] = [float(by_clock[clock]) if clock in by_clock else None for clock in clocks]
    return {"name": name, "description": METRICS[name][0], "start": window.start, "step": tools.STEP_SECONDS,
            "series": series}


def _milliseconds(nanoseconds):
    # Cut off like the clock of the tools, so that a quote of the agent has the same time.
    return round(nanoseconds / 1000) // 1000


def _log_lines(http, window):
    params = {
        "query": f'{{service_name=~"{"|".join(SERVICES)}"}}',
        "start": int(window.start * 1e9),
        "end": int(window.end * 1e9),
        "limit": MAX_LOG_LINES,
        "direction": "backward",
    }
    lines = []
    for stream in tools._get(http, f"{tools.LOKI}/loki/api/v1/query_range", params)["data"]["result"]:
        labels = stream["stream"]
        for nanoseconds, line in stream["values"]:
            lines.append((int(nanoseconds), labels.get("service_name"), labels.get("severity_text"),
                          " ".join(line.split())[:tools.MAX_LINE_CHARACTERS], labels.get("trace_id")))
    return [[_milliseconds(nanoseconds), *rest] for nanoseconds, *rest in sorted(lines, key=lambda line: line[0])]


def _traces_found(http, window):
    params = {"q": "{ duration >= 0ms }", "start": int(window.start), "end": int(window.end) + 1, "limit": MAX_TRACES}
    return {trace["traceID"].zfill(32) for trace in tools._get(http, f"{tools.TEMPO}/api/search", params).get("traces", [])}


def _trace(http, window, trace_id):
    trace = tools._get(http, f"{tools.TEMPO}/api/v2/traces/{trace_id}").get("trace") or {}
    steps = []
    for resource in trace.get("resourceSpans", []):
        service = tools._attributes(resource["resource"]).get("service.name")
        for scope in resource["scopeSpans"]:
            steps += [_step(service, step) for step in scope["spans"]
                      if window.contains(int(step["startTimeUnixNano"]) / 1e9)]
    return {"id": trace_id, "steps": sorted(steps, key=lambda step: (step[0], -step[3]))}


def _step(service, step):
    query = tools._attributes(step).get("jdbc.query[0]", "")
    failed = step.get("status", {}).get("code") == "STATUS_CODE_ERROR"
    start, end = int(step["startTimeUnixNano"]), int(step["endTimeUnixNano"])
    return [
        _milliseconds(start), service, step["name"], round((end - start) / 1e6, 3),
        " ".join(query.split())[:tools.MAX_LINE_CHARACTERS] or None,
        " ".join(step["status"].get("message", "no message").split())[:tools.MAX_LINE_CHARACTERS] if failed else None,
    ]
