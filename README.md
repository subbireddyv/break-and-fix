# Break and Fix

A small online store that will be broken on purpose, so that a visitor and an AI
agent can both look for the cause. The store and its monitoring exist so far. The
failures, the agent and the game page are not built yet.

## What it does

You place an order over HTTP. Three services handle it by passing messages
through Kafka:

- `orders` accepts the order and tracks its status
- `inventory` reserves stock, and releases it if the payment is declined
- `payments` makes a simulated charge; no real payment provider is called

The order ends as `CONFIRMED` or `REJECTED`.

## Requirements

- Docker Desktop with at least 6 GB of memory. The containers are limited to about
  4.8 GB in total.
- Java 21, only to run the tests
- Free ports: 3000, 3100, 3200, 5432, 8081, 8082, 8083, 9090 and 9092

## Run it

Run all commands in PowerShell from this folder.

Start the store:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build --detach --wait
docker compose ps
```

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

## Test it

The tests run against the started store. Some of them stop containers or make a
service fail for a few seconds, so do not use the store while they run. Change the path if your Java 21
is somewhere else. The setting lasts until you close the window.

```powershell
$env:JAVA_HOME = 'C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot'
.\store\mvnw.cmd -f store\pom.xml test
```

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
- Tests add their own products and orders to the database and leave them there.
