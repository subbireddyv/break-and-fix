"""One round: what is known about it, what the page may see of it, and what is saved."""

from dataclasses import dataclass, field

from game import scoring
from game.failures import FAILURES

STAND_IN = "stand-in"
SECONDS_TO_ANSWER = 5 * 60
MAX_FIXES = 3
MAIN = "main"
MAIN_TEST = "main-test"
# Below this a fix could no longer show that it helped.
MIN_SECONDS_FOR_A_FIX = 20

GETTING_READY = "getting-ready"
BROKEN = "broken"
COLLECTING = "collecting"
INVESTIGATING = "investigating"
REPAIRING = "repairing"
FINISHED = "finished"


@dataclass
class Round:
    id: str
    player: str
    kind: str
    failure: str
    asked_at: float
    wait: str = "full"
    phase: str = GETTING_READY
    normal_seconds: float = 0
    broke_at: float | None = None
    choices: dict | None = None
    run_id: str | None = None
    run_started_at: float | None = None
    run: dict | None = None
    evidence: dict | None = None
    evidence_shown_at: float | None = None
    answer: dict | None = None
    answered_at: float | None = None
    wanted_fix: str | None = None
    fixes: list = field(default_factory=list)
    good_checks: int = 0
    repaired_by: str | None = None
    failure_seconds_left: float = 0
    ended_by_time_limit: bool = False
    live: dict | None = None
    leave: bool = False
    finished_at: float | None = None
    outcome: str | None = None
    # Only in a main round
    follows: bool = False
    declined: bool = False
    order: dict | None = None
    repaired_at: float | None = None
    # Each entry: seconds since 1970 and how many orders waited then.
    history: list = field(default_factory=list)

    @property
    def is_main(self):
        return self.kind in (MAIN, MAIN_TEST)

    @property
    def truth(self):
        return FAILURES[self.failure]

    def scores(self):
        run = self.run or {}
        visitor = scoring.score(self.truth, self.answer, self.answer and round(self.answered_at - self.evidence_shown_at, 1))
        agent = scoring.score(self.truth, run.get("answer"), run.get("seconds"))
        return visitor, agent

    def winner(self):
        if self.answer is None:
            return None
        return scoring.result(*self.scores(), (self.run or {}).get("outcome"))

    def can_try_a_fix(self):
        return (
            self.phase == REPAIRING
            and self.repaired_by is None
            and self.wanted_fix is None
            and len(self.fixes) < MAX_FIXES
            and (not self.fixes or self.fixes[-1]["result"] != "checking")
            and self.failure_seconds_left > MIN_SECONDS_FOR_A_FIX
        )


def view(round, now, normal_seconds_needed, seconds_to_evidence):
    """What the page may know. Everything is listed one by one, so that nothing gets in by accident."""
    seen = {"kind": round.kind}
    if round.phase == GETTING_READY:
        wait = max(0, normal_seconds_needed - round.normal_seconds)
        return {**seen, "step": "getting-ready", "seconds_left": round_up(wait + seconds_to_evidence)}
    if round.phase in (BROKEN, COLLECTING):
        return {**seen, "step": "getting-ready", "seconds_left": round_up(round.broke_at + seconds_to_evidence - now)}
    if round.phase == INVESTIGATING and round.answer is None:
        shown_at = round.evidence_shown_at or now
        return {**seen, "step": "investigating", "seconds_left": round_up(shown_at + SECONDS_TO_ANSWER - now)}
    if round.phase == INVESTIGATING:
        return {**seen, "step": "waiting-for-agent", "answer": round.answer}
    return {**seen, **_after_the_answer(round, now)}


def _after_the_answer(round, now):
    finished = round.phase == FINISHED
    shown = {
        "step": "finished" if finished else "repairing",
        "outcome": round.outcome,
        "fixes": round.fixes,
        "fix_is_running": round.wanted_fix is not None,
        "can_try_a_fix": round.can_try_a_fix(),
        "max_fixes": MAX_FIXES,
        "repaired_by": round.repaired_by,
        "live": round.live,
    }
    if not finished:
        shown["seconds_left"] = round_up(round.failure_seconds_left)
    if round.answer is None:
        return shown
    visitor, agent = round.scores()
    if not finished:
        # A right or wrong mark here would give the fix away before the visitor has repaired the store.
        visitor["fix_right"] = agent["fix_right"] = None
    run = round.run or {}
    shown.update(
        broke_at=round.broke_at,
        truth={name: round.truth[name] for name in ("cause", "service", "clues")},
        visitor={"answer": round.answer, **visitor},
        agent={
            "answer": run.get("answer"),
            "outcome": run.get("outcome"),
            "steps": [{name: call[name] for name in ("result_id", "tool", "arguments")} for call in run.get("tool_calls", [])],
            "removed_evidence": run.get("removed_evidence"),
            "requests": run.get("requests"),
            "model": run.get("model"),
            **agent,
        },
    )
    if finished:
        shown["truth"].update(fix=round.truth["fix"], what_happened=round.truth["what_happened"])
        shown.update(winner=round.winner(), ended_by_time_limit=round.ended_by_time_limit)
    return shown


def round_up(seconds):
    return max(0, int(-(-seconds // 1)))


def record(round):
    """The saved form. It has everything that is needed to show the round again, and nothing about the person."""
    run = round.run or {}
    visitor, agent = round.scores()
    stand_in = STAND_IN in (run.get("model"), run.get("model_version"), (round.choices or {}).get("model"))
    saved = {
        "format": 1,
        "id": round.id,
        "kind": STAND_IN if stand_in else round.kind,
        "outcome": round.outcome,
        "wait": round.wait,
        "failure": round.failure,
        "truth": round.truth,
        "choices": round.choices,
        "broke_at": round.broke_at,
        "evidence_shown_at": round.evidence_shown_at,
        "visitor": round.answer and {"answer": round.answer, **visitor},
        "agent": run and {"run": run, **agent},
        "winner": round.winner(),
        "fixes": round.fixes,
        "repaired_by": round.repaired_by,
        "ended_by_time_limit": round.ended_by_time_limit,
        "recovery": round.live,
        "evidence": round.evidence,
    }
    if round.is_main:
        # The stand-in replaces the kind, so what sort of round it was is kept here.
        saved["main"] = {"declined": round.declined, "order": round.order, "history": round.history}
    return saved
