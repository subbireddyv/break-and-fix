import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "game"))

import games
import run
from game import plain
from game.failures import FAILURES


def played(kind="visitor", model="real-model", **changes):
    answer = {"cause": "consumer-stopped", "service": "inventory", "fix": "start-inventory-reader", "confidence": "high"}
    return {
        "id": "20260101-100000", "kind": kind, "failure": "consumer-stopped", "outcome": "played", "winner": "visitor",
        "visitor": {"answer": answer, "cause_right": True, "fix_right": True, "seconds": 50.0},
        "agent": {"run": {"model": model, "outcome": "answered", "answer": answer, "requests": 4, "seconds": 9},
                  "cause_right": False, "fix_right": False, "seconds": 9},
        "fixes": [], "repaired_by": None, **changes,
    }


class GamesTest(unittest.TestCase):
    def test_the_game_and_the_evaluation_have_the_same_answers(self):
        self.assertEqual({name: (one["cause"], one["service"], one["fix"]) for name, one in FAILURES.items()}, run.ANSWERS)

    def test_every_cause_and_fix_has_plain_words(self):
        source = (Path(__file__).resolve().parents[2] / "agent" / "investigator" / "choices.py").read_text(encoding="utf-8")
        lists = {}
        exec(source, lists)
        self.assertEqual(set(plain.CAUSES), set(lists["CAUSES"]))
        self.assertEqual(set(plain.FIXES), set(lists["FIXES"]))

    def test_a_stand_in_round_does_not_count_even_in_the_wrong_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "visitor").mkdir()
            rounds = [played(), played(model="stand-in"), played(kind="stand-in"), played(kind="test")]
            for number, one in enumerate(rounds):
                (Path(folder) / "visitor" / f"{number}.json.gz").write_bytes(gzip.compress(json.dumps(one).encode()))
            self.assertEqual(games.load("visitor", Path(folder)), [played()])

    def test_test_rounds_are_not_visitor_results(self):
        visitors, tests = games.render([], [played(kind="test")]).split("## Game: test rounds")
        self.assertIn("- Rounds started by visitors: 0", visitors)
        self.assertIn("- Rounds: 1", tests)

    def test_rounds_without_an_answer_stay_in_the_list(self):
        text = games.render([played(), played(outcome="abandoned", visitor=None, agent=None, winner=None)], [])
        self.assertIn("- Rounds started by visitors: 2", text)
        self.assertIn("- Right cause and service: 1 of 1", text)
        self.assertIn("| abandoned | - |", text)

    def test_main_rounds_are_counted_apart_with_the_decision(self):
        main = {"visitor": None, "winner": None, "wait": "quick", "main": {"declined": False}}
        approved = played(kind="main", fixes=[{"fix": "start-inventory-reader"}], repaired_by="start-inventory-reader", **main)
        other = played(kind="main", fixes=[{"fix": "end-blocking-sessions"}], **main)
        declined = played(kind="main", **{**main, "main": {"declined": True}})
        text = games.render([], [], [approved, other, declined], [])
        self.assertEqual([games.decision(one) for one in (approved, other, declined)], ["approved", "chose another fix", "declined"])
        self.assertIn("- The visitor declined it: 1 of 3", text)
        self.assertIn("- A fix repaired the store: 1 of 3", text)
        self.assertIn("- Rounds started by visitors: 0", text)

    def test_an_agent_that_is_wrong_and_sure_is_reported(self):
        self.assertIn("- Wrong with high confidence: 1 of 1", games.render([played()], []))


if __name__ == "__main__":
    unittest.main()
