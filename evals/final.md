# The locked test

Written by `python evals/final_test.py report` from the files in `evals/final`. Do not edit it by hand.

- The agent, the baseline, the lists and the order of the runs were locked in `evals/lock.json` before the first run.
  The model had never seen these five failures. None of these runs is part of the older results.
- The baseline is a program with fixed rules. It gets the same minutes of data, the same tools and the same lists, and
  never calls a model. Its rules were committed before any of the new failures was tried.
- It is still not an independent test. The same people chose the failures, the metrics and the rules.
- The names of some new fixes are close to the names of their causes. So finding the right fix is easier here than for
  the slow database of the older runs, where the agent often chose the wrong one.
- "Right cause" means that both the cause and the service are right.
- A run counts from the moment the agent has started. If the model or its free limit stops it, it counts as "no answer".
- A script approved the fix of the agent. The baseline only names a fix, so "repaired" exists only for the agent. It means
  that orders move again, that the cause is gone and that the failure had not reached its time limit.

Model: `gemini-3.5-flash-lite`. Instructions: `ede8de06`. Locked at 2026-12-26T22:02:41+00:00. Runs so far: 18 of 18.

## Five new failures

|  | Right cause | Right fix | Not sure | No answer | Wrong with high confidence |
|---|---|---|---|---|---|
| Agent | 7 of 15 | 7 of 15 | 3 | 0 | 4 |
| Baseline | 15 of 15 | 15 of 15 | 0 | 0 | 0 |

Repaired by the agent's fix: 7 of 15

| Failure | Agent: cause | Agent: fix | Baseline: cause | Baseline: fix |
|---|---|---|---|---|
| pool-exhausted | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| bad-message | 1 of 3 | 1 of 3 | 3 of 3 | 3 of 3 |
| payments-slow | 2 of 3 | 2 of 3 | 3 of 3 | 3 of 3 |
| wrong-setting | 0 of 3 | 0 of 3 | 3 of 3 | 3 of 3 |
| memory-pressure | 1 of 3 | 1 of 3 | 3 of 3 | 3 of 3 |

## Healthy store, reported apart

|  | Right cause | Right fix | Not sure | No answer | Wrong with high confidence |
|---|---|---|---|---|---|
| Agent | 3 of 3 | 3 of 3 | 0 | 0 | 0 |
| Baseline | 3 of 3 | 3 of 3 | 0 | 0 | 0 |

## Every run

| Run | Time (UTC) | Agent's cause | Service | Fix | Confidence | Repaired | Requests | Seconds | Baseline's cause | Service | Fix | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-payments-slow | 2026-12-27 01:14 | payments-slow | payments | use-backup-card-provider | high | yes | 6 | 17.4 | payments-slow | payments | use-backup-card-provider | high |
| 02-bad-message | 2026-12-27 01:19 | malformed-message | orders | skip-unreadable-message | high | yes | 4 | 11.2 | malformed-message | orders | skip-unreadable-message | high |
| 03-healthy | 2026-12-27 01:24 | no-problem | none | none | high | - | 3 | 8.4 | no-problem | none | none | high |
| 04-memory-pressure | 2026-12-27 01:29 | memory-pressure | orders | restart-orders | high | yes | 5 | 17.4 | memory-pressure | orders | restart-orders | high |
| 05-pool-exhausted | 2026-12-27 01:32 | connection-pool-exhausted | inventory | renew-inventory-connections | high | yes | 4 | 7.0 | connection-pool-exhausted | inventory | renew-inventory-connections | high |
| 06-wrong-setting | 2026-12-27 01:37 | not-sure | not-sure | none | low | no | 5 | 10.4 | wrong-configuration | payments | reset-service-settings | high |
| 07-healthy | 2026-12-27 01:42 | no-problem | none | none | high | - | 4 | 5.6 | no-problem | none | none | high |
| 08-memory-pressure | 2026-12-27 01:47 | not-sure | none | none | low | no | 4 | 10.9 | memory-pressure | orders | restart-orders | high |
| 09-pool-exhausted | 2026-12-27 01:49 | connection-pool-exhausted | inventory | renew-inventory-connections | high | yes | 4 | 4.7 | connection-pool-exhausted | inventory | renew-inventory-connections | high |
| 10-bad-message | 2026-12-27 01:54 | not-sure | not-sure | none | low | no | 4 | 3.7 | malformed-message | orders | skip-unreadable-message | high |
| 11-payments-slow | 2026-12-27 01:59 | connection-pool-exhausted | payments | renew-payments-connections | high | no | 5 | 7.4 | payments-slow | payments | use-backup-card-provider | high |
| 12-wrong-setting | 2026-12-27 02:06 | consumer-stopped | inventory | start-inventory-reader | low | no | 5 | 12.3 | wrong-configuration | payments | reset-service-settings | high |
| 13-pool-exhausted | 2026-12-27 02:12 | connection-pool-exhausted | inventory | renew-inventory-connections | high | yes | 4 | 8.4 | connection-pool-exhausted | inventory | renew-inventory-connections | high |
| 14-memory-pressure | 2026-12-27 02:18 | no-problem | none | none | high | no | 6 | 10.2 | memory-pressure | orders | restart-orders | high |
| 15-wrong-setting | 2026-12-27 02:23 | payments-slow | payments | use-backup-card-provider | high | no | 7 | 23.3 | wrong-configuration | payments | reset-service-settings | high |
| 16-bad-message | 2026-12-27 16:44 | consumer-stopped | orders | restart-orders | high | no | 4 | 9.7 | malformed-message | orders | skip-unreadable-message | high |
| 17-payments-slow | 2026-12-27 16:48 | payments-slow | payments | use-backup-card-provider | high | yes | 6 | 19.1 | payments-slow | payments | use-backup-card-provider | high |
| 18-healthy | 2026-12-27 16:53 | no-problem | none | none | high | - | 4 | 11.6 | no-problem | none | none | high |

## Not counted

Attempts that ended before the agent started, and the one run on an old failure that showed whether the model accepts the locked tools.

| Run | Time (UTC) | Agent's cause | Service | Fix | Confidence | Repaired | Requests | Seconds | Baseline's cause | Service | Fix | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16-bad-message-not-started-1 | 2026-12-27 16:41 | no answer | - | - | - | - | - | - | no answer | - | - | - |
| payment-errors | 2026-12-27 01:08 | not-sure | not-sure | none | low | no | 4 | 9.7 | payments-errors | payments | restore-payments-permissions | high |

## What did not go as planned

- 06-wrong-setting: The model answered `payments-slow` for `payments` with medium confidence, but gave no evidence that is in the tool results. So the answer became `not-sure`.
- 10-bad-message: The model answered `no-problem` for `none` with high confidence, but gave no evidence that is in the tool results. So the answer became `not-sure`.
- 12-wrong-setting: The agent asked again after a problem with the model: The model answered 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.
- 15-wrong-setting: The agent asked again after a problem with the model: The model answered 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.
- 16-bad-message-not-started-1: The attempt ended before the agent started. The runner was interrupted and could not save a reason.
- 17-payments-slow: The agent asked again after a problem with the model: The model answered 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.
- payment-errors: The agent asked again after a problem with the model: The model answered 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.
- payment-errors: The model answered `no-problem` for `none` with high confidence, but gave no evidence that is in the tool results. So the answer became `not-sure`.
