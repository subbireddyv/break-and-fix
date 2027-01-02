# Missed runs, step by step

In the [locked test](../evals/final.md) the agent did not find the cause in 8 of 15 runs. This page explains these runs one
by one, from the saved files in `evals/final`. The names of the failures are the answers, so play first if you want to play.

Explained so far: 4 of 8.

## Run 6: `wrong-setting`

**What was broken:** `payments` looked for messages to send every 200 seconds instead of every 200 milliseconds. So orders
were paid, but `orders` did not hear about it in time.

**What the agent answered:** not sure. The model itself had named `payments-slow` in `payments`, with medium confidence, but
the program did not accept its quote. The named cause was wrong too.

**What the fixed rules answered:** `wrong-configuration` in `payments`, with the right fix `reset-service-settings`.

### What the agent read

It used all 12 checks that a run allows:

| Check | What it showed |
|---|---|
| Messages waiting in the outbox | `payments`: 3, 13, 23, 33 and 43 in the last five values. The other two services: at most 1 |
| Messages handled per second | `payments` stayed at about 1. `orders` fell from 1 to 0 |
| Handling time of messages | `payments` never needed more than about 0.005 seconds |
| Messages waiting in Kafka, read twice | At most 1 |
| Failed messages, read twice | None |
| Response time, Kafka readers, threads waiting for a connection, lock waits | Normal |
| Log lines with errors | None |

### What it did not open

It never read `outbox_check_interval`, the time between two looks into the outbox. The rules read it for the same minutes:

| Time (UTC) | `payments` | `orders` and `inventory` | Messages in the outbox of `payments` |
|---|---|---|---|
| 01:41:21 | 0.2 seconds | 0.2 seconds | 0 |
| 01:41:31 | 200 seconds | 0.2 seconds | 3 |
| 01:41:41 | 200 seconds | 0.2 seconds | 13 |
| 01:42:11 | 200 seconds | 0.2 seconds | 43 |

The rules report a wrong setting when one service waits more than 5 times as long as the shortest of the three.

### Why it was missed

- The agent found the right place, the outbox of `payments`, but not the reason. Its explanation says that `payments` is
  "processing and sending messages slowly". The first half does not fit its own second check: the handling time was normal.
- Two of the 12 checks asked again for the same data. One look at the interval would have fitted in their place.
- The quote was almost right. The model copied the outbox line with 25 values and wrote 0 for two of them, at 01:39:01 and
  01:39:21, where the data says 1. The five values that matter were correct.
- The program accepts a quote only if every value in it is real. This was the only quote, so the answer became "not sure".
  That did not cost a right answer. It kept a wrong cause and a wrong fix from being suggested.

Source: [evals/final/06-wrong-setting.json](../evals/final/06-wrong-setting.json)

## Run 8: `memory-pressure`

**What was broken:** the same as in [run 14](#run-14-memory-pressure). Nine tenths of the heap of `orders` were filled, so the
service stood still again and again to free memory.

**What the agent answered:** not sure, with low confidence. This was the model's own answer. In runs 6 and 10 the program
turned another answer into "not sure".

**What the fixed rules answered:** `memory-pressure` in `orders`, with the right fix `restart-orders`.

### What the agent read

It used all 12 checks that a run allows:

| Check | What it showed for `orders` |
|---|---|
| Response time | Below 0.016 seconds in 24 values, then 0.3087 seconds in the last one |
| Handling time of messages | From about 0.003 to about 0.008 seconds. Still fast |
| Messages waiting in Kafka, read twice | 0, and 1 in the last value |
| Database connections in use, read twice, and their limit | At most 1 of 10 |
| Messages waiting in the outbox | At most 1 |
| Lock waits | None |
| Failed messages | No line for `orders`. The other two services: 0 |
| Newest log lines | Orders finished 0.6 to 0.7 seconds after they were placed |
| Log lines with errors | None |

### What it did not open

It never read `memory_used` or `memory_cleaning_time`. The rules read both. The last column is what the agent saw:

| Time (UTC) | Memory used by `orders` | Share of the time spent on freeing memory | Response time of `orders` |
|---|---|---|---|
| 01:48:20 | 34.42 MB | 0.00016 | 0.007515 seconds |
| 01:48:30 | 145.4 MB | 0.1704 | 0.01202 seconds |
| 01:48:40 | 145 MB | 0.466 | 0.01388 seconds |
| 01:48:50 | 145.1 MB | 0.7471 | 0.01484 seconds |
| 01:49:00 | 144.8 MB | 0.8787 | 0.01533 seconds |
| 01:49:10 | 145 MB | 0.8792 | 0.3087 seconds |

The memory showed the problem 40 seconds before the response time jumped. The rules call more than 5 percent of the time a
problem, and the value was already 17 percent at 01:48:30.

### Why it was missed

- The agent saw the jump and quoted it correctly, but called it "a slight increase". The last value is about 20 times the
  value before it.
- It also called the handling time of messages in `orders` "stable". It was low, but it almost tripled in the last five values.
- The jump was in only one of 25 values, so the sign was weaker than in [run 4](../evals/final/04-memory-pressure.json), with
  the same failure. There the response time was above 0.3 seconds in three of the last four values. The agent read
  `memory_used` as its tenth check and found the cause.
- Two of the 12 checks asked again for the same data. One look at the memory would have fitted in their place.
- "Not sure" was the honest answer for what the agent had read. It did not find the cause, but it also did not suggest a
  wrong fix.

Source: [evals/final/08-memory-pressure.json](../evals/final/08-memory-pressure.json)

## Run 10: `bad-message`

**What was broken:** a message from `payments` to `orders` was cut off in the middle. `orders` could not read it and tried it
again and again, so the messages behind it had to wait.

**What the agent answered:** not sure. The model itself had said that nothing is wrong (`no-problem`), with high confidence,
but it gave no quote at all, and the program does not accept an answer without one. That answer was wrong too.

**What the fixed rules answered:** `malformed-message` in `orders`, with the right fix `skip-unreadable-message`.

### What the agent read

It used all 12 checks that a run allows:

| Check | What it showed |
|---|---|
| Messages waiting in Kafka, read twice | `orders`: 5, 14, 23, 32 and 41 in the last five values. The other two services: 0 |
| Failed attempts to handle a message, per second | `orders`: 0.4504, 0.7838, 1 and 1 in the last four values. The other two services: 0 |
| Response time | Between 0.005 and 0.007 seconds |
| Handling time of messages | `orders` needed about 0.002 seconds at the end |
| Database connections in use, read twice, and their limit | At most 1 of 10 |
| Messages waiting in the outbox | At most 1 |
| Threads waiting for a connection, lock waits, query time | Normal |

### What it did not open

It never opened the logs. The rules did, and the newest warning names the problem:

| Time (UTC) | Service | Log line, shortened |
|---|---|---|
| 01:59:19.759 | `orders` | Attempt 45 to handle payment-approved [...] failed, will retry: Unexpected end-of-input |
| 01:59:20.763 | `orders` | Attempt 46 to handle payment-approved [...] failed, will retry: Unexpected end-of-input |

The rules name this cause when a service has failed attempts and also a warning about a message that it cannot read.

### Why it was missed

- The agent had two clear signs of a problem in its second and third check: a growing queue and failed attempts, both in
  `orders`. Its explanation says "The store works normally and orders finish in the usual time" and mentions neither.
- The checks that looked normal could not show this failure. The response time ends when an order is saved, before the
  payment. The handling time was short because an attempt that fails at once is short too.
- Two of the 12 checks asked again for the same data. One look at the logs would have fitted in their place.
- In [run 2](../evals/final/02-bad-message.json), with the same failure, the agent saw the same two signs, then opened the
  logs of `orders` and found the cause. In run 10 it used all its checks on metrics.
- The program did not repair the answer, but it stopped a wrong "nothing is wrong" with high confidence.

Source: [evals/final/10-bad-message.json](../evals/final/10-bad-message.json)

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
