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

## The game reaches the other containers through shared sockets

A network connection to `controls` would need an open port there. A Unix socket on a volume
can be used only by a container that mounts the volume, so the Compose files show who can
reach what. The cost is that this works only on one machine.

## The visitor sees everything at once, the agent asks for parts

Both use the same minutes. A person needs charts to compare, and a model needs short text.
Giving the visitor the text of the agent's tools would be more equal but hard to read. The
visitor can therefore read more log lines than the agent, and the page says so.

## The visitor may approve a fix that the agent did not suggest

At first `fixes` accepted only the agent's own suggestion. Then a wrong suggestion would leave
the visitor with nothing to do. The visitor now has a separate way with its own checks, and the
list of possible fixes is the same. The `approve` command still accepts only the suggestion.

## The winner is shown after the repair

The right fix decides many rounds. Showing it earlier would tell the visitor which button to
press.

## Failures of the game last up to ten minutes

Five minutes were too short to read the evidence and try three fixes. The command and the
evaluation keep five, so that new results can be compared with the old ones.

## All work of the game happens in one thread

Requests of the page only note what the visitor wants, and one loop does it. Two requests can
therefore not start two fixes, and the tests can move the clock by hand. The cost is that an
action starts up to half a second later.

## The charts are drawn without a library

They are small line charts with few points. The page needs only React, and
each service can have its own dash pattern. The cost is about 150 lines of code to maintain.

## The main page lets the visitor watch, and the game is a link

Finding the cause needs charts and logs that most people cannot read. Following one's own order
needs no knowledge. Both kinds of rounds share the same engine, limits and reset, but have their own
view and their own results.

## The quick wait makes the agent see less

The round before must never be in the evidence. The wait can therefore only be short when the agent
looks back less: 75 normal seconds and 75 seconds of evidence, which starts 45 seconds after the failure.
At least 45 seconds always lie between the round before and the evidence, and a metric looks back 30.
The cost is that the agent has less normal time to compare with.

## The map reads the store's tables

Prometheus knows how many messages wait, but not where one order is, and it is up to 5 seconds late.
`controls` already has the logins of the three services, so it reads the status of the orders there.
The agent does not get this view.

## The words for causes and fixes come from the server

The page explains each cause in everyday words. Written into the page, they would list what can fail in
its source. The server sends all of them in every round, so they give no hint.

## The font is a file in the project

The page uses Overpass, under the SIL Open Font License, stored in `ui/src/fonts`. A visitor's browser
asks no other website for it.

## The public page replays recordings

A live version on the internet would need a server for about 15 containers and would use up the free limit of the model.
Recordings cost nothing, need no key and cannot be misused. The cost is that a visitor can only see what
happened, not try something new. The page therefore says "Recorded" on every screen.

## Nine rounds in a fixed order, and all of them are shown

Each failure comes three times. The order was committed before the first recording, no round is repeated, and one
that breaks off is kept with its reason. Otherwise good rounds could be picked without anyone noticing.
A script approved the fixes: first the one of the agent, and the right one only if that did not help.

## A choice that was not recorded is not simulated

If the visitor declines or picks another fix, the page could guess what would have happened. It would often be right,
but it would be invented. It says that this was not recorded and offers the rest of the recording.

## A baseline with fixed rules, written first

The results need something to compare with. The baseline reads the same minutes with the same tools and picks from the same
lists. Its rules were committed before any of the five new failures was tried, and only a crash may be corrected later. The
cost is that it may be wrong in ways that would be easy to avoid now. It lives in the container of the agent, because only
that network reaches the monitoring data.

## Everything is locked before the first real run

`evals/lock.json` has fingerprints of the agent, the baseline, the store, the failures, the fixes and the test itself.
The test refuses to run when one of them differs. The first three failures did not have this, and the agent was improved
after seeing its results on them.

## A restart needs no access to Docker

`restart-orders` asks the service on its internal port to end itself. Docker then starts the container again because of its
restart policy. So the fixes can end one process and nothing else. The cost is a restart policy for the three services:
one that cannot start now tries again and again instead of staying stopped.

## A smaller heap

With half of the 512 MB as heap, a full heap would have pushed `orders` to about the limit of its container. With 30 percent
it reached 440 MB at most in all tests of the failures. A healthy service uses about 50 MB of the 153 MB.

## Only the connections of a service itself are renewed

At first this fix closed only idle connections. Now it closes the busy ones too, which is what an exhausted pool needs. Other
programs that use the same login have another application name and are left alone. Otherwise the fix would also end the lock of
the slow query, and that failure would have two right fixes.

## The evaluation asks whether the cause is gone

Orders can move again for a moment while the cause is still there, for example when an outbox is emptied every 200 seconds. So
a run counts as repaired only when the controls confirm that the cause is gone.
