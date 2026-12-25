"""Deletes old orders made by the order flow and returns their stock."""

import re

from controls import store

KEEP_SECONDS = 15 * 60
SERVICES = ("orders", "inventory", "payments")
KAFKA_METRICS = "http://kafka-exporter:9308/metrics"

# What the three services hold for a finished order: order status, reservation status, payment status.
FINISHED = {
    ("CONFIRMED", "RESERVED", "APPROVED"),
    ("REJECTED", "RELEASED", "DECLINED"),
    ("REJECTED", "REJECTED", None),
}


def delete_finished_orders(state, older_than_seconds=KEEP_SECONDS):
    """The caller must make sure that no failure is active or can start meanwhile."""
    # Orders whose deletion was interrupted by a crash come first.
    _delete(state.get("orders_being_deleted") or [])
    order_ids = _finished_orders(state.get("order_key_prefix"), older_than_seconds)
    # Kafka is checked last, so a message that was still in an outbox before is counted here.
    if not order_ids or not _kafka_is_empty():
        order_ids = []
    state.set("orders_being_deleted", order_ids)
    _delete(order_ids)
    state.set("orders_being_deleted", [])
    return len(order_ids)


def _finished_orders(key_prefix, older_than_seconds):
    with store.connect("orders") as database:
        orders = dict(
            database.execute(
                """
                SELECT id, status FROM orders.orders
                WHERE starts_with(idempotency_key, %s) AND status <> 'PENDING'
                  AND created_at < now() - make_interval(secs => %s)
                """,
                (key_prefix, older_than_seconds),
            ).fetchall()
        )
    ids = list(orders)
    reservations = _statuses("inventory", "inventory.reservations", ids)
    payments = _statuses("payments", "payments.payments", ids)
    waiting = _orders_in_an_outbox()
    return [
        str(order_id)
        for order_id, status in orders.items()
        if (status, reservations.get(order_id), payments.get(order_id)) in FINISHED
        and str(order_id) not in waiting
    ]


def _statuses(service, table, order_ids):
    with store.connect(service) as database:
        rows = database.execute(f"SELECT order_id, status FROM {table} WHERE order_id = ANY(%s)", (order_ids,))
        return dict(rows.fetchall())


def _orders_in_an_outbox():
    waiting = set()
    for service in SERVICES:
        with store.connect(service) as database:
            waiting.update(key for (key,) in database.execute(f"SELECT message_key FROM {service}.outbox"))
    return waiting


def _kafka_is_empty():
    lags = re.findall(
        r'^kafka_consumergroup_lag\{consumergroup="(\w+)".*\} (\S+)$', store.http("GET", KAFKA_METRICS), re.MULTILINE
    )
    groups = {group for group, _ in lags}
    return groups.issuperset(SERVICES) and all(float(lag) == 0 for _, lag in lags)


def _delete(order_ids):
    """Safe to repeat: stock is returned only together with deleting its reservation."""
    if not order_ids:
        return
    with store.connect("payments") as database:
        database.execute("DELETE FROM payments.payments WHERE order_id = ANY(%s::uuid[])", (order_ids,))
    with store.connect("inventory") as database:
        database.execute(
            """
            WITH deleted AS (
                DELETE FROM inventory.reservations WHERE order_id = ANY(%s::uuid[]) RETURNING sku, quantity, status
            ), returned AS (
                SELECT sku, sum(quantity) AS quantity FROM deleted WHERE status = 'RESERVED' GROUP BY sku
            )
            UPDATE inventory.stock SET available = available + returned.quantity
            FROM returned WHERE stock.sku = returned.sku
            """,
            (order_ids,),
        )
    with store.connect("orders") as database:
        database.execute("DELETE FROM orders.orders WHERE id = ANY(%s::uuid[])", (order_ids,))
