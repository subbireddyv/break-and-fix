# Break and Fix

[![An order is stuck in the store and orders pile up at Inventory](ui/recorded/public/preview.png)](https://subbireddyv.github.io/break-and-fix/)

**Watch it: <https://subbireddyv.github.io/break-and-fix/>**

A small online store is broken on purpose, and nobody says how. An AI agent reads its logs, metrics
and traces, says what it thinks is wrong and suggests a fix. A person approves or declines the fix,
and then the page shows whether the agent was right.

The public page replays recorded rounds. Nothing in it is live. The full version, with a live store
and a live agent, runs on one laptop. It also has a game: find the failure before the agent does.
**Want to try it on your own laptop? [Follow these steps](#run-it).**

New here? Read the [project document](docs/Break-and-Fix-Project-Document.pdf) or look through the
[presentation](docs/Break-and-Fix-Presentation.pdf). Both explain the project in simple words, with the
results of the locked test.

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
- **Failures**: the page and the game use three: a slow database query, a payments service that returns errors, and a
  stopped Kafka consumer. Five more were made for the locked test and can be started from the command line. Each one can
  be repeated, ends by itself and is always reset.
- **Agent**: a Python program that gives Gemini read-only tools, at most 10 requests per round and fixed
  lists of causes and fixes. It is not told which failure runs. Its quotes are checked against the data.
- **Fixes**: they run in another container. The server refuses a fix that nobody approved.

[docs/architecture.md](docs/architecture.md) has the details and [docs/decisions.md](docs/decisions.md) the
reasons. [docs/failures.md](docs/failures.md) explains each failure and gives the answers.
[docs/words.md](docs/words.md) explains the technical words in simple English.

## Results

The locked test in one picture, drawn from the table in [evals/final.md](evals/final.md#five-new-failures):

![Runs of the locked test with the right cause. AI agent: pool-exhausted 3 of 3, bad-message 1 of 3, payments-slow 2 of 3, wrong-setting 0 of 3, memory-pressure 1 of 3, together 7 of 15. Fixed rules: 3 of 3 for every failure, together 15 of 15.](docs/locked-test.svg)

<!-- results: written by evals/public.py -->
### The locked test, on five new failures

The agent with `gemini-3.5-flash-lite` was [locked](evals/lock.json) and then tested on five failures that it had never seen. A small
program with fixed rules got the same data, the same tools and the same lists.

| | AI agent | Fixed rules |
|---|---|---|
| Right cause | 7 of 15 | 15 of 15 |
| Right fix | 7 of 15 | 15 of 15 |
| Wrong cause with high confidence | 4 | 0 |
| Not sure | 3 | 0 |
| No answer | 0 | 0 |
| Healthy store: said that nothing is wrong | 3 of 3 | 3 of 3 |

**The fixed rules did better than the AI agent.** But their author knew which failures were planned. So this does not show
how fixed rules would do on a problem that nobody expected.

What this shows:

- **The agent often did not look in the right place.** In 5 of the 8 runs in which it missed the cause, it never opened the data that shows it.
- **It repeated itself.** In these 8 runs, 13 of its 96 checks asked again for data that it already had.
- Both were counted after the test, to understand the misses. They were not part of the locked rules.

[evals/final.md](evals/final.md) lists every run and everything that did not go as planned.

### Older results, on the first three failures

The agent was improved on these three failures after its first results. So this is not an independent test, and the numbers
cannot be compared with the ones above. The page and the game still use only these three failures.

All older runs of the agent with `gemini-3.5-flash-lite`:

| Runs | Right cause | Right fix | High confidence, wrong cause | High confidence, wrong fix | Not sure or no answer |
|---|---|---|---|---|---|
| The nine recorded rounds | 9 of 9 | 8 of 9 | 0 | 1 | 0 |
| Earlier rounds on the page | 7 of 10 | 5 of 10 | 1 | 2 | 1 |
| Agent version 2, without the page | 9 of 9 | 6 of 9 | 0 | 3 | 0 |
| Agent version 1, without the page | 7 of 9 | 5 of 9 | 0 | 2 | 2 |
| Healthy store, nothing to find | 1 of 4 | - | 1 | - | 0 |
| Slow queries with false orders in the logs | 1 of 3 | 0 of 3 | 0 | 1 | 2 |
<!-- end of results -->

All of these are few runs. [evals/summary.md](evals/summary.md) and [evals/games.md](evals/games.md) list every older run,
also the wrong and the stopped ones.

## Questions and answers

**Is it live?** The public page is not. It replays nine recorded rounds. The full version on a laptop is live: the store
really breaks and the agent really asks the model.

**Does the AI know the answer?** No. It always gets the same complaint, also when the store is healthy. It cannot reach the
program that breaks the store. But it picks from [fixed lists](docs/decisions.md#answers-come-from-fixed-lists) of causes and
fixes, and that is easier than finding a cause without a list.

**Can the AI change the store?** No. It can only read and suggest. A fix runs in another container, after an approval. In the
page and the game a person approves. In the recorded rounds and the locked test a script did it.

**Did the AI lose against the fixed rules?** Yes. In the locked test the agent found 7 of 15 causes and the rules found all 15.

**What does that mean?** For these five failures, simple rules were the better tool. It does not show that rules are always
better: their author knew which failures were planned. It also does not show how other models would do, because only one was
tested there, with three runs for each failure.

**What happened when the AI did not find the cause?** This was so in 8 of the 15 runs. In 4 of them it gave a wrong answer
with high confidence, and in 1 a wrong answer with low confidence. The other 3 count as "not sure". In 2 of these 3 the model
did name an answer, but gave no evidence that is in the data, so the program did not accept it. High confidence alone is
therefore no reason to approve a fix. [evals/final.md](evals/final.md) lists every run.
[docs/lessons.md](docs/lessons.md) says what the test taught, and [docs/missed-runs.md](docs/missed-runs.md) explains
missed runs step by step.

## Run it

You do not need to install anything to [watch the recorded rounds](https://subbireddyv.github.io/break-and-fix/).
Follow these steps to run the full version, with the live store and the live agent, on your own laptop.

You need:

- Windows with [Docker Desktop](https://www.docker.com/products/docker-desktop/). Java, Python and Node.js are not
  needed, because everything runs in containers. macOS and Linux should work too, but were not tested.
- At least 6 GB of memory for Docker, so a laptop with 16 GB is a good choice. The containers are limited to about
  5.3 GB in total.
- Some gigabytes of free disk space, and internet for the first start
- A free Gemini API key. Without a key the page works, but the agent gives no answer.
- Free ports: 3000, 3100, 3200, 5432, 8080, 8081, 8082, 8083, 9090 and 9092

### 1. Install Docker Desktop

Install it, start it and wait until it says that the engine is running. This command must print a version
for the client and for the server:

```powershell
docker version
```

### 2. Download the project

With [Git](https://git-scm.com/downloads), in PowerShell:

```powershell
git clone https://github.com/subbireddyv/break-and-fix.git
cd break-and-fix
```

Without Git: click **Code**, then **Download ZIP** at the top of this page. Unpack the file and open PowerShell in the
folder that contains `compose.yaml`.

### 3. Add your key

Create a free key at <https://aistudio.google.com/apikey>. Then make your own settings file and open it:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Write the key directly after `LLM_API_KEY=`, without spaces or quotes, and save the file. Leave the other lines as they
are. Git ignores `.env`, so the key stays on your laptop. Never share this file.

On macOS or Linux, use `cp .env.example .env` and any text editor.

Google may use what is sent on the free tier to improve its products. The agent sends only the pretend data of this
store.

### 4. Start it

```powershell
docker compose up --build --detach --wait
```

The first start downloads and builds everything, so it can take a while. Later starts are much faster. When the command is
finished, open <http://localhost:8080>.

### If something does not work

| Problem | What to do |
|---|---|
| "Failed to connect to the docker API" or "Cannot connect to the Docker daemon" | Start Docker Desktop and wait until the engine is running |
| "Port is already allocated" or "bind" | Another program uses one of the ports above. Close it and start again |
| A container stops or is "unhealthy" | Often Docker has too little memory. Give it at least 6 GB, then start again |
| The page works, but the agent gives no answer | Check the key in `.env`, then run the command of step 4 again. The free limit may also be used up for now |
| Something else | `docker compose ps` lists the containers. `docker compose logs --tail 50 agent` shows the last lines of one of them |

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

To get a newer version later, run `git pull` in the project folder and then the command of step 4 again.

### More

[docs/running.md](docs/running.md) shows how to use the store and the agent from the command line, watch the
dashboard, start a failure by hand and run the tests.

## Known limits

- There are eight failures, and the page and the game use only the first three. The agent picks its answer from fixed
  lists. That is easier than finding a new problem in a real system.
- A small program with fixed rules did better than the agent in the locked test.
- The response time that the store measures itself often misses the pauses of a service that is short of memory. So in the
  locked memory runs this clue came and went. The memory metrics showed the problem clearly in all three runs.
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
