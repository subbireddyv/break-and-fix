"""Every link from one document of the project to another file or heading has to work."""

import re
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md")), *sorted((ROOT / "evals").glob("*.md"))]
LINK = re.compile(r"\]\(([^)\s]+)\)")
CODE_BLOCK = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)


def text_of(path):
    return CODE_BLOCK.sub("", path.read_text(encoding="utf-8"))


def anchors(text):
    """The names that GitHub gives to the headings of a document. A repeated heading gets a number."""
    found = set()
    for heading in re.findall(r"^#{1,6} +(.+?) *$", text, re.MULTILINE):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        name = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        unique, number = name, 0
        while unique in found:
            number += 1
            unique = f"{name}-{number}"
        found.add(unique)
    return found


def broken_links(path):
    broken = []
    for link in LINK.findall(text_of(path)):
        if re.match(r"[a-z]+:", link):
            continue
        file, _, anchor = unquote(link).partition("#")
        target = path.parent / file if file else path
        if not target.exists() or (anchor and target.suffix == ".md" and anchor not in anchors(text_of(target))):
            broken.append(link)
    return broken


class LinksTest(unittest.TestCase):
    def test_every_link_inside_the_project_works(self):
        for path in DOCUMENTS:
            with self.subTest(document=path.relative_to(ROOT).as_posix()):
                self.assertEqual(broken_links(path), [])

    def test_names_headings_like_github(self):
        text = "# Run 14: `memory-pressure`\n## What's new?\n## Limits\n### Limits\n"
        self.assertEqual(anchors(text), {"run-14-memory-pressure", "whats-new", "limits", "limits-1"})


if __name__ == "__main__":
    unittest.main()
