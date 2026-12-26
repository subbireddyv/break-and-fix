"""Runs one investigation at a time. It listens on a Unix socket and opens no network port."""

import json
import os
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Query

from investigator import instructions, investigation, recovery, visitor
from investigator.gemini import GeminiChat
from investigator.tools import WINDOW_SECONDS, Window

PROVIDERS = {"gemini": GeminiChat}
RUNS = Path("/runs")
# The fixes container writes here. This container can only read it.
DECISIONS = Path("/decisions")
SECONDS_TO_APPROVE = 120
SECONDS_TO_RUN_FIX = 30
# With less there would be no normal orders to compare with.
MIN_WINDOW_SECONDS = 60


class Runs:
    def __init__(self, folder, decisions, http, provider, model):
        self._folder = folder
        self._decisions = decisions
        self._http = http
        self._provider = provider
        self._model = model
        self._busy = threading.Lock()

    def start(self, for_game=False, window_seconds=WINDOW_SECONDS):
        """In a game the visitor decides about the fix on the page, so the run ends with the answer."""
        if not self._busy.acquire(blocking=False):
            return None
        now = time.time()
        record = {
            "id": datetime.fromtimestamp(now, UTC).strftime("%Y%m%d-%H%M%S"),
            "status": "investigating",
            "started_at": now,
            "for_game": for_game,
            "window_seconds": window_seconds,
            "provider": self._provider,
            "model": self._model,
            "instructions_version": instructions.version(),
        }
        self._save(record)
        threading.Thread(target=self._run, args=(record,), daemon=True).start()
        return record["id"]

    def read(self, run_id):
        try:
            return json.loads((self._folder / f"{run_id}.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def evidence(self, record):
        return visitor.evidence(self._http, _window(record))

    def live(self, since):
        return visitor.live(self._http, since)

    def choices(self):
        return {**visitor.choices(), "model": self._model}

    def _run(self, record):
        try:
            chat = PROVIDERS[self._provider](
                self._http, self._model, instructions.INSTRUCTIONS, instructions.TOOL_DECLARATIONS, instructions.COMPLAINT
            )
            investigation.investigate(chat, self._http, _window(record), record, on_step=lambda: self._save(record))
            record["answered_at"] = time.time()
            if not record["for_game"] and record["outcome"] == "answered" and record["answer"]["fix"] != "none":
                self._follow_fix(record)
        except Exception as error:
            record["problem"] = f"{type(error).__name__}: {error}"
        finally:
            record["status"] = "finished"
            self._save(record)
            self._busy.release()

    def _follow_fix(self, record):
        record["problems_before_fix"] = recovery.problems(self._http)
        record.update(status="waiting-for-approval", approve_before=record["answered_at"] + SECONDS_TO_APPROVE)
        self._save(record)
        decision = self._wait_for_decision(record)
        record["decision"] = decision
        if decision and decision["approved"]:
            record["status"] = "checking-recovery"
            self._save(record)
            record["recovery"] = recovery.wait_for_recovery(self._http)

    def _wait_for_decision(self, record):
        path = self._decisions / f"{record['id']}.json"
        while True:
            decision = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            if decision and "finished_at" in decision:
                return decision
            # A fix that was approved in the last second still needs time to run.
            if time.time() > record["approve_before"] + SECONDS_TO_RUN_FIX:
                return decision
            time.sleep(0.5)

    def _save(self, record):
        path = self._folder / f"{record['id']}.json"
        temporary = path.with_suffix(".new")
        temporary.write_text(json.dumps(record, indent=2), encoding="utf-8")
        os.replace(temporary, path)


def _window(record):
    return Window.ending(record["started_at"], record["window_seconds"])


def create_app(runs):
    app = FastAPI(openapi_url=None)

    @app.post("/runs")
    def start(for_game: bool = False, window_seconds: int = Query(WINDOW_SECONDS, ge=MIN_WINDOW_SECONDS, le=WINDOW_SECONDS)):
        run_id = runs.start(for_game, window_seconds)
        if run_id is None:
            raise HTTPException(409, "An investigation is already running or waiting for approval.")
        return {"id": run_id}

    def saved_run(run_id):
        record = runs.read(run_id) if run_id.replace("-", "").isdigit() else None
        if record is None:
            raise HTTPException(404, "There is no such run.")
        return record

    @app.get("/runs/{run_id}")
    def read(run_id: str):
        return saved_run(run_id)

    @app.get("/runs/{run_id}/evidence")
    def evidence(run_id: str):
        return runs.evidence(saved_run(run_id))

    @app.get("/store")
    def store(since: float):
        return runs.live(since)

    @app.get("/choices")
    def choices():
        return runs.choices()

    return app


def app():
    provider = os.environ["LLM_PROVIDER"]
    if provider not in PROVIDERS:
        raise SystemExit(f"LLM_PROVIDER must be one of: {', '.join(PROVIDERS)}")
    return create_app(Runs(RUNS, DECISIONS, httpx.Client(timeout=10), provider, os.environ["LLM_MODEL"]))
