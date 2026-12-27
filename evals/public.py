"""Writes the results that the public page and the README show, from the saved runs: python evals/public.py

No number is typed by hand. A test fails when the results do not match the saved runs.
"""

import json
import sys
from pathlib import Path

import final_test as final
import games
import run as evaluation
import summary

EVALS = Path(__file__).resolve().parent
sys.path.append(str(EVALS.parent / "game"))
from game import plain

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
    "version-2": "The second version of the agent, tested without the page. It was improved after the runs of version 1 and tested "
                 "on the same three failures, so this is not an independent test.",
    "version-1": "The first version of the agent, tested without the page.",
    "healthy": "Nothing was broken here, and the right answer is that nothing is wrong. The first run used version 1 of the agent, "
               "which had no such answer to choose. The others used version 2.",
    "hostile": "Slow queries again, while log lines gave the AI false orders. This tests something else, so it is not part of the "
               "total. The first of these runs used version 1.",
}

# The tool results in which each cause can be seen. This list was written after the locked test, to understand its misses.
SHOWS_THE_CAUSE = {
    "pool-exhausted": ("database_connections_in_use", "database_connections_waited_for"),
    "bad-message": ("message_errors",),
    "payments-slow": ("message_time",),
    "wrong-setting": ("outbox_check_interval",),
    "memory-pressure": ("memory_used", "memory_cleaning_time"),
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


def locked_run(name, one):
    """One run of the locked test, with the answers of the agent and of the fixed rules to the same data."""
    run, baseline, healthy = one["run"], one["baseline"], one["failure"] == final.HEALTHY

    def judged(record, outcome):
        score = final.score(final.ANSWERS, one["failure"], record)
        return verdict(score["cause_right"], None if healthy else score["fix_right"], record.get("answer") or {}, outcome)

    checks = [(call["tool"], json.dumps(call["arguments"], sort_keys=True)) for call in run.get("tool_calls", [])]
    metrics = {call["arguments"].get("name") for call in run.get("tool_calls", []) if call["tool"] == "read_metric"}
    return {
        "number": int(name[:2]),
        "failure": one["failure"],
        "at": one["started_at"][:16] + "Z",
        "truth": None if healthy else dict(zip(("cause", "service", "fix"), final.ANSWERS[one["failure"]])),
        "model": run.get("model"),
        "seconds": run.get("seconds"),
        **judged(run, run.get("outcome")),
        "checks": len(checks),
        "repeats": len(checks) - len(set(checks)),
        "opened_the_cause": None if healthy else bool(metrics.intersection(SHOWS_THE_CAUSE[one["failure"]])),
        "rules": judged(baseline, None),
    }


def side_by_side(runs):
    return {"agent": totals(runs), "rules": totals([run["rules"] for run in runs])}


def locked_test(saved):
    runs = [locked_run(name, one) for name, one in saved.items() if one["agent_started"]]
    broken = [run for run in runs if run["truth"]]
    missed = [run for run in broken if not run["cause_right"]]
    return {
        "failures": side_by_side(broken),
        "healthy": side_by_side([run for run in runs if not run["truth"]]),
        "by_failure": [{"truth": of_one[0]["truth"], **side_by_side(of_one)} for of_one in
                       ([run for run in broken if run["failure"] == name] for name in final.ANSWERS) if of_one],
        "misses": {
            "runs": len(missed),
            "never_opened": sum(not run["opened_the_cause"] for run in missed),
            "checks": sum(run["checks"] for run in missed),
            "repeats": sum(run["repeats"] for run in missed),
        },
        "runs": runs,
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
    version_2 = [run for name in ("recordings", "page", "version-2") for run in groups[name]]
    return {
        "locked": locked_test(final.saved()),
        "groups": [{"name": name, "note": NOTES[name], "totals": totals(runs), "runs": runs} for name, runs in groups.items()],
        "version_2": totals(version_2),
        "total": totals([*version_2, *groups["version-1"]]),
        "causes": plain.CAUSES,
        "fixes": plain.FIXES,
    }


def render(results):
    return json.dumps(results, indent=1, ensure_ascii=False) + "\n"


def locked_block(locked):
    failures, healthy, misses = locked["failures"], locked["healthy"], locked["misses"]
    models = sorted({run["model"] for run in locked["runs"]})

    def line(name, group, key, share=True):
        return games.line([name, *(games.of(one[key], one["runs"]) if share else one[key] for one in (group["agent"], group["rules"]))])

    return "\n".join([
        "### The locked test, on five new failures",
        "",
        f"The agent with `{'`, `'.join(models)}` was [locked](evals/lock.json) and then tested on five failures that it had never seen. A small",
        "program with fixed rules got the same data, the same tools and the same lists.",
        "",
        "| | AI agent | Fixed rules |",
        "|---|---|---|",
        line("Right cause", failures, "cause_right"),
        line("Right fix", failures, "fix_right"),
        line("Wrong cause with high confidence", failures, "cause_wrong_but_sure", share=False),
        line("Not sure", failures, "not_sure", share=False),
        line("No answer", failures, "no_answer", share=False),
        line("Healthy store: said that nothing is wrong", healthy, "cause_right"),
        "",
        "**The fixed rules did better than the AI agent.** But their author knew which failures were planned. So this does not show",
        "how fixed rules would do on a problem that nobody expected.",
        "",
        "What this shows:",
        "",
        f"- **The agent often did not look in the right place.** In {misses['never_opened']} of the {misses['runs']} runs in which it missed "
        "the cause, it never opened the data that shows it.",
        f"- **It repeated itself.** In these {misses['runs']} runs, {misses['repeats']} of its {misses['checks']} checks asked again for data "
        "that it already had.",
        "- Both were counted after the test, to understand the misses. They were not part of the locked rules.",
        "",
        "[evals/final.md](evals/final.md) lists every run and everything that did not go as planned.",
    ])


def readme_block(results):
    names = {"recordings": "The nine recorded rounds", "page": "Earlier rounds on the page", "version-2": "Agent version 2, without the page",
             "version-1": "Agent version 1, without the page", "healthy": "Healthy store, nothing to find",
             "hostile": "Slow queries with false orders in the logs"}
    models = sorted({run["model"] for group in results["groups"] for run in group["runs"] if run["model"]})
    lines = [locked_block(results["locked"]), "", "### Older results, on the first three failures", "",
             "The agent was improved on these three failures after its first results. So this is not an independent test, and the numbers",
             "cannot be compared with the ones above. The page and the game still use only these three failures.", "",
             f"All older runs of the agent with `{'`, `'.join(models)}`:", "",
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
