"""A small, steady flow of orders, so that the charts have something to show."""

import itertools
import json
import time
import uuid

from controls import store

SECONDS_BETWEEN_ORDERS = 1
RUN_SECONDS = 60 * 60
STUCK_AFTER_SECONDS = 10
PRODUCTS = ("keyboard", "mouse", "monitor")


class OrderFlow:
    def __init__(self, state):
        self._state = state
        self._normal_since = None
        self._last_order_accepted = False

    def start(self):
        self._state.set("orders_until", time.time() + RUN_SECONDS)

    def stop(self):
        self._state.set("orders_until", None)

    def running(self):
        until = self._state.get("orders_until")
        return until is not None and time.time() < until

    def normal_seconds(self):
        """How long orders have been flowing without a failure and without stuck orders."""
        since = self._normal_since
        return 0 if since is None else time.time() - since

    def check(self):
        normal = (
            self.running()
            and self._last_order_accepted
            and self._state.get("failure") is None
            and self._stuck_orders() == 0
        )
        if not normal:
            self._normal_since = None
        elif self._normal_since is None:
            self._normal_since = time.time()

    def run(self):
        for number in itertools.count():
            time.sleep(SECONDS_BETWEEN_ORDERS)
            if not self.running():
                self._last_order_accepted = False
                continue
            try:
                self._place(number)
                self._last_order_accepted = True
            except OSError as error:
                self._last_order_accepted = False
                print(f"Could not place an order: {error}")

    def _place(self, number):
        order = {
            "sku": PRODUCTS[number % len(PRODUCTS)],
            "quantity": 1,
            "paymentMethod": "test-card-declined" if number % 10 == 0 else "test-card",
        }
        key = f"{self._state.get('order_key_prefix')}-{uuid.uuid4()}"
        store.http("POST", "http://orders:8081/orders", json.dumps(order).encode(), {"Idempotency-Key": key})

    def _stuck_orders(self):
        with store.connect("orders") as database:
            return database.execute(
                """
                SELECT count(*) FROM orders.orders
                WHERE starts_with(idempotency_key, %s) AND status = 'PENDING'
                  AND created_at < now() - make_interval(secs => %s)
                """,
                (self._state.get("order_key_prefix"), STUCK_AFTER_SECONDS),
            ).fetchone()[0]
