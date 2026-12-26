"""Decides from the metrics whether orders move through the store normally again."""

import time

from investigator.tools import PROMETHEUS

MAX_SECONDS = 90
SECONDS_BETWEEN_CHECKS = 5
# One good reading can be a gap between two bad ones.
GOOD_CHECKS_NEEDED = 2

ORDERS_ARRIVING = 'sum(rate(http_server_requests_seconds_count{service="orders",method="POST",outcome="SUCCESS"}[20s]))'
ORDERS_FINISHING = 'sum(rate(spring_kafka_listener_seconds_count{service="orders",error="none"}[20s]))'
MESSAGES_WAITING = "sum(kafka_consumergroup_lag)"
# The highest value, because the messages can leave in bursts with long pauses.
MESSAGES_NOT_SENT = "sum(max_over_time(outbox_waiting[20s]))"
MEMORY_CLEANING = "max(sum by (service) (rate(jvm_gc_pause_seconds_sum[20s])))"
MESSAGE_ERRORS = 'sum(rate(spring_kafka_listener_seconds_count{error!="none"}[20s]))'
MESSAGE_TIME = "histogram_quantile(0.95, sum by (le) (rate(spring_kafka_listener_seconds_bucket[20s])))"

MAX_WAITING = 5
MAX_MESSAGE_SECONDS = 1
MAX_CLEANING_SHARE = 0.2


def problems(http):
    """What is wrong now, or None when no orders arrive or the metrics cannot be read."""
    try:
        if not _value(http, ORDERS_ARRIVING):
            return None
        found = []
        if not _value(http, ORDERS_FINISHING):
            found.append("no orders are being finished")
        waiting = _value(http, MESSAGES_WAITING)
        if waiting > MAX_WAITING:
            found.append(f"{waiting:.0f} Kafka messages are waiting")
        not_sent = _value(http, MESSAGES_NOT_SENT)
        if not_sent > MAX_WAITING:
            found.append(f"{not_sent:.0f} messages were not sent")
        if _value(http, MEMORY_CLEANING) > MAX_CLEANING_SHARE:
            found.append("a service stands still to free memory")
        if _value(http, MESSAGE_ERRORS):
            found.append("services fail to handle messages")
        if _value(http, MESSAGE_TIME) > MAX_MESSAGE_SECONDS:
            found.append("services handle messages slowly")
        return found
    except Exception as error:
        print(f"Could not read the metrics: {type(error).__name__}")
        return None


def _value(http, query):
    response = http.get(f"{PROMETHEUS}/api/v1/query", params={"query": query})
    response.raise_for_status()
    result = response.json()["data"]["result"]
    value = float(result[0]["value"][1]) if result else 0
    return 0 if value != value else value


def wait_for_recovery(http, clock=time.monotonic, sleep=time.sleep):
    started = clock()
    good_checks = 0
    while True:
        found = problems(http)
        good_checks = good_checks + 1 if found == [] else 0
        seconds = round(clock() - started)
        if good_checks == GOOD_CHECKS_NEEDED:
            return {"status": "recovered", "seconds": seconds, "problems": []}
        if seconds >= MAX_SECONDS:
            return {"status": "unknown" if found is None else "not-recovered", "seconds": seconds, "problems": found or []}
        sleep(SECONDS_BETWEEN_CHECKS)
