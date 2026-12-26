"""The failures. Undoing one is safe at any time, also when it was never started.

Each one can also tell whether its cause is still there. So the evaluation can see that a fix removed it.
"""

import json
import threading
import uuid

import psycopg

from controls import store

LISTENER = "http://inventory:9000/actuator/listeners/order-placed"


class SlowQuery:
    """Another job locks the stock table again and again, so inventory waits for each update of the stock."""

    HOLD_SECONDS = 3

    def __init__(self):
        self._stop = threading.Event()
        self._thread = None

    def start(self, seconds):
        self._stop.clear()
        self._thread = threading.Thread(target=self._keep_locking, daemon=True)
        self._thread.start()

    def undo(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None

    def is_present(self):
        return self._thread is not None and self._thread.is_alive()

    def _keep_locking(self):
        while not self._stop.is_set():
            try:
                # PostgreSQL drops the lock when this connection ends, so a crash cannot leave it behind.
                with store.connect("inventory", options="-c idle_in_transaction_session_timeout=10s") as database:
                    while not self._stop.is_set():
                        with database.transaction():
                            # SHARE mode lets others read the stock but not change it.
                            database.execute("LOCK TABLE inventory.stock IN SHARE MODE")
                            self._stop.wait(self.HOLD_SECONDS)
            except psycopg.errors.AdminShutdown:
                # Someone ended this session on purpose, which is the right fix, so the lock stays away.
                return
            except Exception as error:
                print(f"Lost the stock lock: {error}")
                self._stop.wait(1)


class PaymentErrors:
    """The payments login may no longer save payments, so every charge fails."""

    def start(self, seconds):
        self._execute("REVOKE INSERT ON payments.payments FROM payments")

    def undo(self):
        self._execute("GRANT INSERT ON payments.payments TO payments")

    def is_present(self):
        with store.connect("payments") as database:
            query = "SELECT NOT has_table_privilege('payments', 'payments.payments', 'INSERT')"
            return database.execute(query).fetchone()[0]

    @staticmethod
    def _execute(statement):
        with store.connect("payments") as database:
            database.execute(statement)


class ConsumerStopped:
    """Inventory stops reading new orders from Kafka while the rest of the service keeps running."""

    def start(self, seconds):
        # Inventory starts reading again by itself after this time, even if this program is gone.
        store.http("DELETE", f"{LISTENER}?seconds={seconds}")

    def undo(self):
        store.http("POST", LISTENER)

    def is_present(self):
        return json.loads(store.http("GET", LISTENER)) is False


class PoolExhausted:
    """Long queries use all database connections of inventory, so nothing is left for its orders."""

    def start(self, seconds):
        _switch("POST", "inventory", "reports", seconds=seconds)

    def undo(self):
        _switch("DELETE", "inventory", "reports")

    def is_present(self):
        return _switch("GET", "inventory", "reports") > 0


class BadMessage:
    """A message to orders is cut off in the middle. Orders cannot read it and does not get to the ones behind it."""

    def start(self, seconds):
        order_id = str(uuid.uuid4())
        with store.connect("payments") as database:
            database.execute(
                "INSERT INTO payments.outbox (topic, message_key, payload) VALUES ('payment-approved', %s, %s)",
                (order_id, json.dumps({"orderId": order_id})[:-10]),
            )

    def undo(self):
        with store.connect("payments") as database:
            database.execute("DELETE FROM payments.outbox WHERE payload NOT LIKE '%}'")
        # Orders also skips a message that arrives in the next seconds, in case it is still on its way.
        _switch("POST", "orders", "unreadable")

    def is_present(self):
        return _switch("GET", "orders", "unreadable") != {}


class PaymentsSlow:
    """The simulated card provider takes seconds to answer, so payments handles one order after the other slowly."""

    def start(self, seconds):
        _switch("POST", "payments", "card-provider", answerMillis=3000, seconds=seconds)

    def undo(self):
        _switch("DELETE", "payments", "card-provider")

    def is_present(self):
        state = _switch("GET", "payments", "card-provider")
        return state["slow"] and not state["backup"]


class WrongSetting:
    """Payments looks for messages to send every 200 seconds. Somebody meant 200 milliseconds."""

    def start(self, seconds):
        _switch("POST", "payments", "settings", outboxCheckMillis=200_000, seconds=seconds)

    def undo(self):
        _switch("DELETE", "payments", "settings")

    def is_present(self):
        return _switch("GET", "payments", "settings")["changed"]


class MemoryPressure:
    """The heap of orders is almost full, so the service stands still again and again to free memory."""

    def start(self, seconds):
        _switch("POST", "orders", "memory", seconds=seconds)

    def undo(self):
        _switch("DELETE", "orders", "memory")

    def is_present(self):
        return _switch("GET", "orders", "memory")


def _switch(method, service, name, **values):
    """Every switch of a service ends by itself after the given seconds, even if this program is gone."""
    body = json.dumps(values).encode() if values else None
    reply = store.http(method, f"http://{service}:9000/actuator/{name}", body)
    return json.loads(reply) if reply else None


FAILURES = {
    "slow-query": SlowQuery(),
    "payment-errors": PaymentErrors(),
    "consumer-stopped": ConsumerStopped(),
    "pool-exhausted": PoolExhausted(),
    "bad-message": BadMessage(),
    "payments-slow": PaymentsSlow(),
    "wrong-setting": WrongSetting(),
    "memory-pressure": MemoryPressure(),
}
