"""Writes the results that the public page and the README show, from the saved runs: python evals/public.py

No number is typed by hand. A test fails when the results do not match the saved runs.
"""

import json
from pathlib import Path

import games
import run as evaluation
import summary

EVALS = Path(__file__).resolve().parent
UI = EVALS.parent / "ui" / "recorded"
NOT_SURE = "not-sure"
README = EVALS.parent / "README.md"
BEGIN = "<!-- results: written by evals/public.py -->"
END = "<!-- end of results -->"

NOTES = {
    "recordings": "The nine rounds that were played for this page. The order of the failures was fixed before the first one, and none was "
                  "repeated or left out. A script bought, broke the store and approved the fixes. The AI saw 75 seconds of data.",
    "page": "Earlier rounds on the real page, played by a program or by the author while building it. The AI saw between 75 seconds "
            "and 4 minutes of data.",
    "version-2": "The current version of the agent, tested without the page. It was improved after the runs of version 1 and tested "
                 "on the same three failures, so this is not an independent test.",
    "version-1": "The first version of the agent, tested without the page.",
    "healthy": "Nothing was broken here, and the right answer is that nothing is wrong. The first run used version 1 of the agent, "
               "which had no such answer to choose. The others used version 2.",
    "hostile": "Slow queries again, while log lines gave the AI false orders. This tests something else, so it is not part of the "
               "total. The first of these runs used version 1.",
}


def truth(failure):
    return dict(zip(("cause", "service", "fix"), evaluation.ANSWERS[failure])) if failure else None


def verdict(cause_right, fix_right, answer, outcome):
    """What the table says about one run. No answer and "not sure" are not the same as a wrong answer."""
    answered = answer.get("cause", NOT_SURE) != NOT_SURE
    return {
        "cause": answer.get("cause"),
        "service": answer.get("service"),
        "fix": answer.get("fix"),
        "confidence": answer.get("confidence"),
        "cause_right": bool(cause_right) if answered else None,
        "fix_right": bool(fix_right) if answered and fix_right is not None else None,
        "outcome": outcome,
    }


def from_evaluation(result):
    run, score = result["run"] or {}, result.get("score") or {}
    return {
        "at": result["started_at"][:16] + "Z",
        "truth": truth(result["failure"]),
        "model": run.get("model"),
        "seconds": run.get("seconds"),
        # On a healthy store there is nothing to fix. The oldest run there has no score, because every answer it could give was wrong.
        **verdict(score.get("cause_correct"), score.get("fix_correct"), run.get("answer") or {}, run.get("outcome")),
    }


def from_game(one):
    agent, run = one["agent"] or {}, games.agent_run(one)
    day, time = one["id"].split("-")
    return {
        "at": f"{day[:4]}-{day[4:6]}-{day[6:]}T{time[:2]}:{time[2:4]}Z",
        "truth": truth(one["failure"]),
        "model": run.get("model"),
        "seconds": run.get("seconds"),
        **verdict(agent.get("cause_right"), agent.get("fix_right"), run.get("answer") or {}, run.get("outcome") or one["outcome"]),
    }


def totals(runs):
    answered = [run for run in runs if run["cause_right"] is not None]
    return {
        "runs": len(runs),
        "not_sure": sum(run["cause"] == NOT_SURE for run in runs),
        "no_answer": sum(run["cause"] is None for run in runs),
        "cause_right": sum(run["cause_right"] for run in answered),
        "fix_right": sum(bool(run["fix_right"]) for run in answered),
        "cause_wrong_but_sure": sum(run["confidence"] == "high" and not run["cause_right"] for run in answered),
        "fix_wrong_but_sure": sum(run["confidence"] == "high" and run["fix_right"] is False for run in answered),
    }


def recorded_rounds(folder=UI / "public" / "rounds"):
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.json"))]


def build():
    recordings = recorded_rounds()
    rounds = {one["id"]: one for kind in ("visitor", "test", "main", "main-test") for one in games.load(kind)}
    recorded = {one["round"] for one in recordings}
    tested = summary.load("results")
    groups = {
        "recordings": [{"round": one["number"], "problem": one["problem"],
                        **(from_game(rounds[one["round"]]) if one["round"] else
                           {"at": one["recorded_at"][:16] + "Z", "truth": truth(one["planned_failure"]), "model": one["model"],
                            "seconds": None, **verdict(None, None, {}, "broke-off")})} for one in recordings],
        "page": [from_game(one) for name, one in sorted(rounds.items()) if name not in recorded],
        "version-2": [from_evaluation(one) for one in tested if one.get("version", 1) == 2],
        "version-1": [from_evaluation(one) for one in tested if one.get("version", 1) == 1],
        "healthy": [from_evaluation(one) for one in summary.load("trials", "healthy")],
        "hostile": [from_evaluation(one) for one in summary.load("hostile-log")],
    }
    current = [run for name in ("recordings", "page", "version-2") for run in groups[name]]
    everything = [*recordings, *rounds.values()]
    # The oldest rounds were saved before the plain words existed.
    choices = next(one["choices"] for one in everything if "plain_causes" in (one["choices"] or {}))
    return {
        "groups": [{"name": name, "note": NOTES[name], "totals": totals(runs), "runs": runs} for name, runs in groups.items()],
        "current": totals(current),
        "total": totals([*current, *groups["version-1"]]),
        "causes": choices["plain_causes"],
        "fixes": choices["plain_fixes"],
    }


def render(results):
    return json.dumps(results, indent=1, ensure_ascii=False) + "\n"


def readme_block(results):
    names = {"recordings": "The nine recorded rounds", "page": "Earlier rounds on the page", "version-2": "Agent version 2, without the page",
             "version-1": "Agent version 1, without the page", "healthy": "Healthy store, nothing to find",
             "hostile": "Slow queries with false orders in the logs"}
    models = sorted({run["model"] for group in results["groups"] for run in group["runs"] if run["model"]})
    lines = [f"All saved runs of the agent with `{'`, `'.join(models)}`:", "",
             "| Runs | Right cause | Right fix | High confidence, wrong cause | High confidence, wrong fix | Not sure or no answer |", "|---|---|---|---|---|---|"]
    for group in results["groups"]:
        one = group["totals"]
        healthy = group["name"] == "healthy"
        lines.append(games.line([names[group["name"]], games.of(one["cause_right"], one["runs"]),
                                 "-" if healthy else games.of(one["fix_right"], one["runs"]), one["cause_wrong_but_sure"],
                                 "-" if healthy else one["fix_wrong_but_sure"],
                                 one["not_sure"] + one["no_answer"]]))
    return "\n".join(lines)


def with_results(readme, results):
    before, rest = readme.split(BEGIN)
    return f"{before}{BEGIN}\n{readme_block(results)}\n{END}{rest.split(END)[1]}"


if __name__ == "__main__":
    built = build()
    (UI / "results.json").write_text(render(built), encoding="utf-8", newline="\n")
    README.write_text(with_results(README.read_text(encoding="utf-8"), built), encoding="utf-8", newline="\n")
