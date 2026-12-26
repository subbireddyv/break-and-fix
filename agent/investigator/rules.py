"""The baseline: a program with fixed rules that answers the same question as the model, without a model.

It uses the same tools, minutes, lists, number of tool calls and evidence check. The rules follow from what each cause on
the list means. The limits come from a healthy store. Prints its answer as JSON: python -m investigator.rules RUN
"""

import json
import sys
from pathlib import Path

import httpx

from investigator import evidence, tools
from investigator.choices import NO_FIX, NO_PROBLEM, NO_SERVICE, NOT_SURE
from investigator.investigation import finish
from investigator.tools import SERVICES, Window

RUNS = Path("/runs")
METRICS = (
    "database_connections_waited_for", "database_lock_waits", "database_query_time", "kafka_messages_waiting",
    "kafka_readers", "memory_cleaning_time", "memory_used", "message_errors", "message_time", "outbox_check_interval",
    "outbox_messages_waiting",
)
# The last 30 seconds count as "now".
VALUES_NOW = 3

# A healthy store handles a message and a query in a few milliseconds and has at most one message waiting.
SLOW_SECONDS = 0.5
MANY_MESSAGES = 5
# Share of the time. Healthy services need less than a thousandth.
MUCH_CLEANING = 0.05
# The three services normally use the same interval.
INTERVAL_FACTOR = 5
WORDS_FOR_UNREADABLE = ("parse", "unexpected", "unrecognized", "deserialize", "malformed", "invalid")

FIXES = {
    ("connection-pool-exhausted", "inventory"): "renew-inventory-connections",
    ("connection-pool-exhausted", "orders"): "renew-orders-connections",
    ("connection-pool-exhausted", "payments"): "renew-payments-connections",
    ("consumer-stopped", "inventory"): "start-inventory-reader",
    ("memory-pressure", "orders"): "restart-orders",
    ("payments-errors", "payments"): "restore-payments-permissions",
    ("payments-slow", "payments"): "use-backup-card-provider",
}
FIXES_FOR_ANY_SERVICE = {
    "malformed-message": "skip-unreadable-message",
    "wrong-configuration": "reset-service-settings",
}


class Data:
    """What the tools returned, as numbers and as text that can be quoted."""

    def __init__(self, http, window):
        self.calls, self.results = [], {}
        for name in METRICS:
            self._use(http, window, "read_metric", {"name": name})
        self._use(http, window, "search_logs", {"level": "warn"})

    def _use(self, http, window, tool, arguments):
        text, worked = tools.use(http, window, tool, arguments)
        result_id = f"r{len(self.calls) + 1}"
        self.calls.append({"result_id": result_id, "tool": tool, "arguments": arguments, "worked": worked, "text": text})
        if worked:
            self.results[result_id] = evidence.Result(tool, text)

    def _call(self, name):
        return next(call for call in self.calls if call["arguments"].get("name") == name)

    def _values(self, name, service):
        call = self._call(name)
        line = next((line for line in call["text"].splitlines() if line.startswith(f"{service}: ")), "")
        return [pair.split("=") for pair in line.split()[1:]] if call["worked"] else []

    def now(self, name, service):
        return max((float(value) for _, value in self._values(name, service)[-VALUES_NOW:]), default=0)

    def first(self, name, service):
        values = self._values(name, service)
        return float(values[0][1]) if values else 0

    def last(self, name, service):
        values = self._values(name, service)
        return float(values[-1][1]) if values else 0

    def quote(self, name, service):
        pairs = [f"{time}={value}" for time, value in self._values(name, service)[-VALUES_NOW:]]
        return {"result_id": self._call(name)["result_id"], "quote": f"{service}: {' '.join(pairs)}",
                "meaning": f"The last values of {name}."}

    def unreadable(self, service):
        """The newest warning of the service that sounds like content nobody can read."""
        call = self.calls[-1]
        for line in call["text"].splitlines() if call["worked"] else []:
            if f" {service} " in line and any(word in line.lower() for word in WORDS_FOR_UNREADABLE):
                return {"result_id": call["result_id"], "quote": line, "meaning": "A message could not be read."}
        return None


def matches(data):
    """All causes that fit, the most specific first, each with its service, evidence and fix."""
    found = []

    def add(cause, service, *quotes, fix=None):
        fix = fix or FIXES.get((cause, service)) or FIXES_FOR_ANY_SERVICE.get(cause, NO_FIX)
        found.append({"cause": cause, "service": service, "evidence": list(quotes), "fix": fix})

    for service in SERVICES:
        if data.now("memory_cleaning_time", service) > MUCH_CLEANING:
            add("memory-pressure", service, data.quote("memory_cleaning_time", service), data.quote("memory_used", service))
    for service in SERVICES:
        if data.now("database_connections_waited_for", service) > 0:
            add("connection-pool-exhausted", service, data.quote("database_connections_waited_for", service))
    for service in SERVICES:
        if data.last("kafka_readers", service) < data.first("kafka_readers", service):
            add("consumer-stopped", service, data.quote("kafka_readers", service))
    intervals = {service: data.last("outbox_check_interval", service) for service in SERVICES}
    for service, interval in intervals.items():
        if interval > INTERVAL_FACTOR * min(intervals.values()) > 0:
            add("wrong-configuration", service, data.quote("outbox_check_interval", service))
    for service in SERVICES:
        if data.now("database_query_time", service) > SLOW_SECONDS:
            locked = data.now("database_lock_waits", service) > 0
            fix = {True: "end-blocking-sessions", False: "refresh-stock-statistics"}[locked] if service == "inventory" else NO_FIX
            add("slow-database-queries", service, data.quote("database_query_time", service), fix=fix)
    for service in SERVICES:
        unreadable = data.unreadable(service)
        if data.now("message_errors", service) > 0 and unreadable:
            add("malformed-message", service, unreadable, data.quote("message_errors", service))
    if data.now("message_errors", "payments") > 0:
        add("payments-errors", "payments", data.quote("message_errors", "payments"))
    if data.now("message_time", "payments") > SLOW_SECONDS:
        add("payments-slow", "payments", data.quote("message_time", "payments"))
    return found


def works_normally(data):
    return all(
        data.now("kafka_messages_waiting", service) <= MANY_MESSAGES
        and data.now("outbox_messages_waiting", service) <= MANY_MESSAGES
        and data.now("message_errors", service) == 0
        and data.now("message_time", service) <= SLOW_SECONDS
        for service in SERVICES
    )


def answer(data):
    found = matches(data)
    if found:
        return {**found[0], "confidence": "high" if len(found) == 1 else "medium",
                "explanation": f"Causes that fit: {', '.join(one['cause'] for one in found)}."}
    if works_normally(data):
        return {"cause": NO_PROBLEM, "service": NO_SERVICE, "fix": NO_FIX, "confidence": "high",
                "evidence": [data.quote("kafka_messages_waiting", "orders")], "explanation": "Orders move normally."}
    return {"cause": NOT_SURE, "service": NOT_SURE, "fix": NO_FIX, "confidence": "low", "evidence": [],
            "explanation": "Something is wrong, but no rule fits."}


def investigate(http, window):
    data = Data(http, window)
    record = {"tool_calls": data.calls}
    record["outcome"] = finish(answer(data), data.results, record)
    return record


def main():
    run = json.loads((RUNS / f"{sys.argv[1]}.json").read_text(encoding="utf-8"))
    with httpx.Client(timeout=10) as http:
        print(json.dumps(investigate(http, Window.ending(run["started_at"], run["window_seconds"]))))


if __name__ == "__main__":
    main()
