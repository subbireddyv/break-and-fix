"""Checks the evidence of an answer against what the tools really returned."""

# Longer than the name of any service, because a name alone would be found in almost any result.
MIN_QUOTE_CHARACTERS = 10


def _one_line(text):
    return " ".join(text.split())


def is_real(item, results):
    """Whether the quote is in the result it names. This proves that the text is real, not that it explains anything."""
    if not isinstance(item, dict):
        return False
    result_id, quote = item.get("result_id"), item.get("quote")
    if not isinstance(result_id, str) or not isinstance(quote, str):
        return False
    quote = _one_line(quote)
    return len(quote) >= MIN_QUOTE_CHARACTERS and quote in _one_line(results.get(result_id, ""))
