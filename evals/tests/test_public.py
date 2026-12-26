import json
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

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
