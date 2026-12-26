"""The only changes that can be made to the store. None of them takes input."""

import os
import time
import urllib.request

import psycopg

SERVICES = ("orders", "inventory", "payments")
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


def _send(method, service, path):
    """Uses the internal port of a service, which only containers can reach."""
    request = urllib.request.Request(
        f"http://{service}:9000/actuator/{path}", method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5):
        pass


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
    _send("POST", "inventory", "listeners/order-placed")
    return "Started the reader."


def restart_orders():
    # The process only ends itself. Docker starts the container again, because its restart policy says so.
    _send("POST", "orders", "shutdown")
    return "The orders service stops and starts again."


def reset_service_settings():
    for service in SERVICES:
        _send("DELETE", service, "settings")
    return "Set the settings of all services back to their defaults."


def skip_unreadable_message():
    for service in SERVICES:
        _send("POST", service, "unreadable")
    return "Each service skips a message that it cannot read."


def use_backup_card_provider():
    _send("POST", "payments", "card-provider/backup")
    return "Payments charges cards through the backup provider."


def _renew_connections(service):
    with _connect(service) as database:
        # Also the busy ones. Interrupted work is rolled back and tried again. Other programs that use the same login have
        # another application name and keep their connections.
        closed = database.execute(
            """
            SELECT pg_terminate_backend(pid) FROM pg_stat_activity
            WHERE usename = %s AND application_name = %s
            """,
            (service, service),
        ).fetchall()
    return f"Closed {len(closed)} connections."


# name: (what the person is told before approving, action)
ACTIONS = {
    "end-blocking-sessions": (
        "End database sessions of inventory that hold a lock other sessions wait for", end_blocking_sessions),
    "refresh-stock-statistics": ("Refresh the database statistics of the stock table", refresh_stock_statistics),
    "renew-inventory-connections": (
        "Close all database connections of inventory, also the busy ones", lambda: _renew_connections("inventory")),
    "renew-orders-connections": (
        "Close all database connections of orders, also the busy ones", lambda: _renew_connections("orders")),
    "renew-payments-connections": (
        "Close all database connections of payments, also the busy ones", lambda: _renew_connections("payments")),
    "reset-service-settings": ("Set the settings of all three services back to their defaults", reset_service_settings),
    "restart-orders": ("Restart orders. It is away for some seconds", restart_orders),
    "restore-payments-permissions": (
        "Allow the payments login to read and change its own tables again", restore_payments_permissions),
    "skip-unreadable-message": (
        "Skip a message that a service cannot read. No message that can be read is skipped", skip_unreadable_message),
    "start-inventory-reader": ("Start the Kafka reader for new orders in inventory", start_inventory_reader),
    "use-backup-card-provider": ("Let payments charge cards through its backup provider", use_backup_card_provider),
}
