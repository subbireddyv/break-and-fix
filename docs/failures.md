# Failures

This file contains the answers. Do not read it before playing.

Each answer says only what the logs, metrics and traces can prove. The detail
explains what was really done to the store, and is shown afterwards.

| Failure | Correct answer | Detail shown afterwards |
|---|---|---|
| `slow-query` | Slow database queries in `inventory` | Another job kept locking the stock table for 3 seconds at a time, so each update of the stock had to wait. |
| `payment-errors` | `payments` fails to handle every charge | The database login of `payments` was no longer allowed to insert payments. |
| `consumer-stopped` | `inventory` stopped reading new orders from Kafka | The Kafka reader for new orders was stopped. The rest of the service kept running. |

| `pool-exhausted` | `inventory` has no free database connections | A background job ran ten long queries at once and used all database connections of `inventory`. |
| `bad-message` | A malformed message blocks `orders` | A message from `payments` to `orders` was cut off in the middle. `orders` could not read it and tried it again and again. |
| `payments-slow` | `payments` handles its messages slowly | The simulated card provider took 3 seconds for each charge. |
| `wrong-setting` | `payments` runs with a wrong setting | `payments` looked for messages to send every 200 seconds instead of every 200 milliseconds. |
| `memory-pressure` | `orders` is short of memory | Nine tenths of the heap of `orders` were filled, so it stood still again and again to free memory. |

For `bad-message` the right service is the one that is blocked, not the one that sent the message. The text of this cause
says so. The lock is visible as a metric, but an answer that names only the slow queries is also
correct. The missing permission is
visible in the logs, but an answer without it is also correct.

## What a customer notices

| Failure | Effect |
|---|---|
| `slow-query` | Orders still finish, but later and later |
| `payment-errors` | Orders are accepted and stay `PENDING` |
| `consumer-stopped` | Orders are accepted and stay `PENDING` |
| `pool-exhausted` | Orders are accepted and stay `PENDING` |
| `bad-message` | Orders are paid and stay `PENDING` |
| `payments-slow` | Orders still finish, but later and later |
| `wrong-setting` | Orders are paid and stay `PENDING` for up to 200 seconds |
| `memory-pressure` | Orders take about 1.7 seconds instead of half a second. This is the mildest failure |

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

The other five:

| | `pool-exhausted` | `bad-message` | `payments-slow` | `wrong-setting` | `memory-pressure` |
|---|---|---|---|---|---|
| Logs | After 30 seconds: "Connection is not available" | `orders` warns about the same message every second: "Unexpected end-of-input" | No errors, charges 3 seconds apart | No errors | No errors |
| Special metric | 10 of 10 connections in use, threads wait | Errors in `orders` | `payments` needs 3 seconds per message, its queries stay fast | `payments` checks every 200 seconds, the others every 0.2 | `orders` stands still for most of the time to free memory |
| Messages waiting | In Kafka for `inventory` | In Kafka for `orders` | In Kafka for `payments` | In the outbox of `payments` | None |
| Traces | Message steps of 30 seconds without a query | Failed `payment-approved` steps | A long "charge card at main provider" | End after the charge | Steps in `orders` take longer |

## Fixes

| Failure | Fix that repairs it |
|---|---|
| `slow-query` | `end-blocking-sessions` |
| `payment-errors` | `restore-payments-permissions` |
| `consumer-stopped` | `start-inventory-reader` |
| `pool-exhausted` | `renew-inventory-connections` |
| `bad-message` | `skip-unreadable-message` |
| `payments-slow` | `use-backup-card-provider` |
| `wrong-setting` | `reset-service-settings` |
| `memory-pressure` | `restart-orders` |

`refresh-stock-statistics`, `renew-orders-connections` and `renew-payments-connections` do no harm and repair none of them.
`FixTest` tries every wrong fix on every failure before the right one, so each failure has exactly one fix that repairs it.
After the right fix the cause does not come back by itself.

## Limits

- Only one failure can be active. It starts only after the order flow has run
  normally for 60 seconds.
- A failure ends after 5 minutes at the latest, or after 10 minutes in the game. The end time is saved before
  anything breaks. If the controls program crashes, Docker restarts it and it undoes
  the failure straight away.
- If someone stops the `controls` container by force, `slow-query` ends at once. `payment-errors` and `bad-message`
  stay until the container is started again. The others end when their time is over.
- A reset undoes all failures, whatever was started. If a service cannot be
  reached, the reset is tried again every second.
- The page still picks only from the first three failures.
