import pytest

from investigator.evidence import Result, is_real

METRIC = Result("read_metric", (
    "inventory: 10:00:00=0.01 10:00:10=2.93 10:00:20=3.145\n"
    "orders: 10:00:00=0.02 10:00:10=0.03 10:00:20=0.04"
))
LOG = Result("search_logs", "10:00:00.123 inventory INFO Reserved 1 x mouse for order 7 trace=abc")


def check(quote, result=METRIC, result_id="r1"):
    return is_real({"result_id": result_id, "quote": quote}, {"r1": result})


@pytest.mark.parametrize("quote", [
    "inventory: 10:00:00=0.01 10:00:10=2.93 10:00:20=3.145",
    "inventory: 10:00:20=3.145",
    "inventory: 10:00:00=0.01 10:00:20=3.145",
    "inventory: 10:00:00=0.01 ... 10:00:20=3.145",
    "10:00:10=2.93 10:00:20=3.145",
])
def test_metric_values_may_be_left_out(quote):
    assert check(quote)


@pytest.mark.parametrize("quote", [
    "inventory: 10:00:00=0.01 10:00:20=3.146",
    "inventory: 10:00:00=0.01 10:00:10=3.145",
    "inventory: 10:00:10=2.93 10:00:20=3.1",
    "inventory: 10:00:20=3.1",
    "orders: 10:00:00=0.02 10:00:20=3.145",
    "orders: 10:00:20=3.145",
    "payments: 10:00:20=3.145",
    "inventory 10:00:00=0.01 10:00:20=3.145",
    "10:00:00=0.01 10:00:20=3.145",
    "inventory: 10:00:00=0.01 rose to 10:00:20=3.145",
    "inventory: 10:00:20=3.145 orders: 10:00:20=0.04",
    "inventory: ... ...",
    "inventory:",
])
def test_changed_values_and_wrong_services_are_not_evidence(quote):
    assert not check(quote)


def test_other_results_must_still_match_exactly():
    assert check("Reserved 1 x mouse for order 7", LOG)
    assert not check("Reserved ... for order 7", LOG)
    assert not check("Reserved 2 x mouse for order 7", LOG)


def test_a_log_line_that_looks_like_a_metric_gets_no_exception():
    log = Result("search_logs", "inventory: 10:00:00=1 10:00:10=2 10:00:20=3")
    assert not check("inventory: 10:00:00=1 10:00:20=3", log)


def test_the_named_result_must_exist():
    assert not check("inventory: 10:00:20=3.145", result_id="r2")
