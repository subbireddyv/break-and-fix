"""Records rounds of the main story with the real model, for the public page:

    python evals/record.py            all nine rounds
    python evals/record.py --from 4   goes on with round 4 after an interruption

The order of the failures was fixed before the first recording. Every round is kept, however it turns out. A round that
breaks for a technical reason is not repeated, and its file says why. The page gets exactly what the browser would have
got every second, so nothing in the replay is made up.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import run as evaluation

EVALS = Path(__file__).resolve().parent
RECORDINGS = EVALS.parent / "ui" / "recorded" / "public" / "rounds"
ROUNDS = EVALS / "games" / "main-test"
# Not "localhost": Windows tries another address first and loses two seconds for each request.
PAGE = "http://127.0.0.1:8080"

ORDER = (
    "slow-query", "consumer-stopped", "payment-errors",
    "consumer-stopped", "payment-errors", "slow-query",
    "payment-errors", "slow-query", "consumer-stopped",
)
# Bought before and after the store breaks. A different pair in each round of three.
ITEMS = (("keyboard", "mouse"), ("mouse", "monitor"), ("monitor", "keyboard"))
SECONDS_AFTER_BUYING = 8
SECONDS_BEFORE_BUYING_AGAIN = 3
SECONDS_BEFORE_A_DECISION = 4
SECONDS_AFTER_THE_END = 20
# The game watches the store this long after the end and saves the round then.
SECONDS_UNTIL_SAVED = 100
MAX_SECONDS_OF_A_ROUND = 12 * 60
# Not part of a round, or different in every reply for no reason that a visitor can see.
LEFT_OUT = ("model", "ready", "notice", "kind")


class Broken(Exception):
    """The round cannot go on for a technical reason."""


class Browser:
    """Talks to the game like the page does."""

    def __init__(self):
        self._cookie = None

    def get(self, path):
        return self._send(path, None)

    def post(self, path, **body):
        return self._send(path, body)

    def _send(self, path, body):
        request = urllib.request.Request(
            f"{PAGE}/api/{path}", None if body is None else json.dumps(body).encode(),
            {"Origin": PAGE, "Content-Type": "application/json", **({"Cookie": self._cookie} if self._cookie else {})})
        with urllib.request.urlopen(request, timeout=10) as response:
            cookie = response.headers.get("Set-Cookie")
            self._cookie = cookie.split(";")[0] if cookie else self._cookie
            return json.load(response)


def difference(before, now):
    """What changed since the last second. Whole states would make the files many times larger."""
    return {
        "set": {name: value for name, value in now.items() if name not in before or before[name] != value},
        "drop": [name for name in before if name not in now],
    }


class Recorder:
    def __init__(self, browser):
        self._browser = browser
        self._last = {}
        self.frames = []

    def look(self):
        state = self._browser.get("state")
        if state["notice"]:
            raise Broken(f"The page said: {state['notice']}")
        kept = {name: value for name, value in state.items() if name not in LEFT_OUT}
        self.frames.append(difference(self._last, kept))
        self._last = kept
        return state

    def watch(self, seconds):
        for _ in range(seconds):
            state = self.look()
            time.sleep(1)
        return state

    def until(self, *steps):
        end = time.monotonic() + MAX_SECONDS_OF_A_ROUND
        while time.monotonic() < end:
            state = self.look()
            if state["step"] in steps:
                return state
            if state["step"] == "start" and "start" not in steps:
                raise Broken("The game ended the round before its end.")
            time.sleep(1)
        raise Broken(f"The round did not reach the step {steps[0]} in time.")


def play(browser, recorder, failure, items):
    right_fix = evaluation.ANSWERS[failure][2]
    fixes = browser.get("choices")["fixes"]
    browser.post("buy", sku=items[0])
    recorder.watch(SECONDS_AFTER_BUYING)
    browser.post("start", kind="main-test", wait="quick")
    recorder.until("main-broken")
    recorder.watch(SECONDS_BEFORE_BUYING_AGAIN)
    browser.post("buy", sku=items[1])
    state = recorder.until("main-deciding", "main-finished")
    while state["step"] == "main-deciding":
        tried = [fix["fix"] for fix in state["fixes"]]
        if state["fix_is_running"] or state["repaired_by"] or (state["fixes"] and state["fixes"][-1]["result"] == "checking"):
            state = recorder.watch(1)
            continue
        recorder.watch(SECONDS_BEFORE_A_DECISION)
        suggested = (state["agent"]["answer"] or {}).get("fix")
        # The fix of the agent runs first, right or wrong. Only when it did not help, the right one follows.
        wanted = suggested if suggested in fixes and suggested not in tried else right_fix
        if wanted in tried or not state["can_try_a_fix"]:
            browser.post("leave")
            state = recorder.until("main-finished")
        else:
            browser.post("fix", attempt=len(tried) + 1, fix=wanted)
            state = recorder.watch(1)
    if state["truth"]["cause"] != evaluation.ANSWERS[failure][0]:
        raise Broken("Another failure ran than the one that was planned.")
    recorder.watch(SECONDS_AFTER_THE_END)
    return state["agent"].get("outcome")


def record(number):
    failure = ORDER[number - 1]
    before = set(ROUNDS.glob("*.json.gz"))
    browser = Browser()
    recorder = Recorder(browser)
    started, problem, model, choices, outcome = datetime.now(UTC), None, None, None, None
    try:
        state = wait_until_free(browser)
        model, choices = state["model"], browser.get("choices")
        outcome = play(browser, recorder, failure, ITEMS[(number - 1) // 3])
    except Exception as error:
        # Whatever went wrong, the round is kept and says why.
        problem = f"{type(error).__name__}: {error}"
    finally:
        wait_until_saved(browser)
    saved = sorted(set(ROUNDS.glob("*.json.gz")) - before)
    recording = {
        "format": 1,
        "number": number,
        # The file with everything about this round in evals/games/main-test.
        "round": saved[-1].name.split(".")[0] if saved else None,
        "planned_failure": failure,
        "recorded_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": model,
        "problem": problem,
        "choices": choices,
        "frames": recorder.frames,
    }
    RECORDINGS.mkdir(parents=True, exist_ok=True)
    path = RECORDINGS / f"{number}.json"
    path.write_text(json.dumps(recording, separators=(",", ":"), ensure_ascii=False), encoding="utf-8", newline="\n")
    print(f"Round {number}, {failure}: {problem or 'complete'}, {len(recorder.frames)} seconds, {path.stat().st_size // 1024} KB", flush=True)
    return outcome


def wait_until_free(browser):
    end = time.monotonic() + 5 * 60
    while time.monotonic() < end:
        state = browser.get("state")
        if state["ready"] and state["step"] == "start" and state["store"] and evaluation.failure_status()["failure"] is None:
            return state
        time.sleep(1)
    raise Broken("The store was not free.")


def wait_until_saved(browser):
    """The page stays in contact, because a round without contact is dropped."""
    end = time.monotonic() + SECONDS_UNTIL_SAVED
    while time.monotonic() < end:
        try:
            if browser.get("state")["step"] not in ("start", "main-finished"):
                browser.post("leave")
        except OSError:
            pass
        time.sleep(1)
    try:
        if browser.get("state")["step"] == "main-finished":
            browser.post("leave")
    except OSError:
        pass


def start_game(first):
    order = ",".join(ORDER[first - 1:])
    subprocess.run(
        ["docker", "compose", "-f", "compose.yaml", "-f", "infra/recording.yaml", "up", "--build", "--force-recreate", "--no-deps",
         "--detach", "--wait", "game"], cwd=EVALS.parent, env={**os.environ, "FAILURE_ORDER": order}, check=True, capture_output=True)


def main():
    parser = argparse.ArgumentParser(description="Records nine rounds for the public page.")
    parser.add_argument("--from", dest="first", type=int, default=1, choices=range(1, len(ORDER) + 1))
    first = parser.parse_args().first
    start_game(first)
    for number in range(first, len(ORDER) + 1):
        if (RECORDINGS / f"{number}.json").exists():
            sys.exit(f"Stopped: round {number} was already recorded, and no recording is replaced.")
        used = evaluation.requests_used()
        if used + evaluation.MAX_REQUESTS_PER_RUN > evaluation.MAX_TOTAL_REQUESTS:
            sys.exit(f"Stopped: {used} of {evaluation.MAX_TOTAL_REQUESTS} model requests are used.")
        if record(number) == "quota-reached":
            sys.exit(f"Stopped: the free limit is used up for now. Go on later with --from {number + 1}.")
    print(f"Requests used in total: {evaluation.requests_used()}")


if __name__ == "__main__":
    main()
