# Missed runs, step by step

In the [locked test](../evals/final.md) the agent did not find the cause in 8 of 15 runs. This page explains these runs one
by one, from the saved files in `evals/final`. The names of the failures are the answers, so play first if you want to play.

Explained so far: 1 of 8.

## Run 14: `memory-pressure`

**What was broken:** nine tenths of the heap of `orders` were filled. So the service stood still again and again to free memory.

**What the agent answered:** nothing is wrong (`no-problem`), with high confidence. That was wrong.

**What the fixed rules answered:** `memory-pressure` in `orders`, with the right fix `restart-orders`.

### What the agent read

It used all 12 checks that a run allows:

| Check | What it showed for `orders` |
|---|---|
| Response time | About 0.005 seconds, then between 0.31 and 0.35 seconds in the last four values |
| Handling time of messages | From about 0.003 to about 0.008 seconds. Still fast |
| Messages waiting in Kafka | None at the end |
| Database connections in use, read twice | At most 3 |
| Messages waiting in the outbox | At most 1 |
| Threads waiting for a connection, lock waits, query time | Normal |
| Newest log lines | Orders were still confirmed |
| Warnings, errors | None |

### What it did not open

It never read `memory_used` or `memory_cleaning_time`. The rules read both, for the same minutes:

| Time (UTC) | Memory used by `orders` | Share of the time spent on freeing memory |
|---|---|---|
| 02:22:04 | 44.26 MB | 0.00016 |
| 02:22:14 | 144.8 MB | 0.06404 |
| 02:22:24 | 145 MB | 0.416 |
| 02:22:34 | 144.7 MB | 0.7678 |
| 02:22:44 | 144.9 MB | 0.8875 |
| 02:22:54 | 144.8 MB | 0.893 |

At the end `orders` stood still for about 89 percent of the time. The rules call more than 5 percent a problem.

### Why it was missed

- The very first check had a clue: the response time became more than 50 times longer. The answer does not mention it.
- The agent looked for orders that stop. Here all orders still finished, only later, so logs and queues looked healthy.
- One check was used twice for the same data. One look at the memory would have fitted in its place.
- One quote in the answer is real but described wrongly. It is the line of the database connections in use, and the
  agent calls it "Waiting Kafka messages". The program checks that a quote exists, not what the agent says about it.

Source: [evals/final/14-memory-pressure.json](../evals/final/14-memory-pressure.json)
