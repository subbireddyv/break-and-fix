# Commands

Everything beyond starting the page. Run all commands in PowerShell from the main folder, with the
store started as the [README](../README.md#run-it) says.

The tests need Java 21, Python 3, Node.js 24 or newer and Microsoft Edge.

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

`docker compose exec controls faults help` lists the other failures. Watch the dashboard,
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

[failures.md](failures.md) explains each failure and gives the answers.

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

[evals/summary.md](../evals/summary.md) lists every older run with the real model,
including wrong ones. An answer counts as correct only when both the cause and the
service are right. To add more runs, which takes about 6 minutes each:

```powershell
python evals\run.py slow-query payment-errors consumer-stopped --rounds 1
python evals\summary.py
```

### The locked test

`evals/final_test.py` tests the agent and a baseline with fixed rules on five failures that the model has never seen, and on a
healthy store. Everything that can change a result is locked in `evals/lock.json`. All 18 runs are done, and
[evals/final.md](../evals/final.md) shows them. These commands were used, with the page closed:

```powershell
python evals\final_test.py verify
python evals\final_test.py run
python evals\final_test.py report
```

`run` stopped when the requests of the day were used up. The same command went on the next day with the first run that had no
result. Now it only says that all runs are done.

`verify` now refuses, for two reasons:

- The `store` folder is part of the lock. After the test, the check of the memory failure in `store/e2e` was corrected,
  because it relied on a number that often misses the pauses. The services, the failures, the fixes, the agent and the
  baseline are still the locked ones.
- It also compares the container images, and every new build makes new ones.

The tag `locked-test-v3` has the locked version.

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
reset each failure several times and take more than an hour. Add `-Dfailure=slow-query` to test only one failure:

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

The public page has browser tests of its own. They play every recorded round and need nothing running:

```powershell
npm --prefix ui run build:recorded
npm --prefix ui run test:recorded
```

GitHub runs these, the other tests of the page and those of the evaluation before it publishes the page.

## Work on the public page

This shows it on this computer at <http://localhost:4173/break-and-fix/>:

```powershell
npm --prefix ui ci
npm --prefix ui run build:recorded
npm --prefix ui run preview:recorded
```

`evals/record.py` recorded its nine rounds with the real model. It never replaces a recording.
After any new result, write the numbers of the page and the README again:

```powershell
python evals\public.py
```
