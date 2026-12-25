"""The only changes that can be made to the store. None of them takes input."""

import os
import time
import urllib.request

import psycopg

ORDER_READER = "http://inventory:9000/actuator/listeners/order-placed"
SECONDS_TO_FIND_A_BLOCKER = 8


def _connect(service):
    return psycopg.connect(
        host="postgres",
        dbname="store",
        user=service,
        password=os.environ[f"{service.upper()}_DB_PASSWORD"],
        connect_timeout=3,
        autocommit=True,
        options="-c lock_timeout=5s -c statement_timeout=10s",
    )


def end_blocking_sessions():
    # A session can block again and again with short gaps, so one look is not enough.
    give_up_at = time.monotonic() + SECONDS_TO_FIND_A_BLOCKER
    with _connect("inventory") as database:
        while time.monotonic() < give_up_at:
            ended = database.execute(
                """
                SELECT pg_terminate_backend(blocker.pid)
                FROM pg_stat_activity blocker
                WHERE blocker.usename = 'inventory' AND blocker.state = 'idle in transaction'
                  AND blocker.pid IN (
                    SELECT unnest(pg_blocking_pids(waiting.pid))
                    FROM pg_stat_activity waiting
                    WHERE waiting.usename = 'inventory' AND waiting.wait_event_type = 'Lock')
                """
            ).fetchall()
            if ended:
                return f"Ended {len(ended)} blocking sessions."
            time.sleep(0.2)
    return "No blocking session was found."


def refresh_stock_statistics():
    with _connect("inventory") as database:
        database.execute("ANALYZE inventory.stock")
    return "Refreshed the statistics of the stock table."


def restore_payments_permissions():
    with _connect("payments") as database:
        database.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA payments TO payments")
    return "Set the permissions back to their defaults."


def start_inventory_reader():
    request = urllib.request.Request(ORDER_READER, method="POST", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5):
        return "Started the reader."


def _renew_connections(service):
    with _connect(service) as database:
        # Only idle ones, so that no order is interrupted.
        closed = database.execute(
            """
            SELECT pg_terminate_backend(pid) FROM pg_stat_activity
            WHERE usename = %s AND state = 'idle' AND pid <> pg_backend_pid()
            """,
            (service,),
        ).fetchall()
    return f"Closed {len(closed)} idle connections."


# name: (what the person is told before approving, action)
ACTIONS = {
    "end-blocking-sessions": (
        "End database sessions of inventory that hold a lock other sessions wait for", end_blocking_sessions),
    "refresh-stock-statistics": ("Refresh the database statistics of the stock table", refresh_stock_statistics),
    "renew-orders-connections": (
        "Close the idle database connections of orders", lambda: _renew_connections("orders")),
    "renew-payments-connections": (
        "Close the idle database connections of payments", lambda: _renew_connections("payments")),
    "restore-payments-permissions": (
        "Allow the payments login to read and change its own tables again", restore_payments_permissions),
    "start-inventory-reader": ("Start the Kafka reader for new orders in inventory", start_inventory_reader),
}
