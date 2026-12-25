"""The failures. Undoing one is safe at any time, also when it was never started."""

import threading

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


FAILURES = {
    "slow-query": SlowQuery(),
    "payment-errors": PaymentErrors(),
    "consumer-stopped": ConsumerStopped(),
}
