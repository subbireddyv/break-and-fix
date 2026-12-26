import pytest

from investigator import recovery

HEALTHY = {"http_server_requests": 1, 'service="orders",error="none"': 1, "lag": 0, "error!=": 0, "histogram": 0.02}


def test_recovers_after_two_good_checks(network, clock):
    network.metric_values = HEALTHY

    result = recovery.wait_for_recovery(network.client(), clock, clock.sleep)

    assert result == {"status": "recovered", "seconds": 5, "problems": []}


@pytest.mark.parametrize("change, problem", [
    ({"lag": 40}, "40 Kafka messages are waiting"),
    ({"outbox_waiting": 30}, "30 messages were not sent"),
    ({"jvm_gc_pause": 0.8}, "a service stands still to free memory"),
    ({"error!=": 1}, "services fail to handle messages"),
    ({"histogram": 3}, "services handle messages slowly"),
    ({'service="orders",error="none"': 0}, "no orders are being finished"),
])
def test_says_so_when_the_store_does_not_recover(network, clock, change, problem):
    network.metric_values = HEALTHY | change

    result = recovery.wait_for_recovery(network.client(), clock, clock.sleep)

    assert result == {"status": "not-recovered", "seconds": 90, "problems": [problem]}


def test_does_not_claim_recovery_without_orders(network, clock):
    assert recovery.wait_for_recovery(network.client(), clock, clock.sleep)["status"] == "unknown"
