"""Writes evals/summary.md from the saved results, so that no number is typed by hand."""

import json
from pathlib import Path

EVALS = Path(__file__).resolve().parent

INTRODUCTION = """# Results

Written by `python evals/summary.py` from the files in `evals/results`. Do not edit it by hand.

- This is a small test. It shows that the agent can work, not how often it works.
- The agent chooses its cause and its fix from fixed lists, which is easier than finding them freely.
- "Correct" means that both the cause and the service are right.
- A script approved the fixes in these runs, not a person.
- "Repaired" means the store recovered after the fix while the failure had not reached its own time limit.
- "Removed" counts pieces of evidence that no tool had returned.
"""


def load():
    paths = sorted((EVALS / "results").glob("*.json"))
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


def totals(results):
    """Totals per version, because results of different instructions must not be mixed."""
    versions = {}
    for result in results:
        run = result["run"] or {}
        versions.setdefault((run.get("model", "-"), run.get("instructions_version", "-")), []).append(result)
    lines = []
    for (model, version), group in versions.items():
        scores = [result.get("score") or {} for result in group]
        answers = [(result["run"] or {}).get("answer") or {} for result in group]
        wrong_but_sure = sum(
            answer.get("confidence") == "high" and answer["cause"] != "not-sure" and not score.get("cause_correct")
            for answer, score in zip(answers, scores)
        )
        not_sure = sum(answer.get("cause") == "not-sure" for answer in answers)
        no_answer = sum(not answer for answer in answers)
        lines.append(
            f"- `{model}`, instructions `{version}`, {len(group)} runs: "
            f"{sum(bool(s.get('cause_correct')) for s in scores)} correct causes, "
            f"{sum(bool(s.get('repaired_by_fix')) for s in scores)} repaired, {not_sure} not sure, "
            f"{no_answer} without an answer, {wrong_but_sure} wrong with high confidence"
        )
    return lines


def render(results):
    header = ["Time (UTC)", "Failure", "Agent's cause", "Service", "Correct", "Confidence", "Fix", "Repaired", "Removed",
              "Requests", "Seconds", "Model", "Instructions"]
    table = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header), *(row(result) for result in results)]
    return "\n".join([INTRODUCTION, "## Totals", "", *totals(results), "", "## Every run", "", *table, ""])


if __name__ == "__main__":
    (EVALS / "summary.md").write_text(render(load()), encoding="utf-8", newline="\n")
