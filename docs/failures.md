# Failures

This file contains the answers. Do not read it before playing.

Each answer says only what the logs, metrics and traces can prove. The detail
explains what was really done to the store, and is shown afterwards.

| Failure | Correct answer | Detail shown afterwards |
|---|---|---|
| `slow-query` | Slow database queries in `inventory` | Another job kept locking the stock table for 3 seconds at a time, so each update of the stock had to wait. |
| `payment-errors` | `payments` fails to handle every charge | The database login of `payments` was no longer allowed to insert payments. |
| `consumer-stopped` | `inventory` stopped reading new orders from Kafka | The Kafka reader for new orders was stopped. The rest of the service kept running. |

The lock is visible as a metric, but an answer that names only the slow queries is also
correct. The missing permission is
visible in the logs, but an answer without it is also correct.

## What a customer notices

| Failure | Effect |
|---|---|
| `slow-query` | Orders still finish, but later and later |
| `payment-errors` | Orders are accepted and stay `PENDING` |
| `consumer-stopped` | Orders are accepted and stay `PENDING` |

## Clues

| | `slow-query` | `payment-errors` | `consumer-stopped` |
|---|---|---|---|
| Logs | No errors, `inventory` lines about 3 seconds apart | `payments` warns "permission denied for table payments" | No errors, `inventory` says nothing about new orders |
| Query time | `inventory` rises to about 3 seconds | Normal | Normal |
| Sessions waiting for a lock | At least one in `inventory` | None | None |
| Errors | None | `payments` errors rise | None |
| Kafka messages waiting | Grow for `inventory` | Grow for `payments` | Grow for `inventory` |
| Kafka readers | Normal | Normal | `inventory` drops from 2 to 1 |
| Traces | One long update of the stock | Failed payment steps, repeated every second | End after `order-placed send` |

## Fixes

| Failure | Fix that repairs it |
|---|---|
| `slow-query` | `end-blocking-sessions` |
| `payment-errors` | `restore-payments-permissions` |
| `consumer-stopped` | `start-inventory-reader` |

`refresh-stock-statistics`, `renew-orders-connections` and `renew-payments-connections` do
no harm and repair none of these three.

## Limits

- Only one failure can be active. It starts only after the order flow has run
  normally for 60 seconds.
- A failure ends after 5 minutes at the latest, or after 10 minutes in the game. The end time is saved before
  anything breaks. If the controls program crashes, Docker restarts it and it undoes
  the failure straight away.
- If someone stops the `controls` container by force, `slow-query` ends at once and
  `consumer-stopped` ends when its time is over. `payment-errors` stays until the
  container is started again.
- A reset undoes all three failures, whatever was started. If a service cannot be
  reached, the reset is tried again every second.
