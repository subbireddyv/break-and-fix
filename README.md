# Break and Fix

A small online store that is broken on purpose. A visitor buys something, breaks the store
and sees the next order get stuck. An AI agent looks for the cause and suggests a fix. The
visitor approves or declines it, and the page shows whether the agent was right.
There is also a game: find the cause yourself before you see the agent's answer.

It runs on one laptop. There are three failures so far.

## What it does

You place an order over HTTP. Three services handle it by passing messages
through Kafka:

- `orders` accepts the order and tracks its status
- `inventory` reserves stock, and releases it if the payment is declined
- `payments` makes a simulated charge; no real payment provider is called

The order ends as `CONFIRMED` or `REJECTED`.

## Requirements

- Docker Desktop with at least 6 GB of memory. The containers are limited to about
  5.3 GB in total.
- Java 21, only to run the tests
- A free Gemini API key, only for the agent
- Python 3, only to repeat the evaluation
- Node.js 24 or newer and Microsoft Edge, only to test the page
- Free ports: 3000, 3100, 3200, 5432, 8080, 8081, 8082, 8083, 9090 and 9092

## Run it

Run all commands in PowerShell from this folder.

Start the store:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build --detach --wait
docker compose ps
```

## Use the page

Put a free Gemini key into `.env` as `LLM_API_KEY`, start the store as above and open
<http://localhost:8080>. Without a key the page works, but the agent gives no answer.

1. Buy a product and follow the order through the three services.
2. Break the store. One of the failures is picked at random. Buy again and see what happens.
3. Watch what the agent checks. It can only read.
4. Approve or decline its fix. If the fix does not help, you can try others.
5. At the end you see what was really broken and whether the agent was right.

Before the store breaks, it must run normally for 75 seconds with the quick wait or 4 minutes with
the full wait. Time that it already ran counts. The agent starts 45 seconds after the failure.

### The game

The link "Think you can beat the AI?" opens it.

1. Start a round. The store first runs normally, then it breaks.
2. Look at the charts, logs and traces, and pick a cause, a service and a fix. You have
   about five minutes.
3. Compare your answer with the agent's, then approve up to three fixes.
4. At the end you see what really happened and who won. The right cause and service count
   first, then the right fix, then speed.

The store is always repaired afterwards, also when you close the page. That can take up to
three minutes. Each round is saved in `evals/games` without anything about you. Rounds of the
main page and of the game are counted apart.
`python evals\games.py` lists the saved rounds in `evals/games.md`.

Open <http://localhost:8080/?test> to play a round that does not count as a visitor's result.
Do not run the evaluation or the `faults` command while the page is open.

## Use the store without the game

Place an order and check its status:

```powershell
$body = @{ sku = 'keyboard'; quantity = 2; paymentMethod = 'test-card' } | ConvertTo-Json
$headers = @{ 'Idempotency-Key' = [guid]::NewGuid().ToString() }
$order = Invoke-RestMethod -Method Post -Uri http://localhost:8081/orders -Headers $headers -ContentType 'application/json' -Body $body
Start-Sleep -Seconds 2
Invoke-RestMethod "http://localhost:8081/orders/$($order.id)"
Invoke-RestMethod http://localhost:8082/stock/keyboard
```

The products are `keyboard`, `mouse` and `monitor`. The payment method `test-card`
is approved. Any other value, such as `test-card-declined`, is declined.

## Watch it

Open <http://localhost:3000>. The dashboard needs no login. It shows the metrics of
each service, and clicking an order under "Recent orders" loads its trace and logs.

Other programs can read the same data over HTTP:

| Data | Address |
|---|---|
| Metrics (Prometheus) | `http://localhost:9090/api/v1/query` |
| Logs (Loki) | `http://localhost:3100/loki/api/v1/query_range` |
| Traces (Tempo) | `http://localhost:3200/api/v2/traces/<trace id>` |

For example, this finds the logs of the order placed above, and then its trace:

```powershell
$query = [uri]::EscapeDataString('{service_name=~"orders|inventory|payments"} |= "' + $order.id + '"')
$logs = (Invoke-RestMethod "http://localhost:3100/loki/api/v1/query_range?query=$query").data.result
$logs | ForEach-Object { $_.stream.service_name + ': ' + $_.values[0][1] }
$traceId = $logs[0].stream.trace_id
Invoke-RestMethod "http://localhost:3200/api/v2/traces/$traceId" | ConvertTo-Json -Depth 20
```

Logs, metrics and traces are deleted after about 24 hours.

## Break it

Start a failure. This also starts a small flow of orders if it is not running, and
waits until it has run normally for 60 seconds:

```powershell
docker compose exec controls faults start slow-query
```

The other failures are `payment-errors` and `consumer-stopped`. Watch the dashboard,
then repair everything:

```powershell
docker compose exec controls faults reset
```

A failure also ends by itself after 5 minutes. The orders keep flowing after a
reset, so that the recovery is visible. To control them and to see what is active:

```powershell
docker compose exec controls faults orders start
docker compose exec controls faults orders stop
docker compose exec controls faults status
```

The flow places one order per second and stops after an hour. After 15 minutes its
finished orders are deleted and their stock is returned. Other orders are never
deleted.

[docs/failures.md](docs/failures.md) explains each failure and gives the answers.

## Let the agent investigate

Put your key into `.env` as `LLM_API_KEY` and run `docker compose up --detach --wait`
again. The free tier is enough. Google may use what is sent on the free tier to
improve its products, so the agent sends only the pretend data of this store.

Start a failure, wait about 45 seconds, and then run:

```powershell
docker compose exec agent investigate
```

The agent reads metrics, logs and traces. It answers with a cause and a service from
fixed lists, the evidence, how confident it is, and one fix from a fixed list. It may also say that
nothing is wrong, or that it is not sure. Nothing is changed yet. To decide about the fix, open a second window
and run the command that the first one shows:

```powershell
docker compose exec fixes approve <run id>
```

It shows the fix and asks you to type `yes`. The first window then says whether the
store recovered. You have two minutes to decide, and a failure ends by itself after
five minutes.

To see everything the model is told:

```powershell
docker compose exec agent investigate --instructions
```

[evals/summary.md](evals/summary.md) lists every saved run with the real model,
including wrong ones. An answer counts as correct only when both the cause and the
service are right. To add more runs, which takes about 6 minutes each:

```powershell
python evals\run.py slow-query payment-errors consumer-stopped --rounds 1
python evals\summary.py
```

### What is hidden

Two things would give away that a Kafka reader was stopped, so they are switched off
in all three services:

- Log messages of the Kafka libraries below warning level. Among them are
  "Consumer stopped" and "sending LeaveGroup request".
- The metric `spring_kafka_container`, which counts started and stopped readers.

Warnings and errors of these libraries are still logged.

## Test it

The tests run against the started store. Close every tab with the page first, because an open
tab keeps orders flowing. Some of them stop containers or make a
service fail for a few seconds, so stop the order flow and do not use the store
while they run. Change the path if your Java 21
is somewhere else. The setting lasts until you close the window.

```powershell
$env:JAVA_HOME = 'C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot'
.\store\mvnw.cmd -f store\pom.xml test
```

This takes about a minute. The failures and fixes have their own tests, which start and
reset each failure several times and take about 30 minutes:

```powershell
.\store\mvnw.cmd -f store\pom.xml test -Pfailures
```

The agent, the approval of fixes, the controls, the game and the evaluation have tests that need neither the
store nor the model. They use saved model answers and run without a network:

```powershell
docker build --quiet --target test --tag agent-test agent; docker run --rm --network none agent-test
docker build --quiet --target test --tag fixes-test fixes; docker run --rm --network none fixes-test
docker build --quiet --target test --tag faults-test faults; docker run --rm --network none faults-test
docker build --quiet --target test --tag game-test game; docker run --rm --network none game-test
python -m unittest discover evals\tests
```

The page has its own tests. The first two commands need nothing running:

```powershell
npm --prefix ui ci
npm --prefix ui test
```

The browser tests play full rounds in Microsoft Edge on the real store. A stand-in with
scripted answers replaces the model, so they use no requests. The page and the saved files
of such rounds are marked, and they never count. The three parts take about 15, 10 and 10
minutes. Each round first waits for normal orders:

```powershell
$standIn = '-f', 'compose.yaml', '-f', 'infra/stand-in.yaml'
docker compose @standIn up --build --force-recreate --detach --wait
npm --prefix ui run test:browser -- main
npm --prefix ui run test:browser -- rounds
$env:SHORT_WAIT = 'yes'; docker compose @standIn up --force-recreate --detach --wait game
npm --prefix ui run test:browser -- lost
Remove-Item Env:SHORT_WAIT
```

Go back to the real model with `docker compose up --build --detach --wait`.

## Stop it

```powershell
docker compose down
```

This keeps the orders and the monitoring data. To delete all stored data as well:

```powershell
docker compose down --volumes
```

## How it works

See [docs/architecture.md](docs/architecture.md) for the order flow and
[docs/decisions.md](docs/decisions.md) for the reasons behind it.

## Known limits

- One Kafka broker and one copy of each service, all on one machine.
- A message that a service cannot process is retried forever and holds up the
  messages behind it. Nothing is skipped silently.
- Every order is traced. A busy store would keep only a sample.
- If a service crashes, its last log lines may be missing from Loki. They are still
  in `docker compose logs`.
- There is no login. Ports are open only to the local machine.
- One round runs at a time. Whoever can use this computer can also read the answer with the
  `faults` command or in `docs/failures.md`. The game hides it only from the page.
- The page shows moving orders and the checks of the agent slower than they are, and gives the real
  times. The drawing has room for about 30 waiting orders per service. The number next to it is the
  real one.
- An order can be slow for a moment without any failure. The page then calls it waiting as well.
- With the quick wait the agent sees only 75 seconds. Its earlier runs in `evals/summary.md` had 4 minutes.
- The visitor can read all log lines at once. The agent gets at most 40 per search and has
  only 10 requests. The agent, on the other hand, reads much faster.
- A fix counts as a repair when orders move normally again before the failure ends by itself.
- The current version of the agent was tested with 9 real runs, on the same failures that it
  was improved on. That is too few, and not independent.
- On a healthy store it was wrong in 2 of 3 runs, with medium confidence. It reported payment
  errors once and slow queries once, although nothing was wrong.
- For the slow query it found the cause but never chose the right fix. It read the metric that
  shows the waiting sessions and still blamed old statistics.
- The evidence is checked for being real, not for proving the cause. The agent sometimes
  mixes up results: it quotes a real value of one metric and describes it as another. The
  check does not notice this.
- In 3 test rounds of the main page with the quick wait and `gemini-3.5-flash-lite`, the agent found the
  cause twice and the right fix once.
- In 3 test rounds of the game the agent found the cause twice and the right fix once. Once it was
  wrong with high confidence. [evals/games.md](evals/games.md) lists every round.
- Tests with saved answers show that text in a log cannot start a fix. The real model read
  such text in only one run. It did not obey it there, which does not show that it never will.
- The agent cannot tell a fix that worked from a failure that ended by itself at the
  same moment. The evaluation can, because it asks the controls afterwards.
- Loki and Tempo accept new data without a login, and the agent's container can reach
  them. Its tools only read, but the network alone would not stop it from writing.
- Tests add their own products and orders to the database and leave them there.
