# Decisions

## Services talk through Kafka, not HTTP

The customer gets a reply before stock and payment are decided, so a slow or
stopped service delays orders instead of failing them. The cost is that the client
has to ask for the final status.

## Outgoing messages go through an outbox table

Saving to PostgreSQL and sending to Kafka cannot be one atomic step. Without the
outbox, a crash or a Kafka outage between the two would leave an order `PENDING`
forever. The cost is one more table and job per service, and up to 200 ms of delay
per step. The job assumes one running copy of each service.

## Repeated messages are stopped by the business tables

The outbox can send a message twice. `reservations` and `payments` use the order id
as primary key, and status updates only apply to the expected current status. A
repeated message therefore changes nothing. This needs no separate table of
handled message ids.

The simulated charge is a database row, so it commits together with the outgoing
message. A real payment provider would also need an idempotency key on its API.

## A failing message is retried forever

Spring Kafka normally skips a message after ten attempts. Here that would strand
the order, so the service retries every second. The cost is that a message that can
never succeed blocks its topic.

## One database server, separate schemas and logins

Three database servers would isolate the services better but use more memory.
Separate logins still make PostgreSQL refuse access to another service's tables.

## Each service has its own copy of the outbox code

The two classes are small. A shared library would make the services depend on each
other's releases. If the code grows, this is worth revisiting.

## Tests run against the real containers

They cover the services, Kafka and PostgreSQL together, with nothing mocked. The
cost is that the store has to be running before the tests start.

## Spring Boot 4.2 on Java 21

Spring Boot 4.2 is the newest supported release line. Library versions come from
Spring Boot, and the Kafka broker matches the version of its Kafka client.
