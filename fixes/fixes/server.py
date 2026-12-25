"""Runs a fix after a person approved it. It listens on a Unix socket and opens no network port."""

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


class Decision(BaseModel):
    run_id: str
    fix: str
    approved: bool
    by: Literal["person", "script"]


def _refuse(reason):
    raise HTTPException(409, reason)


def create_app(runs=RUNS, decisions=DECISIONS, actions=ACTIONS):
    app = FastAPI(openapi_url=None)
    one_at_a_time = threading.Lock()

    def proposed_fix(run_id):
        # The id becomes part of a file name.
        if not re.fullmatch(r"\d{8}-\d{6}", run_id):
            _refuse("That is not a run id.")
        try:
            run = json.loads((runs / f"{run_id}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _refuse("There is no such run.")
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
            path = decisions / f"{decision.run_id}.json"
            # Saved before the fix runs, so that no approval can be used twice, even after a crash.
            with open(path, "x", encoding="utf-8") as file:
                json.dump(outcome, file)
            if decision.approved:
                outcome.update(_run(actions[decision.fix][1]))
            outcome["finished_at"] = time.time()
            temporary = path.with_suffix(".new")
            temporary.write_text(json.dumps(outcome), encoding="utf-8")
            temporary.replace(path)
        return outcome

    return app


def _run(action):
    try:
        return {"worked": True, "detail": action()}
    except Exception as error:
        return {"worked": False, "detail": f"{type(error).__name__}: {error}".strip()}
