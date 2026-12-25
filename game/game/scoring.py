"""Decides who won. The right cause and service count first, then the right fix, then speed."""

# The agent never got to play, so there is nothing to compare.
DID_NOT_PLAY = ("quota-reached", "model-failed", "internal-error", None)


def score(failure, answer, seconds):
    answer = answer or {}
    return {
        "cause_right": (answer.get("cause"), answer.get("service")) == (failure["cause"], failure["service"]),
        "fix_right": answer.get("fix") == failure["fix"],
        "seconds": seconds,
    }


def winner(visitor, agent):
    """Returns "visitor", "agent", "tie" or "nobody". A right fix without the right cause and service wins nothing."""
    right = {name: score for name, score in (("visitor", visitor), ("agent", agent)) if score["cause_right"]}
    if any(score["fix_right"] for score in right.values()):
        right = {name: score for name, score in right.items() if score["fix_right"]}
    if not right:
        return "nobody"
    fastest = min(score["seconds"] for score in right.values())
    names = [name for name, score in right.items() if score["seconds"] == fastest]
    return names[0] if len(names) == 1 else "tie"


def result(visitor, agent, agent_outcome):
    return "no-contest" if agent_outcome in DID_NOT_PLAY else winner(visitor, agent)
