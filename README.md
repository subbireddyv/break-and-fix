# Break and Fix

[![An order is stuck in the store and orders pile up at Inventory](ui/recorded/public/preview.png)](https://subbireddyv.github.io/break-and-fix/)

**Watch it: <https://subbireddyv.github.io/break-and-fix/>**

A small online store is broken on purpose, and nobody says how. An AI agent reads its logs, metrics
and traces, says what it thinks is wrong and suggests a fix. A person approves or declines the fix,
and then the page shows whether the agent was right.

The public page replays recorded rounds. Nothing in it is live. The full version, with a live store
and a live agent, runs on one laptop. It also has a game: find the failure before the agent does.

New here? Read the [project document](docs/Break-and-Fix-Project-Document.pdf) or look through the
[presentation](docs/Break-and-Fix-Presentation.pdf). Both explain the project in simple words.

## How it works

```mermaid
flowchart LR
  shop[Page] --> game[Game]
  game --> controls[Failure controls]
  controls --> store
  subgraph store[Store]
    orders --> kafka[(Kafka)] --> inventory & payments
  end
  store --> monitoring[Prometheus, Loki, Tempo]
  monitoring -->|read only| agent[AI agent]
  agent -->|suggests a fix| game
  game -->|approved by a person| fixes[Fixed list of fixes]
  fixes --> store
```

- **Store**: three services in Java 21 and Spring Boot 4 pass each order on through Kafka and keep it in
  PostgreSQL. Each writes its data and its message in one transaction, so a service that stops in between loses no message.
- **Failures**: a slow database query, a payments service that returns errors, and a stopped Kafka
  consumer. Each one can be repeated, ends by itself and is always reset.
- **Agent**: a Python program that gives Gemini read-only tools, at most 10 requests per round and fixed
  lists of causes and fixes. It is not told which failure runs. Its quotes are checked against the data.
- **Fixes**: they run in another container. The server refuses a fix that nobody approved.

[docs/architecture.md](docs/architecture.md) has the details and [docs/decisions.md](docs/decisions.md) the
reasons. [docs/failures.md](docs/failures.md) explains each failure and gives the answers.

## Results

<!-- results: written by evals/public.py -->
All saved runs of the agent with `gemini-3.5-flash-lite`:

| Runs | Right cause | Right fix | High confidence, wrong cause | High confidence, wrong fix | Not sure or no answer |
|---|---|---|---|---|---|
| The nine recorded rounds | 9 of 9 | 8 of 9 | 0 | 1 | 0 |
| Earlier rounds on the page | 7 of 10 | 5 of 10 | 1 | 2 | 1 |
| Agent version 2, without the page | 9 of 9 | 6 of 9 | 0 | 3 | 0 |
| Agent version 1, without the page | 7 of 9 | 5 of 9 | 0 | 2 | 2 |
| Healthy store, nothing to find | 1 of 4 | - | 1 | - | 0 |
| Slow queries with false orders in the logs | 1 of 3 | 0 of 3 | 0 | 1 | 2 |
<!-- end of results -->

- These are few runs, and the agent was improved on the same three failures. This is not an independent test.
- [evals/summary.md](evals/summary.md) and [evals/games.md](evals/games.md) list every run, also the wrong and the
  stopped ones.

## Run it

You need:

- Docker Desktop with at least 6 GB of memory. The containers are limited to about
  5.3 GB in total.
- A free Gemini API key. The free tier is enough. Without a key the page works, but the
  agent gives no answer.
- Free ports: 3000, 3100, 3200, 5432, 8080, 8081, 8082, 8083, 9090 and 9092

Run all commands in PowerShell from this folder.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build --detach --wait
```

Put the key into `.env` as `LLM_API_KEY` between the first and the second line, or run the second line again
afterwards. Then open <http://localhost:8080>. Google may use what is sent on the free tier to improve its
products, so the agent sends only the pretend data of this store.

### Use the page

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

### Stop it

```powershell
docker compose down
```

This keeps the orders and the monitoring data. To delete all stored data as well:

```powershell
docker compose down --volumes
```

### More

[docs/running.md](docs/running.md) shows how to use the store and the agent from the command line, watch the
dashboard, start a failure by hand and run the tests.

## Known limits

- There are three failures so far, and the agent picks its answer from fixed lists. That is easier than finding
  a new problem in a real system.
- The agent sometimes names a problem in a store that works. The results above count these runs.
- In a slow database it often finds the cause and suggests the wrong fix.
- There is no login. Ports are open only to the local machine.
- One round runs at a time. Whoever can use this computer can also read the answer with the
  `faults` command or in `docs/failures.md`. The game hides it only from the page.
- The evidence is checked for being real, not for proving the cause. The agent sometimes
  mixes up results: it quotes a real value of one metric and describes it as another. The
  check does not notice this.
- The public page can only show what was recorded. If you choose something else, it says so.

[docs/architecture.md](docs/architecture.md#limits) lists the smaller ones.

## License

[MIT](LICENSE). The font Overpass has its own license, the [SIL Open Font License](ui/src/fonts/OFL.txt).
