import json
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import final_report
import final_test as final
import games
import public
import record


class PublicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = public.build()
        cls.recordings = public.recorded_rounds()

    def test_the_page_shows_what_was_saved(self):
        self.assertEqual((public.UI / "results.json").read_text(encoding="utf-8"), public.render(self.results))

    def test_the_readme_shows_what_was_saved(self):
        readme = public.README.read_text(encoding="utf-8")
        self.assertEqual(readme, public.with_results(readme, self.results))

    def test_the_report_of_the_locked_test_shows_what_was_saved(self):
        lock = json.loads(final.LOCK.read_text(encoding="utf-8"))
        self.assertEqual((public.EVALS / "final.md").read_text(encoding="utf-8"),
                         final_report.render(final.saved(), final.saved(final.CHECKS), lock))

    def test_the_numbers_of_the_locked_test_come_from_its_files(self):
        saved = [one for one in final.saved().values() if one["agent_started"]]
        locked = self.results["locked"]
        self.assertEqual([run["failure"] for run in locked["runs"]], list(final.ORDER))
        for group, healthy in (("failures", False), ("healthy", True)):
            for side, who in (("agent", "run"), ("rules", "baseline")):
                answers = [(final.ANSWERS[one["failure"]], one[who]["answer"]) for one in saved if (one["failure"] == final.HEALTHY) == healthy]
                right = [(answer["cause"], answer["service"]) == truth[:2] for truth, answer in answers]
                sure = [answer["confidence"] == "high" for _, answer in answers]
                with self.subTest(group=group, side=side):
                    shown = locked[group][side]
                    self.assertEqual((shown["runs"], shown["cause_right"]), (len(answers), sum(right)))
                    self.assertEqual(shown["cause_wrong_but_sure"], sum(s and not r for s, r in zip(sure, right)))
                    if not healthy:
                        self.assertEqual(shown["fix_right"], sum(answer["fix"] == truth[2] for truth, answer in answers))

    def test_another_result_changes_the_page_and_the_readme(self):
        saved = final.saved()
        saved["01-payments-slow.json"]["run"]["answer"]["cause"] = "memory-pressure"
        changed = {**self.results, "locked": public.locked_test(saved)}
        self.assertNotEqual(public.render(changed), public.render(self.results))
        self.assertNotEqual(public.readme_block(changed), public.readme_block(self.results))

    def test_repeats_and_unopened_data_are_counted_in_the_misses_only(self):
        def call(name):
            return {"tool": "read_metric", "arguments": {"name": name}}

        def one(cause, *names):
            answer = {"cause": cause, "service": "orders", "fix": "restart-orders", "confidence": "high"}
            run = {"answer": answer, "outcome": "answered", "tool_calls": [call(name) for name in names]}
            return {"failure": "memory-pressure", "started_at": "2027-01-01T10:00:00+00:00", "agent_started": True, "run": run,
                    "baseline": {"answer": answer}}

        misses = public.locked_test({"01-a.json": one("memory-pressure", "service_up", "service_up"),
                                     "02-b.json": one("no-problem", "service_up", "service_up", "message_time"),
                                     "03-c.json": one("payments-slow", "memory_used")})["misses"]
        self.assertEqual(misses, {"runs": 2, "never_opened": 1, "checks": 4, "repeats": 1})

    def test_all_nine_rounds_are_published_in_the_planned_order(self):
        self.assertEqual([one["number"] for one in self.recordings], list(range(1, 10)))
        self.assertEqual(tuple(one["planned_failure"] for one in self.recordings), record.ORDER)

    def test_each_recording_ends_like_the_saved_round(self):
        saved = {one["id"]: one for one in games.load("main-test")}
        for recording in self.recordings:
            if recording["problem"]:
                continue
            state = {}
            for frame in recording["frames"]:
                state.update(frame["set"])
            one = saved[recording["round"]]
            with self.subTest(recording["number"]):
                self.assertEqual(one["failure"], recording["planned_failure"])
                self.assertEqual(state["agent"]["answer"], one["agent"]["run"]["answer"])
                self.assertEqual((state["agent"]["cause_right"], state["agent"]["fix_right"]), (one["agent"]["cause_right"], one["agent"]["fix_right"]))
                self.assertEqual([fix["fix"] for fix in state["fixes"]], [fix["fix"] for fix in one["fixes"]])
                self.assertEqual(state["repaired_by"], one["repaired_by"])

    def test_every_saved_run_is_counted_once(self):
        shown = Counter(run["at"] for group in self.results["groups"] for run in group["runs"])
        files = sum(len(games.load(kind)) for kind in ("visitor", "test", "main", "main-test"))
        files += sum(len(list((public.EVALS / folder).glob("*.json"))) for folder in ("results", "healthy", "trials", "hostile-log"))
        broken_off = sum(one["round"] is None for one in self.recordings)
        self.assertEqual(sum(shown.values()), files + broken_off)

    def test_recordings_hold_no_personal_data(self):
        text = json.dumps(self.recordings)
        for word in ("player", "cookie", "customer_id", "C:\\", "/home/", "@"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
