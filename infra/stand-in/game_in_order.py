"""Starts the game for tests and recordings: the failures come in a fixed order instead of at random."""

import itertools
import os

from game import engine, server
from game.failures import FAILURES


def app():
    if os.environ.get("SHORT_WAIT") == "yes":
        # The controls themselves ask for 60 seconds of normal orders.
        engine.NORMAL_SECONDS = {"quick": 65, "full": 65}
    chosen = os.environ.get("FAILURE_ORDER")
    order = itertools.cycle(chosen.split(",") if chosen else sorted(FAILURES))
    return server.app(choose=lambda names: next(order))
