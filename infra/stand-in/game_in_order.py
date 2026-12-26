"""Starts the game for tests with the stand-in: the failures come in a fixed order instead of at random."""

import itertools
import os

from game import engine, server
from game.failures import FAILURES


def app():
    if os.environ.get("SHORT_WAIT") == "yes":
        # The controls themselves ask for 60 seconds of normal orders.
        engine.NORMAL_SECONDS = {"quick": 65, "full": 65}
    order = itertools.cycle(sorted(FAILURES))
    return server.app(choose=lambda names: next(order))
