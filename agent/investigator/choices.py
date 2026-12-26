"""The fixed lists that an answer is chosen from. They are in alphabetical order, so the order says nothing."""

NOT_SURE = "not-sure"
NO_PROBLEM = "no-problem"
NO_SERVICE = "none"
NO_FIX = "none"

CAUSES = {
    "connection-pool-exhausted": "A service has no free database connections left",
    "consumer-stopped": "A service stopped reading messages from Kafka",
    "malformed-message": (
        "One message has invalid content and blocks the messages behind it. The service with this cause is always the one "
        "that cannot read the message and whose messages wait, not the one that sent it"),
    "memory-pressure": "A service is short of memory",
    NO_PROBLEM: "The store works normally",
    "payments-errors": "The payments service fails to handle its messages",
    "payments-slow": "The payments service handles its messages slowly",
    "slow-database-queries": "The database queries of a service are slow",
    "wrong-configuration": "A service runs with a wrong configuration value",
}

FIXES = {
    "end-blocking-sessions": "End database sessions that hold a lock the inventory service waits for",
    "refresh-stock-statistics": "Refresh the database statistics of the stock table",
    "renew-inventory-connections": (
        "Close all database connections of the inventory service, also the busy ones, so that it opens new ones"),
    "renew-orders-connections": (
        "Close all database connections of the orders service, also the busy ones, so that it opens new ones"),
    "renew-payments-connections": (
        "Close all database connections of the payments service, also the busy ones, so that it opens new ones"),
    "reset-service-settings": "Set the settings of all three services back to their defaults",
    "restart-orders": "Restart the orders service",
    "restore-payments-permissions": "Set the database permissions of the payments service back to their defaults",
    "skip-unreadable-message": "Skip a message that a service cannot read, so that it goes on with the next one",
    "start-inventory-reader": "Start the Kafka reader for new orders in the inventory service",
    "use-backup-card-provider": "Let the payments service charge cards through its backup provider",
}

CONFIDENCE = ("high", "medium", "low")
