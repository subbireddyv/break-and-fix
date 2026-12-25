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

## Monitoring

| Data | How it gets there | Kept in |
|---|---|---|
| Traces | Services send them every second | Tempo |
| Logs | Services send them every second, and also print them | Loki |
| Service metrics | Prometheus reads `/actuator/prometheus` every 5 seconds | Prometheus |
| Kafka messages waiting | Prometheus reads the Kafka exporter every 5 seconds | Prometheus |

Grafana only reads from these three. The store does not depend on any of them.

### One trace per order

The outbox job sends a message after the request that saved it has finished, so
the trace has to be saved too. The `trace_parent` column of `outbox` holds the trace
id and the id of the step that saved the message. The job continues that trace, and
Kafka message headers carry it to the next service. A gap before `outbox publish`
in a trace is the time the message waited in the table.

### Metrics

| Question | Metric |
|---|---|
| Request rate, errors and response time | `http_server_requests_seconds` |
| Message rate, errors and handling time | `spring_kafka_listener_seconds` |
| Database query time | `jdbc_query_seconds` |
| Database connections in use | `hikaricp_connections_active` |
| Memory use | `jvm_memory_used_bytes` |
| Messages waiting in the outbox | `outbox_waiting` |
| Kafka messages waiting to be read | `kafka_consumergroup_lag` |

`payments` receives its work only through Kafka, so its requests are messages and
appear in the second row. Health checks, metric reads and the regular outbox checks
are not measured, because they would hide the work done for orders.
