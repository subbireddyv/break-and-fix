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

## Services send traces and logs directly to Tempo and Loki

An OpenTelemetry Collector in between could buffer and filter the data, but it is
one more container to run and explain. Without it, a service that crashes can lose
the log lines of its last second in Loki.

The Logback library that sends the logs is published only as an alpha version. The
alternative was a container that reads Docker's log files, which needs access to
Docker itself.

## The trace is stored in the outbox

The background job would otherwise start a new trace for each message, and one
order would be split into several traces.

## Kafka lag is measured outside the services

A service that has stopped cannot report how many messages are waiting for it. The
Kafka exporter asks the broker, so the number stays available.

## Trace ids are not labels

Loki and Prometheus keep a separate stream or series for every label value. A label
that is different for each order would use more memory with every order. Loki stores
the trace id next to each log line, where it can still be searched.

## Grafana for the dashboard

It shows metrics, logs and traces on one page. The page of Prometheus is lighter
but shows only metrics. Visitors can look but not edit, and nothing else depends
on Grafana.

## The failures are real

They use a real lock, a real missing permission and a real stopped reader, so the
evidence is what such a problem would produce. The cost is a `controls` container
that can log in to all three schemas. That is why it opens no port.

A missing index was tried first for the slow query. Even with millions of rows the
query stayed too fast to notice, so a lock is used instead.

## The agent must never reach the controls or the internal ports

The agent may only read Prometheus, Loki and Tempo. If it could reach the
`controls` container or port 9000 of a service, it could look up the failure or
change the store without approval. The agent must therefore run in a Docker network
that contains neither, and must not get access to Docker. Its approved fixes need a
separate path that a person has to confirm.

## The agent has no internet access

Containers can reach the ports that Docker Desktop opens on the laptop, PostgreSQL and
Kafka among them. An agent with internet access would have that way around its network.
So it runs in an internal network, and a small nginx container passes its requests on to
Gemini. That container also adds the API key, so the agent does not have the key. The cost
is one more container.

A test tries all these addresses from inside the agent container.

One gap is left. Loki and Tempo accept new data on the same ports that answer queries.
The tools of the agent only send read requests, but the network does not enforce it. A
proxy that lets only reads through would close this gap.

## The model never writes a query

It chooses a metric by name, or a service and a text to search for. Free queries would let
it look at more, but every query would have to be checked. The cost is that it cannot ask
a question nobody thought of.

## Answers come from fixed lists

This makes answers easy to compare and keeps the fixes safe. It is also easier than
finding a cause without a list, and the published results say so. The agent also names the
service, because "slow database queries" alone would be right for the wrong service. Both lists have entries
that do not fit any of the current failures.

## Evidence has to be quoted

A model can describe data that it never saw. A quote can be checked by a simple program.
This proves that the text is real, not that the conclusion is right.

A line of a metric may be quoted with values left out. At first it had to be unbroken, and
right answers were lost because the model quoted only the values that mattered. The service
and each time and value still have to be in the same line.

## Each service counts its own waiting sessions

PostgreSQL shows which sessions wait for a lock. A separate exporter would need one more
container and another login. The services already count their outbox in the same way, so
each one also counts its own sessions. The cost is one small query every five seconds, and
a lock that is held for a moment can be missed.

## The agent may answer that nothing is wrong

It is always told the same complaint, also on a healthy store. Without this answer it
had to blame something, and it did.

## Approval happens in a different container

The agent can only write down a suggestion. `fixes` holds the list of possible changes and
the database passwords, and the agent has no network connection to it. A mistake in the
agent, or a model that obeys a planted log line, therefore cannot run a fix.

## A failure that ends by itself does not count as repaired

Failures end after five minutes. The evaluation asks the controls whether the failure was
still active when the store recovered. Only then did the fix do it.

For this, the lock of the slow query no longer comes back after someone ends its session.
Before, the right fix would have helped for only one second.

## Some Kafka messages and one metric are hidden

The Kafka libraries log "Consumer stopped" and "sending LeaveGroup request" when a
reader stops, and the metric `spring_kafka_container` counts it. Both state the
cause of one failure directly, so there would be nothing left to work out.

The libraries `org.apache.kafka` and `org.springframework.kafka` therefore log only
warnings and errors, and the metric is switched off. This applies to all three
services at all times, so the change itself is not a clue. The real evidence stays:
messages pile up and one reader is missing.

## A failure starts only after 60 seconds of normal orders

The charts then show a clear before and after. It makes the failure tests slow, so
they have their own command.
