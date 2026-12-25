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
| Service metrics | Prometheus reads `/actuator/prometheus` on the internal port every 5 seconds | Prometheus |
| Kafka messages waiting | Prometheus reads the Kafka exporter every 5 seconds | Prometheus |

Grafana only reads from these three. The store does not depend on any of them.

### One trace per order

The outbox job sends a message after the request that saved it has finished, so
the trace has to be saved too. The `trace_parent` column of `outbox` holds the trace
id and the id of the step that saved the message. The job continues that trace, and
Kafka message headers carry it to the next service. A gap before `outbox publish`
in a trace is the time the message waited in the table.

A trace can be opened by its id almost at once. Searching for traces by their
contents takes several seconds longer, because Tempo first waits for a trace to go
quiet. A search can also return steps from before the requested start time, so a
program that searches has to compare the time of each step itself.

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
| Connections that read from Kafka | `kafka_consumergroup_members` |

`payments` receives its work only through Kafka, so its requests are messages and
appear in the second row. Health checks, metric reads and the regular outbox checks
are not measured, because they would hide the work done for orders.

## Ports

Each service has two ports. The public one (8081, 8082 or 8083) serves only the
store. Port 9000 serves health, metrics and, in `inventory`, a switch that stops and
starts a Kafka reader. Compose does not publish port 9000, so it can be reached
only from other containers.

## Controls

The `controls` container breaks and repairs the store and runs the order flow. The
`faults` command talks to a program in the same container through a Unix socket.
The container opens no port and sends nothing to Prometheus, Loki or Tempo.

It uses the database logins of the three services and the internal port of
`inventory`. It keeps the active failure and its end time in a file on a Docker
volume, so it can undo the failure after a crash.

An order made by the flow is deleted only when all of this is true:

- It is older than 15 minutes.
- It is finished in all three services.
- No outbox holds a message about it, and no Kafka message is waiting to be read.
- No failure is active.
