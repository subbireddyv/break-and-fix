"""The read-only tools. Each one sends a GET request with a query that is built here, never by the model."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Callable

PROMETHEUS = "http://prometheus:9090"
LOKI = "http://loki:3100"
TEMPO = "http://tempo:3200"

SERVICES = ("inventory", "orders", "payments")
LOG_LEVELS = ("info", "warn", "error")
WINDOW_SECONDS = 4 * 60
STEP_SECONDS = 10
MAX_RESULT_CHARACTERS = 8000
MAX_LOG_LINES = 40
MAX_LINE_CHARACTERS = 300
MAX_TRACES = 10
MAX_TRACE_STEPS = 60
MAX_SEARCH_CHARACTERS = 100
MEGABYTE = 1024 * 1024


def _rate(metric, filters=""):
    return f"sum by (service) (rate({metric}{{{filters}}}[30s]))"


def _p95(metric):
    return f"histogram_quantile(0.95, sum by (service, le) (rate({metric}[30s])))"


# name: (description, query, factor from the unit of the query to the unit in the description)
METRICS = {
    "database_connections_in_use": (
        "Database connections in use, per service", "sum by (service) (hikaricp_connections_active)", 1),
    "database_connections_limit": (
        "Most database connections a service may open", "sum by (service) (hikaricp_connections_max)", 1),
    "database_connections_waited_for": (
        "Threads waiting for a database connection, per service", "sum by (service) (hikaricp_connections_pending)", 1),
    "database_lock_waits": (
        "Database sessions waiting for a lock, per service", "sum by (service) (database_sessions_waiting_for_lock)", 1),
    "database_query_time": (
        "95th percentile of the database query time in seconds, per service", _p95("jdbc_query_seconds_bucket"), 1),
    "http_request_errors": (
        "Failed HTTP requests per second, per service",
        _rate("http_server_requests_seconds_count", 'outcome="SERVER_ERROR"'), 1),
    "http_request_rate": (
        "HTTP requests per second, per service", _rate("http_server_requests_seconds_count"), 1),
    "http_request_time": (
        "95th percentile of the HTTP response time in seconds, per service",
        _p95("http_server_requests_seconds_bucket"), 1),
    "kafka_messages_waiting": (
        "Kafka messages waiting to be read, per reading service",
        'sum by (service) (label_replace(kafka_consumergroup_lag, "service", "$1", "consumergroup", "(.*)"))', 1),
    "kafka_readers": (
        "Connections that read from Kafka, per service",
        'sum by (service) (label_replace(kafka_consumergroup_members, "service", "$1", "consumergroup", "(.*)"))', 1),
    "memory_cleaning_time": (
        "Share of the time in which a service stands still to free memory, from 0 to 1, per service",
        "sum by (service) (rate(jvm_gc_pause_seconds_sum[30s]))", 1),
    "memory_limit": (
        "Largest heap in megabytes, per service",
        'sum by (service) (jvm_memory_max_bytes{area="heap"})', 1 / MEGABYTE),
    "memory_used": (
        "Heap in use in megabytes, per service",
        'sum by (service) (jvm_memory_used_bytes{area="heap"})', 1 / MEGABYTE),
    "message_errors": (
        "Failed attempts to handle a message per second, per service",
        _rate("spring_kafka_listener_seconds_count", 'error!="none"'), 1),
    "message_rate": (
        "Attempts to handle a message per second, per service", _rate("spring_kafka_listener_seconds_count"), 1),
    "message_time": (
        "95th percentile of the time to handle a message in seconds, per service",
        _p95("spring_kafka_listener_seconds_bucket"), 1),
    "outbox_check_interval": (
        "Seconds between two checks for saved messages that have to be sent, per service",
        "sum by (service) (outbox_check_interval_seconds)", 1),
    "outbox_messages_waiting": (
        "Saved messages that were not sent to Kafka yet, per service", "sum by (service) (outbox_waiting)", 1),
    "service_up": (
        "1 when the metrics of a service can be read, else 0", 'sum by (service) (up{job="store"})', 1),
}


class BadArguments(Exception):
    pass


@dataclass(frozen=True)
class Window:
    """The minutes that every tool of one investigation can see."""

    start: float
    end: float

    @classmethod
    def ending(cls, end, seconds=WINDOW_SECONDS):
        return cls(end - seconds, end)

    def contains(self, seconds):
        return self.start <= seconds <= self.end


@dataclass(frozen=True)
class Tool:
    declaration: dict
    read: Callable


def _clock(seconds, milliseconds=False):
    text = datetime.fromtimestamp(seconds, UTC).strftime("%H:%M:%S.%f")
    return text[:-3] if milliseconds else text[:8]


def _get(http, url, params=None):
    response = http.get(url, params=params)
    response.raise_for_status()
    return response.json()


def _choice(arguments, name, allowed, required=False):
    value = arguments.get(name)
    if value is None and not required:
        return None
    if value not in allowed:
        raise BadArguments(f"{name} must be one of: {', '.join(allowed)}")
    return value


def read_metric(http, window, arguments):
    name = _choice(arguments, "name", METRICS, required=True)
    _, query, factor = METRICS[name]
    params = {"query": query, "start": window.start, "end": window.end, "step": STEP_SECONDS}
    lines = []
    for series in _get(http, f"{PROMETHEUS}/api/v1/query_range", params)["data"]["result"]:
        points = [(time, float(value) * factor) for time, value in series["values"] if value != "NaN"]
        if points:
            text = " ".join(f"{_clock(time)}={value:.4g}" for time, value in points)
            lines.append(f"{series['metric'].get('service', 'all')}: {text}")
    return "\n".join(sorted(lines)) or "No values in this time."


def search_logs(http, window, arguments):
    service = _choice(arguments, "service", SERVICES)
    level = _choice(arguments, "level", LOG_LEVELS)
    text = arguments.get("text") or ""
    if not isinstance(text, str) or len(text) > MAX_SEARCH_CHARACTERS:
        raise BadArguments(f"text must be a string of at most {MAX_SEARCH_CHARACTERS} characters")

    query = f'{{service_name=~"{service or "|".join(SERVICES)}"}}'
    if text:
        # Quoted as a JSON string, so that the text cannot end the filter and add to the query.
        query += f" |= {json.dumps(text, ensure_ascii=False)}"
    if level:
        query += f' | detected_level="{level}"'
    params = {
        "query": query,
        "start": int(window.start * 1e9),
        "end": int(window.end * 1e9),
        "limit": MAX_LOG_LINES + 1,
        "direction": "backward",
    }
    lines = []
    for stream in _get(http, f"{LOKI}/loki/api/v1/query_range", params)["data"]["result"]:
        labels = stream["stream"]
        for time, line in stream["values"]:
            line = " ".join(line.split())[:MAX_LINE_CHARACTERS]
            lines.append((int(time), f"{_clock(int(time) / 1e9, milliseconds=True)} {labels.get('service_name')} "
                                     f"{labels.get('severity_text')} {line} trace={labels.get('trace_id', 'none')}"))
    lines = [line for _, line in sorted(lines, reverse=True)]
    if len(lines) > MAX_LOG_LINES:
        lines = lines[:MAX_LOG_LINES] + ["There are older lines that are not shown."]
    return "\n".join(lines) or "No log lines found."


def find_traces(http, window, arguments):
    service = _choice(arguments, "service", SERVICES)
    failed = arguments.get("failed", False)
    longer_than = arguments.get("longer_than_ms", 0)
    if not isinstance(failed, bool):
        raise BadArguments("failed must be true or false")
    if isinstance(longer_than, bool) or not isinstance(longer_than, int | float) or not 0 <= longer_than <= 600_000:
        raise BadArguments("longer_than_ms must be a number from 0 to 600000")

    conditions = [f"duration >= {int(longer_than)}ms"]
    if service:
        conditions.append(f'resource.service.name = "{service}"')
    if failed:
        conditions.append("status = error")
    params = {
        "q": f"{{ {' && '.join(conditions)} }} | select(name, resource.service.name) with (most_recent=true)",
        "start": int(window.start),
        "end": int(window.end) + 1,
        "limit": MAX_TRACES,
    }
    lines = []
    for trace in _get(http, f"{TEMPO}/api/search", params).get("traces", []):
        # Tempo also returns steps from outside the requested time.
        steps = [step for group in trace.get("spanSets", []) for step in group["spans"]
                 if window.contains(int(step["startTimeUnixNano"]) / 1e9)]
        for step in steps:
            attributes = _attributes(step)
            lines.append(f"trace={trace['traceID']} {_clock(int(step['startTimeUnixNano']) / 1e9)} "
                         f"{attributes.get('service.name')} "
                         f"{step.get('name') or attributes.get('name', 'step')} "
                         f"{int(step['durationNanos']) / 1e6:.0f}ms")
    return "\n".join(lines) or "No traces found."


def read_trace(http, window, arguments):
    trace_id = arguments.get("trace_id")
    if not isinstance(trace_id, str) or not re.fullmatch(r"[0-9a-f]{1,32}", trace_id):
        raise BadArguments("trace_id must be a trace id from another tool")
    steps = []
    trace = _get(http, f"{TEMPO}/api/v2/traces/{trace_id}").get("trace") or {}
    for resource in trace.get("resourceSpans", []):
        service = _attributes(resource["resource"]).get("service.name")
        for scope in resource["scopeSpans"]:
            steps += [(int(step["startTimeUnixNano"]) / 1e9, service, step) for step in scope["spans"]]
    steps = sorted((step for step in steps if window.contains(step[0])), key=lambda step: step[0])
    lines = [_describe_step(*step) for step in steps[:MAX_TRACE_STEPS]]
    if len(steps) > MAX_TRACE_STEPS:
        lines.append(f"{len(steps) - MAX_TRACE_STEPS} later steps are not shown.")
    return "\n".join(lines) or "No steps in this time."


def _attributes(item):
    return {a["key"]: next(iter(a["value"].values()), "") for a in item.get("attributes", [])}


def _describe_step(start, service, step):
    attributes = _attributes(step)
    milliseconds = (int(step["endTimeUnixNano"]) - int(step["startTimeUnixNano"])) / 1e6
    text = f"{_clock(start, milliseconds=True)} {service} {step['name']} {milliseconds:.0f}ms"
    if "jdbc.query[0]" in attributes:
        text += f" [{' '.join(attributes['jdbc.query[0]'].split())[:MAX_LINE_CHARACTERS]}]"
    if step.get("status", {}).get("code") == "STATUS_CODE_ERROR":
        text += f" failed: {' '.join(step['status'].get('message', 'no message').split())[:MAX_LINE_CHARACTERS]}"
    return text


def _tool(read, description, properties, required=()):
    parameters = {"type": "object", "properties": properties, "required": list(required)}
    return Tool({"name": read.__name__, "description": description, "parameters": parameters}, read)


_SERVICE = {"type": "string", "enum": list(SERVICES), "description": "Leave out for all services"}

TOOLS = {
    tool.declaration["name"]: tool
    for tool in (
        _tool(
            read_metric,
            f"Reads one metric with a value every {STEP_SECONDS} seconds. The metrics are:\n"
            + "\n".join(f"- {name}: {description}" for name, (description, _, _) in METRICS.items()),
            {"name": {"type": "string", "enum": list(METRICS)}},
            required=["name"],
        ),
        _tool(
            search_logs,
            f"Reads log lines, newest first, at most {MAX_LOG_LINES}. Each line ends with the id of its trace.",
            {
                "service": _SERVICE,
                "level": {"type": "string", "enum": list(LOG_LEVELS), "description": "Leave out for all levels"},
                "text": {"type": "string", "description": "Only lines that contain exactly this text"},
            },
        ),
        _tool(
            find_traces,
            f"Finds steps inside traces and how long each took, newest first, for at most {MAX_TRACES} traces. "
            "One trace follows one order.",
            {
                "service": _SERVICE,
                "failed": {"type": "boolean", "description": "Only steps that failed"},
                "longer_than_ms": {"type": "number", "description": "Only steps that took at least this long"},
            },
        ),
        _tool(
            read_trace,
            f"Reads the steps of one trace in order, at most {MAX_TRACE_STEPS}.",
            {"trace_id": {"type": "string"}},
            required=["trace_id"],
        ),
    )
}


def use(http, window, name, arguments):
    """Runs one tool. Returns its text and whether it worked."""
    if name not in TOOLS:
        return "There is no such tool.", False
    try:
        text = TOOLS[name].read(http, window, arguments)
    except BadArguments as error:
        return str(error), False
    except Exception as error:
        # The model gets no details, because an address or a query in an error message is not evidence.
        return f"The tool failed: {type(error).__name__}", False
    if len(text) > MAX_RESULT_CHARACTERS:
        text = text[:MAX_RESULT_CHARACTERS].rsplit("\n", 1)[0] + "\nThe rest is not shown."
    return text, True
