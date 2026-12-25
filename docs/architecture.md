# Architecture

## Order flow

| Step | Service | What it does | Message it sends |
|---|---|---|---|
| 1 | `orders` | Saves the order as `PENDING` and replies | `order-placed` |
| 2 | `inventory` | Reserves the stock | `stock-reserved` |
| 3 | `payments` | Saves a simulated charge | `payment-approved` |
| 4 | `orders` | Marks the order `CONFIRMED` | |

When something goes wrong:

- Not enough stock: `inventory` sends `stock-rejected` and `orders` marks the
  order `REJECTED`.
- Payment declined: `payments` sends `payment-declined`, `inventory` puts the stock
  back and sends `stock-released`, then `orders` marks the order `REJECTED`.

Each message type has its own Kafka topic, and the order id is the message key.

## Data

There is one PostgreSQL database with a schema and a login per service. A login
owns its own schema and has no access to the others.

| Schema | Tables |
|---|---|
| `orders` | `orders`, `outbox` |
| `inventory` | `stock`, `reservations`, `outbox` |
| `payments` | `payments`, `outbox` |

## Sending messages

A service writes its data and its outgoing message in the same database
transaction. The message goes into the `outbox` table. A job in the same service
checks that table every 200 ms, sends what it finds, and deletes a row once Kafka
confirms it. While Kafka is down the rows wait in the table.
