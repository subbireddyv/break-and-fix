"""Checks the evidence of an answer against what the tools really returned."""

import re
from dataclasses import dataclass

# Longer than "inventory:", because the name of a service alone would be found in almost any result.
MIN_QUOTE_CHARACTERS = 11
LEFT_OUT = ("...", "\u2026")


@dataclass(frozen=True)
class Result:
    tool: str
    text: str


def _one_line(text):
    return " ".join(text.split())


def is_real(item, results):
    """Whether the quote is in the result it names. This proves that the text is real, not that it explains anything."""
    if not isinstance(item, dict):
        return False
    result_id, quote = item.get("result_id"), item.get("quote")
    if not isinstance(result_id, str) or not isinstance(quote, str) or result_id not in results:
        return False
    result, quote = results[result_id], _one_line(quote)
    if len(quote) < MIN_QUOTE_CHARACTERS:
        return False
    text = _one_line(result.text)
    if result.tool == "read_metric":
        # Compared as whole words, because the start of a number is a different number.
        return f" {quote} " in f" {text} " or _is_shortened_line(quote, result.text)
    return quote in text


def _is_shortened_line(quote, text):
    """Whether the quote is one line of a metric with some values left out: the service, then time=value pairs."""
    service, *rest = quote.split()
    pairs = [word for word in rest if word not in LEFT_OUT]
    if not pairs or not all(re.fullmatch(r"\d\d:\d\d:\d\d=\S+", pair) for pair in pairs):
        return False
    for line in text.splitlines():
        name, *values = line.split() or [""]
        if name == service and name.endswith(":"):
            return set(pairs) <= set(values)
    return False
