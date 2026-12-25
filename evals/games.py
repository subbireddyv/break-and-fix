"""Writes evals/games.md from the saved rounds of the game: python evals/games.py

Rounds of visitors and test rounds are counted apart. Rounds with the stand-in never count.
"""

import gzip
import json
from pathlib import Path

EVALS = Path(__file__).resolve().parent
STAND_IN = "stand-in"
# The agent never got to play in these.
DID_NOT_PLAY = ("quota-reached", "model-failed", "internal-error", None)

INTRODUCTION = """# Rounds of the game

Written by `python evals/games.py` from the files in `evals/games`. Do not edit it by hand.

- The visitor and the agent choose from fixed lists, and the failure is one of three.
- "Right" means that both the cause and the service are right.
- The winner is decided by the right cause and service, then the right fix, then speed.
- Rounds that were stopped, abandoned or failed are listed too.
- The two visitor rounds of 25 December 2026 were played by the author, who built this and knew the possible failures. They do not show how a new visitor would do.
- Test rounds were played by a program or by the author while building the page. They say nothing about visitors.
"""


def load(kind, folder=EVALS / "games"):
    rounds = [json.loads(gzip.decompress(path.read_bytes())) for path in sorted((folder / kind).glob("*.json.gz"))]
    # Checked again here, in case a file was moved by hand.
    return [one for one in rounds if one["kind"] == kind and not is_stand_in(one)]


def is_stand_in(one):
    run = (one.get("agent") or {}).get("run") or {}
    return STAND_IN in (one["kind"], run.get("model"), run.get("model_version"))


def agent_run(one):
    return (one.get("agent") or {}).get("run") or {}


def of(count, total):
    return f"{count} of {total}"


def visitor_totals(rounds):
    answered = [one for one in rounds if one["visitor"]]
    return [
        f"- Rounds started by visitors: {len(rounds)}",
        f"- Rounds with an answer: {len(answered)}",
        f"- Right cause and service: {of(sum(one['visitor']['cause_right'] for one in answered), len(answered))}",
        f"- Right fix: {of(sum(one['visitor']['fix_right'] for one in answered), len(answered))}",
        f"- Won by the visitor: {of(sum(one['winner'] == 'visitor' for one in answered), len(answered))}",
    ]


def agent_totals(rounds):
    played = [one for one in rounds if agent_run(one).get("outcome") not in DID_NOT_PLAY]
    sure_but_wrong = [one for one in played if not one["agent"]["cause_right"]
                      and (agent_run(one).get("answer") or {}).get("confidence") == "high"]
    return [
        f"- Rounds the agent played: {len(played)}",
        f"- Right cause and service: {of(sum(one['agent']['cause_right'] for one in played), len(played))}",
        f"- Right fix: {of(sum(one['agent']['fix_right'] for one in played), len(played))}",
        f"- Wrong with high confidence: {of(len(sure_but_wrong), len(played))}",
        f"- Requests to the model: {sum(agent_run(one).get('requests', 0) for one in rounds)}",
    ]


def row(one):
    visitor, agent, run = one["visitor"] or {}, one["agent"] or {}, agent_run(one)
    choice = visitor.get("answer") or {}
    answer = run.get("answer") or {}
    cells = [
        one["id"], one["failure"], one["outcome"],
        choice.get("cause", "-"), mark(visitor.get("cause_right")), mark(visitor.get("fix_right")), visitor.get("seconds", "-"),
        answer.get("cause") or run.get("outcome") or "-", mark(agent.get("cause_right")), mark(agent.get("fix_right")),
        run.get("seconds", "-"), one["winner"] or "-", ", ".join(fix["fix"] for fix in one["fixes"]) or "-",
        one["repaired_by"] or "-", run.get("model", "-"),
    ]
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def mark(right):
    return "-" if right is None else "yes" if right else "no"


HEADER = """| Time (UTC) | Failure | Outcome | Visitor's cause | Right | Fix right | Seconds | Agent's cause | Right | Fix right | Seconds | Winner | Fixes tried | Repaired by | Model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"""


def render(visitor_rounds, test_rounds):
    parts = [INTRODUCTION]
    for title, rounds, totals in (
        ("Visitors", visitor_rounds, visitor_totals(visitor_rounds)),
        ("Test rounds", test_rounds, [f"- Rounds: {len(test_rounds)}"]),
    ):
        parts.append(f"## {title}\n\n" + "\n".join(totals) + "\n")
        if rounds:
            parts.append("The agent in these rounds:\n\n" + "\n".join(agent_totals(rounds)) + "\n")
            parts.append("\n".join([HEADER, *map(row, rounds)]) + "\n")
    return "\n".join(parts)


if __name__ == "__main__":
    text = render(load("visitor"), load("test"))
    (EVALS / "games.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
