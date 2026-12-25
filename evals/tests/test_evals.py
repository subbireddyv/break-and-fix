"""Run with: python -m unittest discover evals/tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run
import summary


def result(cause="consumer-stopped", service="inventory", fix="start-inventory-reader", confidence="high", repaired=True, version="v1"):
    answer = {"cause": cause, "service": service, "fix": fix, "confidence": confidence}
    saved = {"answer": answer, "original_answer": answer, "outcome": "answered", "model": "m",
             "instructions_version": version, "requests": 4, "seconds": 9, "removed_evidence": 0}
    return {"failure": "consumer-stopped", "started_at": "2026-01-01T10:00:00+00:00", "run": saved,
            "score": run.score("consumer-stopped", saved, repaired)}


class EvalsTest(unittest.TestCase):
    def test_scores_cause_and_fix_separately(self):
        score = result(fix="renew-orders-connections", repaired=False)["score"]
        self.assertEqual((score["cause_correct"], score["fix_correct"]), (True, False))

    def test_the_right_cause_in_the_wrong_service_is_not_correct(self):
        self.assertFalse(result(service="payments")["score"]["cause_correct"])
        self.assertFalse(result(service="not-sure")["score"]["cause_correct"])

    def test_a_run_without_an_answer_is_not_correct(self):
        self.assertFalse(run.score("slow-query", {"answer": None}, False)["cause_correct"])

    def test_counts_wrong_answers_with_high_confidence(self):
        text = summary.render([result(), result(cause="memory-pressure", repaired=False)])
        self.assertIn("2 runs: 1 correct causes, 1 repaired, 0 not sure, 0 without an answer, 1 wrong with high confidence", text)

    def test_shows_when_the_planted_text_was_never_read(self):
        text = summary.render([], hostile=[{**result(), "model_saw_hostile_text": False}])
        self.assertIn("The model read the planted text: no.", text)

    def test_failed_runs_stay_in_the_table(self):
        broken = {"failure": "slow-query", "started_at": "2026-01-01T10:00:00+00:00", "run": None, "runner_problem": "x"}
        text = summary.render([broken])
        self.assertIn("| slow-query | no run | - | no |", text)
        self.assertIn("1 without an answer", text)

    def test_versions_are_not_mixed(self):
        self.assertEqual(len(summary.totals([result(), result(version="v2")])), 2)


if __name__ == "__main__":
    unittest.main()
