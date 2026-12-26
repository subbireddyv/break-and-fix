import re

import httpx
import pytest

from investigator import rules
from investigator.choices import CAUSES
from investigator.investigation import MAX_TOOL_CALLS
from investigator.tools import SERVICES, Window

WINDOW = Window(1_000_000_000, 1_000_000_240)
# Taken from saved runs on a healthy store.
HEALTHY = {
    "database_connections_waited_for": 0, "database_lock_waits": 0, "database_query_time": 0.002,
    "kafka_messages_waiting": 0, "kafka_readers": 2, "memory_cleaning_time": 0.0001, "memory_used": 50,
    "message_errors": 0, "message_time": 0.005, "outbox_check_interval": 0.2, "outbox_messages_waiting": 1,
}


def investigate(monkeypatch, changes, warnings=""):
    """`changes` holds the last value of a metric for a service. Every value before it is healthy."""
    def use(http, window, tool, arguments):
        if tool == "search_logs":
            return warnings or "No log lines found.", True
        name = arguments["name"]
        lines = [f"{service}: 10:00:00={HEALTHY[name]} 10:00:10={HEALTHY[name]} "
                 f"10:00:20={changes.get((name, service), HEALTHY[name])}" for service in SERVICES]
        return "\n".join(lines), True

    monkeypatch.setattr(rules.tools, "use", use)
    return rules.investigate(None, WINDOW)


@pytest.mark.parametrize("changes, warnings, cause, service, fix", [
    ({}, "", "no-problem", "none", "none"),
    ({("database_connections_waited_for", "orders"): 3}, "", "connection-pool-exhausted", "orders", "renew-orders-connections"),
    ({("kafka_readers", "inventory"): 1}, "", "consumer-stopped", "inventory", "start-inventory-reader"),
    ({("memory_cleaning_time", "payments"): 0.4}, "", "memory-pressure", "payments", "none"),
    ({("outbox_check_interval", "orders"): 60}, "", "wrong-configuration", "orders", "reset-service-settings"),
    ({("database_query_time", "inventory"): 3, ("database_lock_waits", "inventory"): 1}, "",
     "slow-database-queries", "inventory", "end-blocking-sessions"),
    ({("database_query_time", "inventory"): 3}, "", "slow-database-queries", "inventory", "refresh-stock-statistics"),
    ({("message_errors", "inventory"): 1}, "10:00:20.000 inventory WARN Attempt 9 failed: Unexpected character trace=a",
     "malformed-message", "inventory", "skip-unreadable-message"),
    ({("message_errors", "payments"): 1}, "10:00:20.000 payments WARN Attempt 9 failed: permission denied trace=a",
     "payments-errors", "payments", "restore-payments-permissions"),
    ({("message_time", "payments"): 2}, "", "payments-slow", "payments", "use-backup-card-provider"),
    ({("message_errors", "orders"): 1}, "", "not-sure", "not-sure", "none"),
    ({("kafka_messages_waiting", "orders"): 50}, "", "not-sure", "not-sure", "none"),
])
def test_each_rule(monkeypatch, changes, warnings, cause, service, fix):
    record = investigate(monkeypatch, changes, warnings)

    answer = record["answer"]
    assert (answer["cause"], answer["service"], answer["fix"]) == (cause, service, fix)
    assert record["removed_evidence"] == 0


def test_is_less_sure_when_several_causes_fit(monkeypatch):
    record = investigate(monkeypatch, {("message_errors", "payments"): 1, ("message_time", "payments"): 2})

    assert (record["answer"]["cause"], record["answer"]["confidence"]) == ("payments-errors", "medium")


def test_has_the_same_limits_as_the_model(monkeypatch):
    assert len(investigate(monkeypatch, {})["tool_calls"]) <= MAX_TOOL_CALLS
    assert {cause for cause, _ in rules.FIXES} | set(rules.FIXES_FOR_ANY_SERVICE) <= set(CAUSES)


def test_never_asks_the_model():
    hosts = set()

    def answer(request):
        hosts.add(request.url.host)
        return httpx.Response(200, json={"data": {"result": []}})

    rules.investigate(httpx.Client(transport=httpx.MockTransport(answer)), WINDOW)
    assert hosts <= {"prometheus", "loki"}


def test_rules_use_no_limit_that_a_healthy_store_reaches():
    assert HEALTHY["database_query_time"] * 50 < rules.SLOW_SECONDS
    assert not re.search("|".join(rules.WORDS_FOR_UNREADABLE), "permission denied for table payments")
