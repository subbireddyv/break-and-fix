"""The failures of the game and their answers. The page gets them only after the visitor has answered."""

FAILURES = {
    "slow-query": {
        "cause": "slow-database-queries",
        "service": "inventory",
        "fix": "end-blocking-sessions",
        "clues": [
            {"metric": "database_query_time", "service": "inventory",
             "text": "Database queries of inventory take seconds. Before, they took milliseconds."},
            {"metric": "kafka_messages_waiting", "service": "inventory",
             "text": "New orders pile up in front of inventory, because it cannot keep up."},
            {"logs": {"service": "inventory", "level": None},
             "text": "Inventory still reserves stock and logs no errors, but its lines come seconds apart."},
        ],
        "what_happened": "Another job kept locking the stock table for 3 seconds at a time, so each update of the stock "
                         "had to wait. The sign for this was the metric for sessions that wait for a lock. Ending the "
                         "session of that job removes the lock.",
    },
    "payment-errors": {
        "cause": "payments-errors",
        "service": "payments",
        "fix": "restore-payments-permissions",
        "clues": [
            {"metric": "message_errors", "service": "payments",
             "text": "Payments starts to fail when it handles messages. No other service does."},
            {"metric": "kafka_messages_waiting", "service": "payments",
             "text": "Messages pile up in front of payments, because it tries the same one again and again."},
            {"logs": {"service": "payments", "level": "WARN"}, "text": "Payments logs a warning for every failed attempt."},
        ],
        "what_happened": "The database login of payments was no longer allowed to insert payments. The sign for this was "
                         "\"permission denied for table payments\" in its warnings. Setting the permissions back lets the "
                         "waiting charges go through.",
    },
    "consumer-stopped": {
        "cause": "consumer-stopped",
        "service": "inventory",
        "fix": "start-inventory-reader",
        "clues": [
            {"metric": "kafka_readers", "service": "inventory",
             "text": "Inventory has one connection less that reads from Kafka."},
            {"metric": "kafka_messages_waiting", "service": "inventory",
             "text": "New orders pile up in front of inventory at the speed at which they arrive."},
            {"logs": {"service": "inventory", "level": None},
             "text": "Inventory suddenly says nothing about new orders, and there is no error."},
        ],
        "what_happened": "The Kafka reader for new orders was stopped inside inventory. The rest of the service kept "
                         "running, so it looked healthy. Starting the reader again lets it work through the waiting orders.",
    },
}
