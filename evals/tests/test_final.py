import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import final_report
import final_test as final


def record(cause="malformed-message", service="orders", fix="skip-unreadable-message", confidence="high"):
    return {"answer": {"cause": cause, "service": service, "fix": fix, "confidence": confidence}, "outcome": "answered",
            "requests": 5, "seconds": 9, "model_version": "m"}


def saved_run(failure="bad-message", run=None, baseline=None, **changes):
    return {"failure": failure, "started_at": "2027-01-01T10:00:00+00:00", "agent_started": True, "run": run or record(),
            "baseline": baseline or record(), "repaired": True, **changes}


class FinalTest(unittest.TestCase):
    def test_every_block_has_each_failure_and_one_healthy_store(self):
        self.assertEqual(len(final.ORDER), 18)
        for start in (0, 6, 12):
            self.assertEqual(sorted(final.ORDER[start:start + 6]), sorted(final.ANSWERS))
        self.assertTrue(all(one != other for one, other in zip(final.ORDER, final.ORDER[1:])))

    def test_goes_on_with_the_first_run_without_a_result(self):
        self.assertEqual(final.next_run({}), (1, "payments-slow"))
        stopped = saved_run(run={"outcome": "quota-reached", "requests": 3})
        results = {"01-payments-slow.json": stopped, "02-bad-message.json": saved_run(agent_started=False)}
        self.assertEqual(final.next_run(results), (2, "bad-message"))

    def test_an_attempt_that_never_started_is_kept(self):
        path = mock.MagicMock()
        path.exists.return_value = True
        path.stem = "02-bad-message"
        path.with_name.return_value.exists.side_effect = [True, False]
        final.set_aside_unstarted(path)
        path.with_name.assert_called_with("02-bad-message-not-started-2.json")
        path.rename.assert_called_once()

    def test_keeps_ten_requests_free_for_a_run(self):
        final.check_budget(180, 90)
        for used, today in ((181, 0), (0, 91)):
            with self.assertRaises(final.Stop):
                final.check_budget(used, today)

    def test_a_day_ends_at_midnight_in_california(self):
        runs = [[datetime(2027, 1, 2, 7, 59, tzinfo=UTC).timestamp(), 5], [datetime(2027, 1, 2, 8, 1, tzinfo=UTC).timestamp(), 7]]
        with mock.patch.object(final.evaluation, "compose", return_value=str(runs)):
            self.assertEqual(final.requests_today(datetime(2027, 1, 2, 9, tzinfo=UTC)), 7)

    def test_names_what_differs_from_the_lock(self):
        locked = {"model": "a", "files": {"agent": "1", "store": "2"}}
        self.assertEqual(final.differences(locked, {"model": "a", "files": {"agent": "1", "store": "3"}}), ["files: store"])
        self.assertEqual(final.differences(locked, {**locked, "model": "b"}), ["model"])

    def test_scores_both_in_the_same_way(self):
        def score(**changes):
            return final.score(final.ANSWERS, "bad-message", record(**changes))

        self.assertTrue(score()["cause_right"] and score()["fix_right"])
        self.assertFalse(score(service="payments")["cause_right"])
        self.assertTrue(score(service="payments")["sure_but_wrong"])
        self.assertEqual(score(cause="not-sure")["result"], "not-sure")
        self.assertFalse(score(cause="not-sure")["sure_but_wrong"])
        self.assertEqual(final.score(final.ANSWERS, "bad-message", {"outcome": "quota-reached"})["result"], "no-answer")

    def test_the_report_separates_healthy_and_uncounted_runs(self):
        lock = {"model": "m", "instructions_version": "v", "locked_at": "t", "order": list(final.ORDER)}
        healthy = saved_run("healthy", record("no-problem", "none", "none"), record("no-problem", "none", "none"), repaired=None)
        text = final_report.render(
            {"01-payments-slow.json": saved_run("payments-slow", run={"outcome": "quota-reached", "requests": 3}, repaired=False),
             "02-bad-message.json": saved_run(), "03-healthy.json": healthy,
             "04-memory-pressure.json": saved_run("memory-pressure", agent_started=False)}, {}, lock)
        self.assertIn("Runs so far: 3 of 18", text)
        self.assertIn("| Agent | 1 of 2 | 1 of 2 | 0 | 1 | 0 |", text)
        self.assertIn("| Baseline | 1 of 2 | 1 of 2 | 0 | 0 | 1 |", text)
        self.assertIn("| Agent | 1 of 1 | 1 of 1 | 0 | 0 | 0 |", text)
        self.assertIn("## Not counted", text)
        self.assertIn("finding the right fix is easier here", " ".join(text.split()))

    def test_the_report_gives_the_reason_of_each_problem(self):
        self.assertEqual(final_report.problems_of(saved_run()), [])
        stopped = saved_run(run={"outcome": "model-failed", "requests": 3, "problem": "The model answered 503:\n busy"})
        self.assertEqual(final_report.problems_of(stopped), ["No answer of the agent: model-failed. The model answered 503: busy"])
        without_evidence = {**record("not-sure", "not-sure", "none", "low"), "original_answer": record()["answer"]}
        self.assertIn("with high confidence", final_report.problems_of(saved_run(run=without_evidence))[0])
        broken = saved_run(baseline={"problem": "no data"}, runner_problem="RuntimeError: x", ended_by_time_limit=True)
        self.assertEqual(final_report.problems_of(broken), ["No answer of the baseline: no data",
                                                            "The failure reached its time limit.", "Problem of the runner: RuntimeError: x"])


if __name__ == "__main__":
    unittest.main()
