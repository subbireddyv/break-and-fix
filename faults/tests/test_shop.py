import json

import pytest

from controls import shop
from controls.state import State


@pytest.fixture
def state(tmp_path):
    return State(str(tmp_path / "state.json"))


@pytest.mark.parametrize("order, reservation, payment, expected", [
    ("PENDING", None, None, "inventory"),
    ("PENDING", "RESERVED", None, "payments"),
    ("PENDING", "RESERVED", "APPROVED", "orders"),
    ("PENDING", "RESERVED", "DECLINED", "inventory"),
    ("PENDING", "RELEASED", "DECLINED", "orders"),
    ("PENDING", "REJECTED", None, "orders"),
    ("CONFIRMED", "RESERVED", "APPROVED", "confirmed"),
    ("REJECTED", "RELEASED", "DECLINED", "rejected"),
])
def test_an_order_is_where_the_next_service_has_to_act(order, reservation, payment, expected):
    assert shop.stop(order, reservation, payment) == expected


def test_only_the_products_of_the_shop_can_be_bought(state):
    with pytest.raises(ValueError):
        shop.buy(state, "keyboard'; DROP TABLE orders; --")


class Database:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def execute(self, *_):
        return self

    def fetchone(self):
        return self.rows[0]

    def fetchall(self):
        return self.rows


def test_a_visitor_can_place_only_a_few_orders(state, monkeypatch):
    placed = []
    monkeypatch.setattr(shop.store, "http", lambda *arguments: placed.append(arguments) or json.dumps({"id": "1"}))
    monkeypatch.setattr(shop, "_watch", lambda order_id: order_id)

    monkeypatch.setattr(shop.store, "connect", lambda *_, **__: Database([(shop.MAX_ORDERS - 1,)]))
    assert shop.buy(state, "mouse") == "1"
    monkeypatch.setattr(shop.store, "connect", lambda *_, **__: Database([(shop.MAX_ORDERS,)]))
    assert shop.buy(state, "mouse") is None

    [(_, _, body, headers)] = placed
    assert json.loads(body) == {"sku": "mouse", "quantity": 1, "paymentMethod": "test-card"}
    # The cleanup deletes orders with this prefix.
    assert headers["Idempotency-Key"].startswith(state.get("order_key_prefix"))


@pytest.fixture
def three_waiting_orders(monkeypatch):
    now = shop.time.time()
    tables = {
        "orders": [("c", "mouse", "PENDING", now - 5, "test-card"), ("b", "monitor", "PENDING", now - 20, "test-card-declined"),
                   ("a", "keyboard", "PENDING", now - 30, "test-card"), ("z", "mouse", "CONFIRMED", now - 60, "test-card")],
        "inventory": [("a", "RESERVED"), ("b", "RESERVED"), ("c", "RESERVED")],
        "payments": [],
    }
    monkeypatch.setattr(shop.store, "connect", lambda service, **_: Database(tables[service]))
    return now


def test_shows_where_orders_wait_and_how_many_are_ahead(state, three_waiting_orders):
    shown = shop.show(state, "c")
    assert shown["waiting"] == {"orders": 0, "inventory": 0, "payments": 3}
    assert (shown["chosen"]["stop"], shown["chosen"]["ahead"]) == ("payments", 2)
    assert [order["status"] for order in shown["latest"]] == ["PENDING", "PENDING", "PENDING", "CONFIRMED"]


def test_follows_a_waiting_order_that_can_still_be_confirmed(state, three_waiting_orders):
    assert shop.follow(state, three_waiting_orders - 100)["id"] == "c"
    assert shop.follow(state, three_waiting_orders - 1) is None
