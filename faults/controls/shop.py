"""The orders of a visitor, and where every order of the last minutes is. Only reads the store and places normal orders."""

import json
import time
import uuid

from controls import store
from controls.orders import PRODUCTS

MAX_ORDERS = 10
MAX_ORDERS_MINUTES = 10
# A normal order needs less than a second, so its steps are watched closely for this long.
SECONDS_TO_WATCH = 1.5
SECONDS_BETWEEN_LOOKS = 0.03
# An order that is only passing through does not wait.
WAITING_AFTER_SECONDS = 2
LATEST = 8

RECENT = """
    SELECT id::text, sku, status, extract(epoch FROM created_at)::float8, payment_method FROM orders.orders
    WHERE starts_with(idempotency_key, %s) AND created_at > now() - interval '20 minutes'
    ORDER BY created_at DESC
"""


def buy(state, sku):
    """Places one order. Returns None when there were too many. The key makes the cleanup treat it like the order flow."""
    if sku not in PRODUCTS:
        raise ValueError("There is no such product.")
    prefix = f"{state.get('order_key_prefix')}-visitor-"
    with store.connect("orders") as orders:
        [count] = orders.execute(
            "SELECT count(*) FROM orders.orders WHERE starts_with(idempotency_key, %s) AND created_at > now() - make_interval(mins => %s)",
            (prefix, MAX_ORDERS_MINUTES),
        ).fetchone()
    if count >= MAX_ORDERS:
        return None
    body = json.dumps({"sku": sku, "quantity": 1, "paymentMethod": "test-card"}).encode()
    placed = json.loads(store.http("POST", "http://orders:8081/orders", body, {"Idempotency-Key": f"{prefix}{uuid.uuid4()}"}))
    return _watch(placed["id"])


def _watch(order_id):
    """Notes how many seconds after the order each step was first seen."""
    seen = {}
    with store.connect("orders", autocommit=True) as orders, store.connect("inventory", autocommit=True) as inventory, \
            store.connect("payments", autocommit=True) as payments:
        placed_at, sku = orders.execute(
            "SELECT extract(epoch FROM created_at)::float8, sku FROM orders.orders WHERE id = %s", (order_id,)).fetchone()
        while "finished" not in seen and time.time() < placed_at + SECONDS_TO_WATCH:
            looks = (
                ("reserved", inventory, "SELECT 1 FROM inventory.reservations WHERE order_id = %s"),
                ("paid", payments, "SELECT 1 FROM payments.payments WHERE order_id = %s"),
                ("finished", orders, "SELECT 1 FROM orders.orders WHERE id = %s AND status <> 'PENDING'"),
            )
            for name, database, query in looks:
                if name not in seen and database.execute(query, (order_id,)).fetchone():
                    seen[name] = round(time.time() - placed_at, 2)
            time.sleep(SECONDS_BETWEEN_LOOKS)
    return {"id": order_id, "sku": sku, "placed_at": placed_at, "seen": seen}


def follow(state, since):
    """Picks an order of the order flow that waits now, for a visitor who did not buy anything."""
    for order in _recent(state)[0]:
        if order["status"] == "PENDING" and order["placed_at"] > since and order["age"] > WAITING_AFTER_SECONDS and order["card_works"]:
            return {"id": order["id"], "sku": order["sku"], "placed_at": order["placed_at"], "seen": {}}
    return None


def show(state, order_id):
    orders, waiting = _recent(state)
    chosen = next((order for order in orders if order["id"] == order_id), None)
    if chosen:
        chosen = {**chosen, "ahead": sum(
            1 for other in orders if other["stop"] == chosen["stop"] and other["placed_at"] < chosen["placed_at"])}
    hidden = ("card_works", "age")
    return {
        "waiting": waiting,
        "latest": [{name: value for name, value in order.items() if name not in hidden} for order in orders[:LATEST]],
        "chosen": chosen and {name: value for name, value in chosen.items() if name not in hidden},
    }


def _recent(state):
    with store.connect("orders") as database:
        rows = database.execute(RECENT, (state.get("order_key_prefix"),)).fetchall()
    pending = [order_id for order_id, _, status, _, _ in rows if status == "PENDING"]
    reservations = _statuses("inventory", "inventory.reservations", pending)
    payments = _statuses("payments", "payments.payments", pending)
    now = time.time()
    orders = [
        {"id": order_id, "sku": sku, "status": status, "placed_at": placed_at, "age": now - placed_at,
         "card_works": method == "test-card", "stop": stop(status, reservations.get(order_id), payments.get(order_id))}
        for order_id, sku, status, placed_at, method in rows
    ]
    waiting = {name: 0 for name in store.SERVICES}
    for order in orders:
        if order["stop"] in waiting and order["age"] > WAITING_AFTER_SECONDS:
            waiting[order["stop"]] += 1
    return orders, waiting


def _statuses(service, table, order_ids):
    if not order_ids:
        return {}
    with store.connect(service) as database:
        rows = database.execute(f"SELECT order_id::text, status FROM {table} WHERE order_id = ANY(%s::uuid[])", (order_ids,))
        return dict(rows.fetchall())


def stop(order, reservation, payment):
    """The service that has to act next, or how the order ended."""
    if order != "PENDING":
        return order.lower()
    if reservation is None:
        return "inventory"
    if reservation == "RESERVED" and payment is None:
        return "payments"
    # A declined payment goes back to inventory, which puts the stock back.
    if reservation == "RESERVED" and payment == "DECLINED":
        return "inventory"
    return "orders"
