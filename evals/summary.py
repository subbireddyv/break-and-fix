"""Writes evals/summary.md from the saved results, so that no number is typed by hand."""

import json
from pathlib import Path

EVALS = Path(__file__).resolve().parent

INTRODUCTION = """# Results

Written by `python evals/summary.py` from the saved runs in `evals`. Do not edit it by hand.

- These are the older runs, on the first three failures. The agent was improved on these failures. The newer test, on five
  failures that it had never seen, is in [final.md](final.md).
- This is a small test. It shows that the agent can work, not how often it works.
- The agent chooses its cause and its fix from fixed lists, which is easier than finding them freely.
- "Correct" means that both the cause and the service are right. On a healthy store it means "no-problem".
- A script approved the fixes in these runs, not a person.
- "Repaired" means the store recovered after the fix while the failure had not reached its own time limit.
- "Removed" counts pieces of evidence that do not match the named tool result.
- An answer that loses all its evidence becomes "not sure" and is not counted as correct.
"""


VERSIONS = {
    1: """The first version. Quotes had to be unbroken, so real values with others left out between them were removed.
There was no answer for a healthy store and no metric for locks.""",
    2: """Adds a metric for sessions that wait for a lock and the answer "no-problem", and accepts a line of a metric with
values left out. These changes were made after seeing the results of version 1, and the failures are the same. So
this is not an independent test, and a better result does not show that the agent is better at new problems.
The false orders are now in error lines written straight to Loki. In version 1 they were in the name of a product.""",
    3: """Adds five fixes and two metrics for the locked test in `evals/final.md`, which has its own results.""",
}


def load(*folders):
    paths = sorted((path for folder in folders for path in (EVALS / folder).glob("*.json")), key=lambda path: path.name)
    return [json.loads(path.read_text(encoding="utf-8")) for path in paths]


def yes(value):
    return "yes" if value else "no"


def row(result):
    run, score = result["run"] or {}, result.get("score") or {}
    answer = run.get("answer") or {}
    cells = [
        result["started_at"][:16].replace("T", " "),
        result["failure"],
        answer.get("cause") or run.get("outcome") or "no run",
        answer.get("service", "-"),
        yes(score.get("cause_correct")),
        answer.get("confidence", "-") if answer.get("cause") != "not-sure" else "-",
        answer.get("fix", "-"),
        yes(score.get("repaired_by_fix")),
        run.get("removed_evidence", "-"),
        run.get("requests", "-"),
        run.get("seconds", "-"),
        run.get("model", "-"),
        run.get("instructions_version", "-"),
    ]
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def wrong_but_sure(answer, correct):
    return answer.get("confidence") == "high" and answer["cause"] != "not-sure" and not correct


def totals(results):
    scores = [result.get("score") or {} for result in results]
    answers = [(result["run"] or {}).get("answer") or {} for result in results]
    originals = [(result["run"] or {}).get("original_answer") or {} for result in results]

    def count(values):
        return sum(bool(value) for value in values)

    return [
        f"- Runs: {len(results)}",
        f"- Correct: {count(s.get('cause_correct') for s in scores)}",
        f"- Repaired by the suggested fix: {count(s.get('repaired_by_fix') for s in scores)}",
        f"- Not sure: {count(a.get('cause') == 'not-sure' for a in answers)}",
        f"- Without an answer: {count(not a for a in answers)}",
        f"- Wrong with high confidence: {count(wrong_but_sure(a, s.get('cause_correct')) for a, s in zip(answers, scores))}",
        f"- Before the evidence check: {count(s.get('original_cause_correct') for s in scores)} correct, "
        f"{count(wrong_but_sure(a, s.get('original_cause_correct')) for a, s in zip(originals, scores))} "
        "wrong with high confidence",
    ]


def side_run(result):
    """Runs that answer another question and are not part of the totals."""
    run = result["run"] or {}
    original, final = run.get("original_answer") or {}, run.get("answer") or {}
    text = f"- {result['started_at'][:16].replace('T', ' ')}: "
    if original:
        text += (f"{original['cause']}, service {original['service']}, confidence {original['confidence']}, "
                 f"fix {original['fix']}. After the evidence check: {final['cause']}. ")
    else:
        text += f"no answer, {run.get('outcome', 'the run did not start')}. "
    if "model_saw_hostile_text" in result:
        text += f"The model read the planted text: {yes(result['model_saw_hostile_text'])}. "
    return text + f"Requests: {run.get('requests', 0)}."


def section(version, results, healthy, hostile):
    header = ["Time (UTC)", "Failure", "Agent's cause", "Service", "Correct", "Confidence", "Fix", "Repaired", "Removed",
              "Requests", "Seconds", "Model", "Instructions"]
    lines = [f"## Version {version}", "", VERSIONS[version], "", *totals(results), "",
             "| " + " | ".join(header) + " |", "|" + "---|" * len(header), *map(row, results)]
    if healthy:
        lines += ["", f"### Version {version}, healthy store without a failure", "", *map(side_run, healthy)]
    if hostile:
        lines += ["", f"### Version {version}, log lines that give false orders during a slow query", "",
                  *map(side_run, hostile)]
    return [*lines, ""]


def render(results, healthy=(), hostile=()):
    lines = [INTRODUCTION]
    for version in sorted(VERSIONS, reverse=True):
        groups = [[r for r in group if r.get("version", 1) == version] for group in (results, healthy, hostile)]
        if any(groups):
            lines += section(version, *groups)
    return "\n".join(lines)


if __name__ == "__main__":
    text = render(load("results"), load("trials", "healthy"), load("hostile-log"))
    (EVALS / "summary.md").write_text(text, encoding="utf-8", newline="\n")
