import re

from investigator import instructions
from investigator.choices import CAUSES, FIXES


def test_the_model_is_not_told_the_clues():
    """These words come from the list of clues. They would tell the model how to separate the failures."""
    text = instructions.full_text().lower()
    for clue in ("permission denied", "3 seconds", "locked", "stock table is", "retried", "every second", "from 2 to 1", "pending",
                 "injected", "on purpose", "break-and-fix", "warns", "table payments"):
        assert not re.search(rf"\b{clue}\b", text), clue


def test_the_lists_are_in_alphabetical_order():
    assert list(CAUSES) == sorted(CAUSES)
    assert list(FIXES) == sorted(FIXES)


def test_a_change_gives_a_new_version(monkeypatch):
    before = instructions.version()
    monkeypatch.setattr(instructions, "INSTRUCTIONS", instructions.INSTRUCTIONS + " ")
    assert instructions.version() != before
