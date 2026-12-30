"""The picture of the locked test in the README has to show the same numbers as evals/final.md."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROW = re.compile(r"^\| ([a-z-]+) \| (\d of 3) \| \d of 3 \| (\d of 3) \| \d of 3 \|$", re.MULTILINE)
TOTAL = re.compile(r"^\| (?:Agent|Baseline) \| (\d+ of 15) \|", re.MULTILINE)


class PictureTest(unittest.TestCase):
    def setUp(self):
        report = (ROOT / "evals" / "final.md").read_text(encoding="utf-8")
        self.rows = ROW.findall(report)
        self.totals = TOTAL.findall(report)
        self.picture = (ROOT / "docs" / "locked-test.svg").read_text(encoding="utf-8")

    def test_the_picture_shows_the_numbers_of_the_report(self):
        self.assertEqual(len(self.rows), 5)
        texts = re.findall(r"<text[^>]*>([^<]*)</text>", self.picture)
        numbers = [text for text in texts if re.fullmatch(r"\d+ of \d+", text)]
        self.assertEqual(numbers, [number for _, *pair in self.rows for number in pair] + self.totals)
        names = [name for name, *_ in self.rows]
        self.assertEqual([text for text in texts if text in names], names)

    def test_the_squares_fit_the_numbers(self):
        squares = re.findall(r'<rect class="(right|missed)"', self.picture)
        expected = []
        for _, *pair in self.rows:
            for number in pair:
                right = int(number[0])
                expected += ["right"] * right + ["missed"] * (3 - right)
        self.assertEqual(squares, expected)

    def test_the_text_for_people_who_cannot_see_the_picture_has_the_numbers_too(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        text = re.search(r"!\[([^\]]*)\]\(docs/locked-test\.svg\)", readme).group(1)
        for name, agent, rules in self.rows:
            self.assertIn(f"{name} {agent}", text)
            self.assertEqual(rules, "3 of 3")
        self.assertEqual(re.findall(r"\d+ of 15", text), self.totals)


if __name__ == "__main__":
    unittest.main()
