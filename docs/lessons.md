# What the locked test taught

The [locked test](../evals/final.md) had 15 runs with five new failures. The agent found the cause in 7 of them, and a program
with fixed rules in all 15. These are the lessons. The counts come from the files in `evals/final` and were made after the
test, to understand it. With so few runs they are hints, not proof.

## 1. The agent often did not open the right data

In 5 of the 8 missed runs it never read a metric that shows the cause (runs 6, 8, 12, 14 and 15). In the other three it
did, and still drew the wrong conclusion (runs 10, 11 and 16). So there are two different problems: where it looks, and how it reads.

Two metrics were not opened in any run: `outbox_check_interval`, which shows the wrong setting, and `memory_cleaning_time`,
which shows best that a service is short of memory. The agent missed all three runs with the wrong setting. The fixed rules
read both metrics every time.

## 2. The number of checks was a real limit

A run allows 12 checks. All 8 missed runs used all 12, and 13 of these 96 checks asked again for data that the agent
already had. The fixed rules also use 12 checks, but each one is different.

## 3. High confidence did not mean right

4 of the 8 missed runs had a wrong answer with high confidence. This is why a person has to approve a fix.

## 4. A real quote can still support a wrong answer

The program removes quotes that are not in the data. It cannot tell whether the agent understood them.
[Run 14](missed-runs.md#run-14-memory-pressure) is an example.

## 5. A simple baseline is worth the work

Without the fixed rules, 7 of 15 would be hard to judge. With them it is clear that the data was enough to find every cause.
But the author of the rules knew which failures were planned, so this does not show how rules would do on a surprise.

## What was not changed

The agent was not improved after this test. Every change would need a new locked test with failures that it has not seen,
because these five are now known.
