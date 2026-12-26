"""The causes and fixes of the lists in everyday words, for the main story. {stop} is the name of a service.

They come from the server because the source of the page must not name anything that can fail. The page gets all of them
in every round, so they say nothing about the failure.
"""

CAUSES = {
    "connection-pool-exhausted": "{stop} has no free line to its database.",
    "consumer-stopped": "{stop} stopped picking up new orders.",
    "malformed-message": "One broken message at {stop} blocks everything behind it.",
    "memory-pressure": "{stop} is running out of memory.",
    "no-problem": "The store works normally.",
    "payments-errors": "Payments fails every time it tries to handle an order.",
    "payments-slow": "Payments handles orders far too slowly.",
    "slow-database-queries": "{stop} waits a long time for its database.",
    "wrong-configuration": "{stop} runs with a wrong setting.",
}

FIXES = {
    "end-blocking-sessions": "End the database jobs that block Inventory.",
    "refresh-stock-statistics": "Refresh what the database knows about the stock table.",
    "renew-inventory-connections": "Give Inventory new connections to its database.",
    "renew-orders-connections": "Give Orders new connections to its database.",
    "renew-payments-connections": "Give Payments new connections to its database.",
    "reset-service-settings": "Set the settings of all services back to normal.",
    "restart-orders": "Restart Orders.",
    "restore-payments-permissions": "Set the database rights of Payments back to normal.",
    "skip-unreadable-message": "Skip a message that a service cannot read.",
    "start-inventory-reader": "Start the part of Inventory that picks up new orders.",
    "use-backup-card-provider": "Let Payments charge cards through its backup company.",
}
