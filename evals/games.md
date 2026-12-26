# Rounds of the game

Written by `python evals/games.py` from the files in `evals/games`. Do not edit it by hand.

- There are two kinds. In the main story the visitor breaks the store, watches the agent and decides about its fix. In the game the visitor looks for the cause as well.
- The visitor and the agent choose from fixed lists, and the failure is one of three.
- "Right" means that both the cause and the service are right.
- The winner of a game is decided by the right cause and service, then the right fix, then speed.
- Rounds that were stopped, abandoned or failed are listed too.
- With the quick wait the agent sees the last 75 seconds, with the full wait the last 4 minutes. Older rounds without a wait had the full one.
- The two visitor rounds of the game of 25 December 2026 were played by the author, who built this and knew the possible failures. They do not show how a new visitor would do.
- The two visitor rounds of the main story of 26 December 2026 were also played by the author. The second one was stopped early.
- Test rounds were played by a program or by the author while building the page, or recorded for the public page. They say nothing about visitors.

## Main story: visitors

- Rounds: 2
- The visitor approved the agent's fix: 1 of 2
- The visitor declined it: 0 of 2
- A fix repaired the store: 1 of 2

The agent in these rounds:

- Rounds the agent played: 1
- Right cause and service: 1 of 1
- Right fix: 1 of 1
- Wrong with high confidence: 0 of 1
- Requests to the model: 5

| Time (UTC) | Failure | Wait | Outcome | Agent's cause | Right | Agent's fix | Right | Confidence | Seconds | Decision | Fixes tried | Repaired by | Model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261226-025508 | slow-query | quick | played | slow-database-queries | yes | end-blocking-sessions | yes | high | 9.6 | approved | end-blocking-sessions | end-blocking-sessions | gemini-3.5-flash-lite |
| 20261226-025922 | consumer-stopped | quick | stopped | - | - | - | - | - | - | - | - | - | - |

## Main story: test rounds

- Rounds: 12
- The visitor approved the agent's fix: 12 of 12
- The visitor declined it: 0 of 12
- A fix repaired the store: 10 of 12

The agent in these rounds:

- Rounds the agent played: 12
- Right cause and service: 11 of 12
- Right fix: 9 of 12
- Wrong with high confidence: 0 of 12
- Requests to the model: 50

| Time (UTC) | Failure | Wait | Outcome | Agent's cause | Right | Agent's fix | Right | Confidence | Seconds | Decision | Fixes tried | Repaired by | Model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261226-015405 | slow-query | quick | played | slow-database-queries | yes | end-blocking-sessions | yes | high | 8.3 | approved | end-blocking-sessions | end-blocking-sessions | gemini-3.5-flash-lite |
| 20261226-015807 | slow-query | quick | played | slow-database-queries | yes | refresh-stock-statistics | no | medium | 4.3 | approved | refresh-stock-statistics | - | gemini-3.5-flash-lite |
| 20261226-020129 | payment-errors | quick | played | payments-slow | no | renew-payments-connections | no | medium | 16.3 | approved | renew-payments-connections | - | gemini-3.5-flash-lite |
| 20261226-031938 | slow-query | quick | played | slow-database-queries | yes | end-blocking-sessions | yes | high | 11.8 | approved | end-blocking-sessions | end-blocking-sessions | gemini-3.5-flash-lite |
| 20261226-032306 | consumer-stopped | quick | played | consumer-stopped | yes | start-inventory-reader | yes | high | 26.6 | approved | start-inventory-reader | start-inventory-reader | gemini-3.5-flash-lite |
| 20261226-032644 | payment-errors | quick | played | payments-errors | yes | restore-payments-permissions | yes | high | 15.4 | approved | restore-payments-permissions | restore-payments-permissions | gemini-3.5-flash-lite |
| 20261226-033028 | consumer-stopped | quick | played | consumer-stopped | yes | start-inventory-reader | yes | high | 25.4 | approved | start-inventory-reader | start-inventory-reader | gemini-3.5-flash-lite |
| 20261226-164644 | payment-errors | quick | played | payments-errors | yes | restore-payments-permissions | yes | high | 4.9 | approved | restore-payments-permissions | restore-payments-permissions | gemini-3.5-flash-lite |
| 20261226-165029 | slow-query | quick | played | slow-database-queries | yes | refresh-stock-statistics | no | high | 17.3 | approved | refresh-stock-statistics, end-blocking-sessions | end-blocking-sessions | gemini-3.5-flash-lite |
| 20261226-165439 | payment-errors | quick | played | payments-errors | yes | restore-payments-permissions | yes | high | 17.0 | approved | restore-payments-permissions | restore-payments-permissions | gemini-3.5-flash-lite |
| 20261226-165825 | slow-query | quick | played | slow-database-queries | yes | end-blocking-sessions | yes | high | 5.7 | approved | end-blocking-sessions | end-blocking-sessions | gemini-3.5-flash-lite |
| 20261226-170153 | consumer-stopped | quick | played | consumer-stopped | yes | start-inventory-reader | yes | high | 5.6 | approved | start-inventory-reader | start-inventory-reader | gemini-3.5-flash-lite |

## Game: visitors

- Rounds started by visitors: 2
- Rounds with an answer: 2
- Right cause and service: 0 of 2
- Right fix: 0 of 2
- Won by the visitor: 0 of 2

The agent in these rounds:

- Rounds the agent played: 2
- Right cause and service: 2 of 2
- Right fix: 2 of 2
- Wrong with high confidence: 0 of 2
- Requests to the model: 8

| Time (UTC) | Failure | Outcome | Visitor's cause | Right | Fix right | Seconds | Agent's cause | Right | Fix right | Seconds | Winner | Fixes tried | Repaired by | Model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261225-233213 | consumer-stopped | played | slow-database-queries | no | no | 54.0 | consumer-stopped | yes | yes | 9.9 | agent | - | - | gemini-3.5-flash-lite |
| 20261225-234854 | consumer-stopped | played | payments-slow | no | no | 53.2 | consumer-stopped | yes | yes | 6.4 | agent | renew-orders-connections | - | gemini-3.5-flash-lite |

## Game: test rounds

- Rounds: 3

The agent in these rounds:

- Rounds the agent played: 3
- Right cause and service: 2 of 3
- Right fix: 1 of 3
- Wrong with high confidence: 1 of 3
- Requests to the model: 12

| Time (UTC) | Failure | Outcome | Visitor's cause | Right | Fix right | Seconds | Agent's cause | Right | Fix right | Seconds | Winner | Fixes tried | Repaired by | Model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261225-221826 | slow-query | played | slow-database-queries | yes | yes | 3.0 | slow-database-queries | yes | no | 24.0 | visitor | end-blocking-sessions | end-blocking-sessions | gemini-3.5-flash-lite |
| 20261225-222437 | consumer-stopped | played | consumer-stopped | yes | yes | 3.0 | connection-pool-exhausted | no | no | 3.8 | visitor | start-inventory-reader | start-inventory-reader | gemini-3.5-flash-lite |
| 20261225-223006 | payment-errors | played | payments-errors | yes | yes | 3.1 | payments-errors | yes | yes | 10.4 | visitor | restore-payments-permissions | restore-payments-permissions | gemini-3.5-flash-lite |
