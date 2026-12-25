"""Runs a fix after a person approved it. It listens on a Unix socket and opens no network port.

There are two ways to approve. The approve command accepts only the fix that the agent suggested. In a game the visitor
may choose any fix on the list, but only for the run of that game, a few times, and while the game can still be going on.
"""

import json
import re
import threading
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from fixes.actions import ACTIONS

# The agent writes its runs here. This container can only read them.
RUNS = Path("/runs")
DECISIONS = Path("/decisions")
SECONDS_TO_APPROVE = 120
MAX_VISITOR_FIXES = 3
# A failure of the game ends by itself after ten minutes, and the run starts after the failure.
SECONDS_OF_A_GAME = 600


class Decision(BaseModel):
    run_id: str
    fix: str
    approved: bool
    by: Literal["person", "script"]


class VisitorDecision(BaseModel):
    run_id: str
    attempt: int
    fix: str


def _refuse(reason):
    raise HTTPException(409, reason)


def create_app(runs=RUNS, decisions=DECISIONS, actions=ACTIONS):
    app = FastAPI(openapi_url=None)
    one_at_a_time = threading.Lock()

    def read_run(run_id):
        # The id becomes part of a file name.
        if not re.fullmatch(r"\d{8}-\d{6}", run_id):
            _refuse("That is not a run id.")
        try:
            return json.loads((runs / f"{run_id}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _refuse("There is no such run.")

    def proposed_fix(run_id):
        run = read_run(run_id)
        if (decisions / f"{run_id}.json").exists():
            _refuse("This run was already decided.")
        if run.get("status") != "waiting-for-approval":
            _refuse("This run is not waiting for approval.")
        age = time.time() - run["answered_at"]
        if not 0 <= age <= SECONDS_TO_APPROVE:
            _refuse("The time to approve this run is over.")
        fix = run["answer"]["fix"]
        if fix not in actions:
            _refuse("The suggested fix is not on the list.")
        return fix

    def check_visitor_decision(decision):
        run = read_run(decision.run_id)
        if run.get("for_game") is not True:
            _refuse("This run does not belong to a game.")
        if run.get("status") != "finished":
            _refuse("The agent has not finished.")
        if not 0 <= time.time() - run["started_at"] <= SECONDS_OF_A_GAME:
            _refuse("The time of this game is over.")
        used = len(list(decisions.glob(f"{decision.run_id}-visitor-?.json")))
        if used >= MAX_VISITOR_FIXES:
            _refuse("No more fixes can be tried in this game.")
        # A second click repeats the number of the first one.
        if decision.attempt != used + 1:
            _refuse("This attempt was already used or is not the next one.")
        if decision.fix not in actions:
            _refuse("This fix is not on the list.")

    def record_and_run(path, outcome, fix):
        # Saved before the fix runs, so that no approval can be used twice, even after a crash.
        with open(path, "x", encoding="utf-8") as file:
            json.dump(outcome, file)
        if outcome["approved"]:
            outcome.update(_run(actions[fix][1]))
        outcome["finished_at"] = time.time()
        temporary = path.with_suffix(".new")
        temporary.write_text(json.dumps(outcome), encoding="utf-8")
        temporary.replace(path)
        return outcome

    @app.get("/fixes")
    def list_fixes():
        return {name: description for name, (description, _) in actions.items()}

    @app.post("/visitor-decisions")
    def decide_as_visitor(decision: VisitorDecision):
        with one_at_a_time:
            check_visitor_decision(decision)
            outcome = {**decision.model_dump(), "approved": True, "by": "visitor", "decided_at": time.time()}
            path = decisions / f"{decision.run_id}-visitor-{decision.attempt}.json"
            return record_and_run(path, outcome, decision.fix)

    @app.get("/proposals/{run_id}")
    def proposal(run_id: str):
        fix = proposed_fix(run_id)
        return {"fix": fix, "description": actions[fix][0]}

    @app.post("/decisions")
    def decide(decision: Decision):
        with one_at_a_time:
            # The person approved what they saw, so a proposal that changed since then does not count.
            if proposed_fix(decision.run_id) != decision.fix:
                _refuse("That is not the fix this run suggested.")
            outcome = {**decision.model_dump(), "decided_at": time.time()}
            return record_and_run(decisions / f"{decision.run_id}.json", outcome, decision.fix)

    return app


def _run(action):
    try:
        return {"worked": True, "detail": action()}
    except Exception as error:
        return {"worked": False, "detail": f"{type(error).__name__}: {error}".strip()}
