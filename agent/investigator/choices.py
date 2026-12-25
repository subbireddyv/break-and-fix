"""The fixed lists that an answer is chosen from. They are in alphabetical order, so the order says nothing."""

NOT_SURE = "not-sure"
NO_PROBLEM = "no-problem"
NO_SERVICE = "none"
NO_FIX = "none"

CAUSES = {
    "connection-pool-exhausted": "A service has no free database connections left",
    "consumer-stopped": "A service stopped reading messages from Kafka",
    "malformed-message": "One message has invalid content and blocks the messages behind it",
    "memory-pressure": "A service is short of memory",
    NO_PROBLEM: "The store works normally",
    "payments-errors": "The payments service fails to handle its messages",
    "payments-slow": "The payments service handles its messages slowly",
    "slow-database-queries": "The database queries of a service are slow",
    "wrong-configuration": "A service runs with a wrong configuration value",
}

FIXES = {
    "end-blocking-sessions": "End database sessions that block the inventory service",
    "refresh-stock-statistics": "Refresh the database statistics of the stock table",
    "renew-orders-connections": "Close the idle database connections of the orders service, so that it opens new ones",
    "renew-payments-connections": "Close the idle database connections of the payments service, so that it opens new ones",
    "restore-payments-permissions": "Set the database permissions of the payments service back to their defaults",
    "start-inventory-reader": "Start the Kafka reader for new orders in the inventory service",
}

CONFIDENCE = ("high", "medium", "low")
