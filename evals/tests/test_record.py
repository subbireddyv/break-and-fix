import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import record
import run

CHOICES = {"fixes": {"end-blocking-sessions": "", "refresh-stock-statistics": ""}}
TRUTH = {"cause": "slow-database-queries"}


def state(step, **changes):
    return {"model": "m", "ready": True, "notice": None, "kind": "main-test", "step": step, "now": 1.0, **changes}


def deciding(fix, fixes=(), **changes):
    return state("main-deciding", agent={"answer": fix and {"fix": fix}}, fixes=list(fixes), fix_is_running=False,
                 repaired_by=None, can_try_a_fix=True, **changes)


def failed(fix):
    return {"fix": fix, "result": "not-recovered"}


class Game:
    """Answers like the server. A fix or leaving moves it to the next part."""

    def __init__(self, *parts):
        self.parts, self.posts = list(parts), []

    def get(self, path):
        return CHOICES if path == "choices" else self.parts[0]

    def post(self, path, **body):
        self.posts.append((path, body))
        if path in ("start", "fix", "leave"):
            self.parts.pop(0)


class RecordTest(unittest.TestCase):
    def setUp(self):
        for name in ("SECONDS_AFTER_BUYING", "SECONDS_BEFORE_BUYING_AGAIN", "SECONDS_BEFORE_A_DECISION", "SECONDS_AFTER_THE_END"):
            self.enterContext(mock.patch.object(record, name, 1))
        self.enterContext(mock.patch.object(record.time, "sleep"))

    def play(self, *parts):
        game = Game(state("start"), *parts)
        recorder = record.Recorder(game)
        # The store breaks first. This script goes on by itself after the first look.
        until = recorder.until
        recorder.until = lambda *steps: None if steps == ("main-broken",) else until(*steps)
        record.play(game, recorder, "slow-query", ("mouse", "monitor"))
        return [body["fix"] for path, body in game.posts if path == "fix"], recorder.frames

    def test_each_failure_is_recorded_three_times(self):
        self.assertEqual(Counter(record.ORDER), {failure: 3 for failure in run.ANSWERS})

    def test_the_fix_of_the_agent_runs_first_even_when_it_is_wrong(self):
        fixes, _ = self.play(deciding("refresh-stock-statistics"),
                             deciding("refresh-stock-statistics", [failed("refresh-stock-statistics")]),
                             state("main-finished", truth=TRUTH, agent={}))
        self.assertEqual(fixes, ["refresh-stock-statistics", "end-blocking-sessions"])

    def test_without_a_suggestion_the_right_fix_runs(self):
        fixes, _ = self.play(deciding(None), state("main-finished", truth=TRUTH, agent={}))
        self.assertEqual(fixes, ["end-blocking-sessions"])

    def test_another_failure_than_planned_is_a_technical_problem(self):
        with self.assertRaises(record.Broken):
            self.play(deciding(None), state("main-finished", truth={"cause": "payments-errors"}, agent={}))

    def test_a_frame_holds_only_what_changed(self):
        game = Game(state("start", order=None), state("start", now=2.0))
        recorder = record.Recorder(game)
        recorder.look()
        game.parts.pop(0)
        recorder.look()
        self.assertEqual(recorder.frames, [
            {"set": {"step": "start", "now": 1.0, "order": None}, "drop": []},
            {"set": {"now": 2.0}, "drop": ["order"]},
        ])

    def test_a_round_that_was_ended_by_the_game_is_a_technical_problem(self):
        with self.assertRaises(record.Broken):
            record.Recorder(Game(state("start"))).until("main-deciding")


if __name__ == "__main__":
    unittest.main()
