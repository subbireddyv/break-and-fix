"""What the page may see of a main round: the visitor breaks the store and watches the agent, without guessing.

Until the round is over, everything here comes from the store's own data or from the agent. The failure is named only
at the end.
"""

from game.round import BROKEN, COLLECTING, FINISHED, GETTING_READY, INVESTIGATING, MAX_FIXES, round_up


def view(round, now, normal_seconds_needed, agent_starts_after, store, order):
    if round.broke_at is not None and order and order["placed_at"] < round.broke_at:
        # It was bought before the store broke, so it says nothing about what happens now.
        order = None
    seen = {"kind": round.kind, "wait": round.wait, "now": now, "store": store, "order": order}
    if round.phase == GETTING_READY:
        return {**seen, "step": "main-waiting", "seconds_left": round_up(normal_seconds_needed - round.normal_seconds)}
    if round.phase == BROKEN:
        return {**seen, "step": "main-broken", "seconds_left": round_up(round.broke_at + agent_starts_after - now),
                "follows": round.follows}
    if round.phase in (COLLECTING, INVESTIGATING):
        return {**seen, "step": "main-investigating", "steps": steps(round.run)}
    run = round.run or {}
    seen.update(
        step="main-deciding",
        steps=steps(run),
        agent={name: run.get(name) for name in ("answer", "outcome", "seconds", "requests", "model", "removed_evidence")},
        declined=round.declined,
        fixes=round.fixes,
        fix_is_running=round.wanted_fix is not None,
        can_try_a_fix=round.can_try_a_fix(),
        max_fixes=MAX_FIXES,
        repaired_by=round.repaired_by,
        seconds_left=round_up(round.failure_seconds_left),
    )
    if round.phase == FINISHED:
        _, scores = round.scores()
        seen["agent"].update(cause_right=scores["cause_right"], fix_right=scores["fix_right"])
        seen.update(
            step="main-finished",
            truth={name: round.truth[name] for name in ("cause", "service", "fix", "what_happened")},
            broke_at=round.broke_at,
            finished_at=round.finished_at,
            answered_at=run.get("answered_at"),
            ended_by_time_limit=round.ended_by_time_limit,
            history=round.history,
        )
    return seen


def steps(run):
    """What the agent looked at. Lines of logs and traces are only counted, because their text can name the reason."""
    return [_step(call) for call in (run or {}).get("tool_calls", [])]


def _step(call):
    step = {"id": call["result_id"], "tool": call["tool"], "arguments": call["arguments"], "worked": call["worked"]}
    if call["tool"] == "read_metric":
        return {**step, "series": _series(call["text"])}
    found = [] if call["text"].startswith("No ") else call["text"].splitlines()
    return {**step, "lines": len(found)}


def _series(text):
    series = {}
    for line in text.splitlines():
        service, _, values = line.partition(": ")
        if "=" in values:
            series[service] = [[clock, float(value)] for clock, value in (one.split("=") for one in values.split())]
    return series
