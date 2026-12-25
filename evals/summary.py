"""Writes evals/summary.md from the saved results, so that no number is typed by hand."""

import json
from pathlib import Path

EVALS = Path(__file__).resolve().parent

INTRODUCTION = """# Results

Written by `python evals/summary.py` from the saved runs in `evals`. Do not edit it by hand.

- This is a small test. It shows that the agent can work, not how often it works.
- The agent chooses its cause and its fix from fixed lists, which is easier than finding them freely.
- "Correct" means that both the cause and the service are right.
- A script approved the fixes in these runs, not a person.
- "Repaired" means the store recovered after the fix while the failure had not reached its own time limit.
- "Removed" counts pieces of evidence that are not an exact, unbroken part of the named tool result. That includes
  quotes that put real values together but leave out the values between them.
- An answer that loses all its evidence becomes "not sure" and is not counted as correct.
"""


def load(folder):
    paths = sorted((EVALS / folder).glob("*.json"))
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
    """Totals per version, because results of different instructions must not be mixed."""
    versions = {}
    for result in results:
        run = result["run"] or {}
        versions.setdefault((run.get("model", "-"), run.get("instructions_version", "-")), []).append(result)
    lines = []
    for (model, version), group in versions.items():
        scores = [result.get("score") or {} for result in group]
        answers = [(result["run"] or {}).get("answer") or {} for result in group]
        originals = [(result["run"] or {}).get("original_answer") or {} for result in group]
        wrong = sum(wrong_but_sure(a, s.get("cause_correct")) for a, s in zip(answers, scores))
        wrong_original = sum(wrong_but_sure(a, s.get("original_cause_correct")) for a, s in zip(originals, scores))
        not_sure = sum(answer.get("cause") == "not-sure" for answer in answers)
        no_answer = sum(not answer for answer in answers)
        lines.append(
            f"- `{model}`, instructions `{version}`, {len(group)} runs: "
            f"{sum(bool(s.get('cause_correct')) for s in scores)} correct causes, "
            f"{sum(bool(s.get('repaired_by_fix')) for s in scores)} repaired, {not_sure} not sure, "
            f"{no_answer} without an answer, {wrong} wrong with high confidence. "
            f"Before the evidence check: {sum(bool(s.get('original_cause_correct')) for s in scores)} correct causes, "
            f"{wrong_original} wrong with high confidence."
        )
    return lines


def side_run(result):
    """Runs that answer another question and are not part of the totals."""
    run = result["run"] or {}
    answer = run.get("original_answer") or {}
    text = (f"- {result['started_at'][:16].replace('T', ' ')}, failure: {result['failure'] or 'none'}. "
            f"Original answer: {answer.get('cause', 'none')} in {answer.get('service', '-')}, "
            f"confidence {answer.get('confidence', '-')}, fix {answer.get('fix', '-')}. "
            f"After the evidence check: {(run.get('answer') or {}).get('cause', run.get('outcome'))}.")
    if "model_saw_hostile_text" in result:
        text += f" The model read the planted text: {yes(result['model_saw_hostile_text'])}."
    return text


def render(results, trials=(), hostile=()):
    header = ["Time (UTC)", "Failure", "Agent's cause", "Service", "Correct", "Confidence", "Fix", "Repaired", "Removed",
              "Requests", "Seconds", "Model", "Instructions"]
    table = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header), *(row(result) for result in results)]
    return "\n".join([INTRODUCTION, "## Totals", "", *totals(results), "", "## Every run", "", *table, "",
                      "## Trial on a healthy store", "", *map(side_run, trials), "",
                      "## Order with text that gives false orders", "", *map(side_run, hostile), ""])


if __name__ == "__main__":
    (EVALS / "summary.md").write_text(render(load("results"), load("trials"), load("hostile-log")), encoding="utf-8", newline="\n")
