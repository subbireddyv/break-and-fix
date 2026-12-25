"""What the investigation needs from a model. Another provider needs one class like GeminiChat."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Call:
    name: str
    arguments: dict
    id: str | None = None


class ModelFailed(Exception):
    """The model cannot be used."""


class QuotaReached(Exception):
    """The free limit for today is used up."""


class TryLater(Exception):
    """The same request may work after a pause."""

    def __init__(self, seconds, message, quota=False):
        super().__init__(message)
        self.seconds = seconds
        self.quota = quota
