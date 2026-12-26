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
| Time spent on freeing memory | `jvm_gc_pause_seconds` |
| Time between two checks of the outbox | `outbox_check_interval_seconds` |
| Database sessions waiting for a lock | `database_sessions_waiting_for_lock` |
| Messages waiting in the outbox | `outbox_waiting` |
| Kafka messages waiting to be read | `kafka_consumergroup_lag` |
| Connections that read from Kafka | `kafka_consumergroup_members` |

`payments` receives its work only through Kafka, so its requests are messages and
appear in the second row. Health checks, metric reads and the regular outbox checks
are not measured, because they would hide the work done for orders.

## Ports

Each service has two ports. The public one (8081, 8082 or 8083) serves only the
store. Port 9000 serves health, metrics and some switches: stop and start a Kafka reader, change how
often the outbox is checked, skip a message that cannot be read, slow down or change the simulated card
provider, use up connections or memory, and end the process of `orders`. Compose does not publish port
9000, so it can be reached only from other containers. The agent is not in their network.

## Agent

| Container | What it does | Can reach |
|---|---|---|
| `agent` | Asks the model, runs its tools, checks the evidence and the recovery | Prometheus, Loki, Tempo, `model-gateway` |
| `model-gateway` | Adds the API key and passes requests for one model to Gemini | The internet |
| `fixes` | Runs a fix after a person approved it | PostgreSQL, the internal ports of the three services |

None of these three publishes a port. `agent` is only in the Docker network `evidence`, which
has no way out to the internet or to the laptop. `agent` and `fixes` share no network.
They exchange files on two Docker volumes, and each can write to only one of them.

### One investigation

1. `investigate` starts a run. Its tools see the four minutes before that moment, or 75 seconds
   in a round with the quick wait.
2. The model gets the instructions, the same complaint every time, and four tools:
   `read_metric`, `search_logs`, `find_traces` and `read_trace`. It chooses from fixed
   values. The program builds each query itself.
3. The model ends with `give_answer`: a cause, the service that has it, the confidence, the
   evidence and a fix. Each piece of evidence names a tool result and
   quotes it. A quote that is not in that result is removed and counted. Only a line of a
   metric may have values left out, as long as the service and every value are the same. If none is
   left, the answer becomes "not sure".
4. `fixes` accepts a decision only for a run that is waiting, for the fix that the run
   suggested, within two minutes, and once.
5. After an approved fix the agent reads the metrics for up to 90 seconds. The store has
   recovered when orders finish, at most five messages wait in Kafka and in the outboxes, no message fails,
   messages are handled in under a second and no service stands still to free memory, twice in a row.

### Limits of a run

| Limit | Value |
|---|---|
| Requests to the model, repeated ones included | 10 |
| Tool calls | 12 |
| Time until the answer | 120 seconds |
| Text of one tool result | 8,000 characters |
| Log lines, traces, steps of a trace | 40, 10, 60 |

The last two requests and the last 30 seconds allow only an answer. A run also ends
when the free limit is reached. Every end is saved with its reason.

## Page

There are two kinds of rounds. In a main round the visitor breaks the store and decides about
the fix of the agent. In a game round the visitor looks for the cause too.

The `game` container serves the page and runs the rounds. It listens on port 8080 of this
computer and is alone in its Docker network. It reaches `controls`, `agent` and `fixes`
through Unix sockets on three volumes. `agent` mounts only its own.

| Time after the failure starts | What happens |
|---|---|
| Before | At least 75 seconds (quick) or 4 minutes (full) of normal orders. They flow while somebody uses the page |
| 0:45 | The agent starts. It sees the last 75 seconds or 4 minutes |
| 1:00 | Game: the visitor sees the same minutes, and their clock starts |
| 6:00 | Game: suggested end for the answer. A later one still counts |
| 10:00 | The failure ends by itself |

- The `agent` container collects the evidence for the visitor. The metrics are read with the
  agent's tool. Logs and traces come from the same minutes, but complete.
- The page asks for the state every second. `game/game/round.py` lists what it may see in each
  step of a game. Before the answer that is the step, a countdown and the evidence.
- `game/game/main_round.py` does the same for a main round. Before the agent answers, the page gets
  where orders are, and for each check of the agent its name and numbers. Log text is only
  counted, because it can name the cause. The truth is sent only at the end.
- `controls` places the visitor's orders, at most 10 in 10 minutes, and reads from the tables of the
  three services where the orders of the last 20 minutes are. These orders are cleaned up like those of
  the flow. During a game round nothing of this is sent to anyone.
- `game` passes on a fix only in the repair step and only from the browser that started the
  round. `fixes` checks the run, the time, the list and the number of the attempt again.
- Without contact for 3 minutes the round is dropped. After every round `game` resets the
  store until that has worked, and only then saves the round. A file on its own volume marks
  an unfinished round, so that it is also reset after a crash.

### Saved rounds

Each round is one compressed JSON file in `evals/games`: `main` and `main-test` for main rounds,
`visitor` and `test` for the game, `stand-in` for scripted answers. It has
the failure, both answers and times, the agent's run, the fixes, the charts of the recovery
and the evidence. That is all the page needs to show the round again. A file has about 80 KB.

## Controls

The `controls` container breaks and repairs the store and runs the order flow. The
`faults` command talks to a program in the same container through a Unix socket.
The container opens no port and sends nothing to Prometheus, Loki or Tempo.
A second socket is for the game. It takes only a few commands and lets a failure last ten
minutes instead of five.

It uses the database logins and the internal ports of the three services. It keeps the active failure and its end time in a file on a Docker
volume, so it can undo the failure after a crash.

An order made by the flow is deleted only when all of this is true:

- It is older than 15 minutes.
- It is finished in all three services.
- No outbox holds a message about it, and no Kafka message is waiting to be read.
- No failure is active.

## The public page

GitHub Pages serves only files, so this page replays rounds. `evals/record.py` played them on the live store with
the real model and saved what the browser would have received every second, as `ui/recorded/public/rounds/1.json`
to `9.json`. The fourth replay was lost when the recording program was stopped, so only its result is shown. The page uses the same components as the live one and never calls a server or a model.

- The clock in the bar shows the real time of the round. Most of the normal time before the failure is left out,
  the time in which orders only wait is three times faster, and the bar says so each time.
- The replay stops where a decision is needed. A choice that was not recorded is not simulated.
- `evals/public.py` writes the results of the page and the README from the saved runs. A test fails when they differ.
- `.github/workflows/pages.yml` tests, builds and publishes the page after each push. It uses no secret.

## Limits

- One Kafka broker and one copy of each service, all on one machine.
- A message that a service cannot process is retried forever and holds up the
  messages behind it. Only a message that cannot even be read can be skipped, when a person approves it,
  and the service logs that.
- Every order is traced. A busy store would keep only a sample.
- If a service crashes, its last log lines may be missing from Loki. They are still
  in `docker compose logs`.
- The page shows moving orders and the checks of the agent slower than they are, and gives the real
  times. The drawing has room for about 30 waiting orders per service. The number next to it is the
  real one.
- An order can be slow for a moment without any failure. The page then calls it waiting as well.
- With the quick wait the agent sees only 75 seconds. Its earlier runs in `evals/summary.md` had 4 minutes.
- The visitor can read all log lines at once. The agent gets at most 40 per search and has
  only 10 requests. The agent, on the other hand, reads much faster.
- A fix counts as a repair when orders move normally again before the failure ends by itself.
- Tests with saved answers show that text in a log cannot start a fix. The real model read
  such text in only one run. It did not obey it there, which does not show that it never will.
- The agent cannot tell a fix that worked from a failure that ended by itself at the
  same moment. The evaluation can, because it asks the controls afterwards.
- Loki and Tempo accept new data without a login, and the agent's container can reach
  them. Its tools only read, but the network alone would not stop it from writing.
- Tests add their own products and orders to the database and leave them there.
