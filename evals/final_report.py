"""Writes evals/final.md from the saved runs of the locked test, so that no number is typed by hand."""

import json
from pathlib import Path

import final_test as final

EVALS = Path(__file__).resolve().parent

INTRODUCTION = """# The locked test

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
"""


def of(right, total):
    return f"{right} of {total}"


def row(cells):
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def table(header, rows):
    return [row(header), "|" + "---|" * len(header), *map(row, rows)]


def counts(runs, who):
    scores = [final.score(answers_of(one), one["failure"], one[who]) for one in runs]
    total = len(runs)
    return [
        of(sum(s["cause_right"] for s in scores), total),
        of(sum(s["fix_right"] for s in scores), total),
        sum(s["result"] == "not-sure" for s in scores),
        sum(s["result"] == "no-answer" for s in scores),
        sum(s["sure_but_wrong"] for s in scores),
    ]


def answers_of(one):
    return final.ANSWERS if one["failure"] in final.ANSWERS else final.evaluation.ANSWERS


def described(record):
    answer = (record or {}).get("answer")
    if not answer:
        return ["no answer", "-", "-", "-"]
    return [answer["cause"], answer["service"], answer["fix"], answer["confidence"]]


def one_row(name, one):
    run = one["run"] or {}
    repaired = {True: "yes", False: "no", None: "-"}[one.get("repaired")]
    return [name.removesuffix(".json"), one["started_at"][:16].replace("T", " "), *described(run), repaired,
            run.get("requests", "-"), run.get("seconds", "-"), *described(one["baseline"])]


def section(title, runs):
    lines = ["", f"## {title}", ""]
    if not runs:
        return [*lines, "No runs yet."]
    header = ["", "Right cause", "Right fix", "Not sure", "No answer", "Wrong with high confidence"]
    lines += table(header, [["Agent", *counts(runs.values(), "run")], ["Baseline", *counts(runs.values(), "baseline")]])
    broken = [one for one in runs.values() if one["failure"] != final.HEALTHY]
    if broken:
        lines += ["", f"Repaired by the agent's fix: {of(sum(bool(o.get('repaired')) for o in broken), len(broken))}"]
    return lines


def render(results, checks, lock):
    counted = {name: one for name, one in results.items() if one["agent_started"]}
    failures = {name: one for name, one in counted.items() if one["failure"] != final.HEALTHY}
    healthy = {name: one for name, one in counted.items() if one["failure"] == final.HEALTHY}
    lines = [INTRODUCTION, f"Model: `{lock['model']}`. Instructions: `{lock['instructions_version']}`. Locked at {lock['locked_at']}. "
             f"Runs so far: {len(counted)} of {len(lock['order'])}."]
    lines += section("Five new failures", failures)
    if failures:
        by_failure = []
        for name in [name for name in final.ANSWERS if name != final.HEALTHY]:
            runs = [one for one in failures.values() if one["failure"] == name]
            by_failure.append([name, *counts(runs, "run")[:2], *counts(runs, "baseline")[:2]])
        lines += ["", *table(["Failure", "Agent: cause", "Agent: fix", "Baseline: cause", "Baseline: fix"], by_failure)]
    lines += section("Healthy store, reported apart", healthy)
    header = ["Run", "Time (UTC)", "Agent's cause", "Service", "Fix", "Confidence", "Repaired", "Requests", "Seconds",
              "Baseline's cause", "Service", "Fix", "Confidence"]
    lines += ["", "## Every run", "", *table(header, [one_row(name, one) for name, one in counted.items()])]
    others = {**{name: one for name, one in results.items() if not one["agent_started"]}, **checks}
    if others:
        lines += ["", "## Not counted", "", "Attempts in which the store broke before the agent started, and the one run on an old "
                  "failure that showed whether the model accepts the locked tools.", "",
                  *table(header, [one_row(name, one) for name, one in others.items()])]
    return "\n".join(lines) + "\n"


def main():
    lock = json.loads(final.LOCK.read_text(encoding="utf-8"))
    (EVALS / "final.md").write_text(render(final.saved(), final.saved(final.CHECKS), lock), encoding="utf-8", newline="\n")
