import json

import pytest

from game.engine import Game
from game.parts import Refused
from game.storage import Storage

CHOICES = {
    "complaint": "Orders are slow.",
    "causes": {"consumer-stopped": "", "payments-errors": "", "slow-database-queries": "", "memory-pressure": "", "no-problem": ""},
    "services": ["inventory", "orders", "payments", "none", "not-sure"],
    "fixes": {"end-blocking-sessions": "", "restore-payments-permissions": "", "start-inventory-reader": "", "refresh-stock-statistics": ""},
    "not_sure": "not-sure",
    "no_problem": "no-problem",
    "no_service": "none",
    "no_fix": "none",
    "model": "test-model",
}
RIGHT_FIX = "end-blocking-sessions"
WRONG_FIX = "refresh-stock-statistics"
RIGHT = {"cause": "slow-database-queries", "service": "inventory", "fix": RIGHT_FIX}
AGENT_ANSWER = {**RIGHT, "fix": WRONG_FIX, "confidence": "high", "explanation": "The agent explains.", "evidence": []}


class World:
    """Stands in for the controls, the agent and the fixes, with a clock that the test moves."""

    def __init__(self, folder):
        self.folder = folder
        self.now = 1_800_000_000.0
        self.calls = []
        self.failure = None
        self.failure_ends_at = 0
        self.orders = "stopped"
        self.normal_since = None
        self.broken = set()
        self.run_seconds = 20
        self.run_changes = {}
        self.run_started_at = None
        self.repairs = {RIGHT_FIX}
        self.repaired_at = None

    # Controls

    def status(self):
        self._may_fail("status")
        if self.failure and self.now >= self.failure_ends_at:
            self.failure, self.normal_since = None, self.now
        normal = self.now - self.normal_since if self.normal_since is not None and not self.failure else 0
        return {"failure": self.failure, "orders": self.orders, "normal_seconds": int(normal),
                "seconds_left": int(self.failure_ends_at - self.now) if self.failure else None}

    def start(self, failure=None):
        # The controls and the agent both have a start.
        if failure is None:
            return self._start_run()
        self.calls.append("break")
        self.failure, self.failure_ends_at, self.repaired_at = failure, self.now + 600, None
        self._may_fail("break")
        return True

    def reset(self):
        self._may_fail("reset")
        self.calls.append("reset")
        self.failure, self.normal_since = None, self.now

    def start_orders(self):
        self.calls.append("orders on")
        if self.orders == "stopped":
            self.orders, self.normal_since = "running", self.now

    def stop_orders(self):
        self.calls.append("orders off")
        self.orders, self.normal_since = "stopped", None

    # Agent

    def choices(self):
        self._may_fail("choices")
        return CHOICES

    def _start_run(self):
        self._may_fail("agent")
        self.run_started_at = self.now
        return "20260101-120000"

    def evidence(self, run_id):
        self._may_fail("evidence")
        return {"start": 0, "end": 240, "metrics": [], "logs": [], "traces": []}

    def live(self, since):
        fixed = self.failure is None or (self.repaired_at is not None and self.now >= self.repaired_at + 10)
        return {"problems": [] if fixed else ["no orders are being finished"], "metrics": []}

    # Fixes

    def descriptions(self):
        return {name: f"What {name} does" for name in CHOICES["fixes"]}

    def run(self, run_id, attempt=None, fix=None):
        if fix is None:
            return self._read_run()
        self._may_fail("fix")
        self.calls.append(f"fix {attempt} {fix}")
        if fix in self.repairs:
            self.repaired_at = self.now
        return {"worked": True, "detail": "Done."}

    def _read_run(self):
        run = {"id": "20260101-120000", "model": "test-model", "model_version": "test-model", "status": "investigating",
               "requests": 3, "tool_calls": []}
        if self.now >= self.run_started_at + self.run_seconds:
            run.update(status="finished", outcome="answered", answer=AGENT_ANSWER, seconds=self.run_seconds)
            run.update(self.run_changes)
        return run

    def _may_fail(self, part):
        if part in self.broken:
            raise Refused(f"{self.failure} in {part}")

    # The game

    def new_game(self, failure="slow-query"):
        self.game = Game(self, self, self, Storage(self.folder / "results", self.folder), clock=lambda: self.now,
                         choose=lambda names: failure)
        return self.game

    def let_pass(self, seconds, player=None):
        for _ in range(int(seconds)):
            self.now += 1
            if player:
                self.game.state(player)
            self.game.tick()

    def step(self, player="anna"):
        return self.game.state(player)["step"]

    def play_until_evidence(self, player="anna", kind="visitor"):
        self.game.state(player)
        self.game.tick()
        self.game.start(player, kind)
        self.let_pass(310, player)
        assert self.step(player) == "investigating"
        self.game.evidence(player)

    def play_until_repair(self, player="anna", answer=RIGHT):
        self.play_until_evidence(player)
        self.let_pass(30, player)
        self.game.answer(player, answer)
        self.game.tick()
        assert self.step(player) == "repairing"

    def results(self):
        import gzip
        return [json.loads(gzip.decompress(path.read_bytes())) for path in sorted((self.folder / "results").rglob("*.json.gz"))]


@pytest.fixture
def world(tmp_path):
    world = World(tmp_path)
    world.new_game()
    return world
