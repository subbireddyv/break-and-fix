"""Writes evals/games.md from the saved rounds of the game: python evals/games.py

Rounds of the game and of the main story are counted apart, and so are visitors and tests. Rounds with the stand-in never
count.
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

- There are two kinds. In the main story the visitor breaks the store, watches the agent and decides about its fix. In the game the visitor looks for the cause as well.
- The visitor and the agent choose from fixed lists, and the failure is one of three.
- "Right" means that both the cause and the service are right.
- The winner of a game is decided by the right cause and service, then the right fix, then speed.
- Rounds that were stopped, abandoned or failed are listed too.
- With the quick wait the agent sees the last 75 seconds, with the full wait the last 4 minutes. Older rounds without a wait had the full one.
- The two visitor rounds of the game of 25 December 2026 were played by the author, who built this and knew the possible failures. They do not show how a new visitor would do.
- The two visitor rounds of the main story of 26 December 2026 were also played by the author. The second one was stopped early.
- Test rounds were played by a program or by the author while building the page, or recorded for the public page. They say nothing about visitors.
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
    return line([
        one["id"], one["failure"], one["outcome"],
        choice.get("cause", "-"), mark(visitor.get("cause_right")), mark(visitor.get("fix_right")), visitor.get("seconds", "-"),
        answer.get("cause") or run.get("outcome") or "-", mark(agent.get("cause_right")), mark(agent.get("fix_right")),
        run.get("seconds", "-"), one["winner"] or "-", ", ".join(fix["fix"] for fix in one["fixes"]) or "-",
        one["repaired_by"] or "-", run.get("model", "-"),
    ])


def decision(one):
    """What the visitor of a main round did with the fix that the agent suggested."""
    suggested = (agent_run(one).get("answer") or {}).get("fix", "none")
    if one["main"]["declined"]:
        return "declined"
    if not one["fixes"]:
        return "-"
    return "approved" if one["fixes"][0]["fix"] == suggested else "chose another fix"


def main_totals(rounds):
    decisions = [decision(one) for one in rounds]
    return [
        f"- Rounds: {len(rounds)}",
        f"- The visitor approved the agent's fix: {of(decisions.count('approved'), len(rounds))}",
        f"- The visitor declined it: {of(decisions.count('declined'), len(rounds))}",
        f"- A fix repaired the store: {of(sum(one['repaired_by'] is not None for one in rounds), len(rounds))}",
    ]


def main_row(one):
    agent, run = one["agent"] or {}, agent_run(one)
    answer = run.get("answer") or {}
    return line([
        one["id"], one["failure"], one["wait"], one["outcome"],
        answer.get("cause") or run.get("outcome") or "-", mark(agent.get("cause_right")), answer.get("fix", "-"),
        mark(agent.get("fix_right")), answer.get("confidence", "-"), run.get("seconds", "-"), decision(one),
        ", ".join(fix["fix"] for fix in one["fixes"]) or "-", one["repaired_by"] or "-", run.get("model", "-"),
    ])


def line(cells):
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def mark(right):
    return "-" if right is None else "yes" if right else "no"


HEADER = """| Time (UTC) | Failure | Outcome | Visitor's cause | Right | Fix right | Seconds | Agent's cause | Right | Fix right | Seconds | Winner | Fixes tried | Repaired by | Model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"""
MAIN_HEADER = """| Time (UTC) | Failure | Wait | Outcome | Agent's cause | Right | Agent's fix | Right | Confidence | Seconds | Decision | Fixes tried | Repaired by | Model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"""


def render(visitor_rounds, test_rounds, main_rounds=(), main_test_rounds=()):
    parts = [INTRODUCTION]
    for title, rounds, totals, header, to_row in (
        ("Main story: visitors", main_rounds, main_totals(main_rounds), MAIN_HEADER, main_row),
        ("Main story: test rounds", main_test_rounds, main_totals(main_test_rounds), MAIN_HEADER, main_row),
        ("Game: visitors", visitor_rounds, visitor_totals(visitor_rounds), HEADER, row),
        ("Game: test rounds", test_rounds, [f"- Rounds: {len(test_rounds)}"], HEADER, row),
    ):
        parts.append(f"## {title}\n\n" + "\n".join(totals) + "\n")
        if rounds:
            parts.append("The agent in these rounds:\n\n" + "\n".join(agent_totals(rounds)) + "\n")
            parts.append("\n".join([header, *map(to_row, rounds)]) + "\n")
    return "\n".join(parts)


if __name__ == "__main__":
    text = render(load("visitor"), load("test"), load("main"), load("main-test"))
    (EVALS / "games.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
