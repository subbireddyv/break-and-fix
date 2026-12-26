"""The long-running program behind the faults command.

It listens on two Unix sockets and opens no network port. The command uses one of them inside this container. The
game uses the other one, which is on a volume that only the game shares and takes fewer commands.
"""

import json
import os
import signal
import socketserver
import sys
import threading
import time

from controls import cleanup, shop
from controls.failures import FAILURES
from controls.orders import OrderFlow
from controls.state import State

SOCKET = "/tmp/controls.sock"
GAME_SOCKET = "/run/controls/game.sock"
CLEANUP_INTERVAL_SECONDS = 30
MAX_FAILURE_SECONDS = 5 * 60
# A visitor needs time to read, to answer and to try up to three fixes.
GAME_FAILURE_SECONDS = 10 * 60
NORMAL_SECONDS_BEFORE_FAILURE = 60


class Refused(Exception):
    pass


class Controls:
    def __init__(self, state):
        self._state = state
        self._orders = OrderFlow(state)
        # Held while a failure starts or resets and while orders are deleted, so the two never overlap.
        self._lock = threading.RLock()

    def recover(self):
        """Undoes a failure that was active when this program last ended."""
        if self._state.get("failure") is not None:
            self._reset()

    def run_in_background(self):
        threading.Thread(target=self._orders.run, daemon=True).start()
        threading.Thread(target=self._upkeep, daemon=True).start()

    def handle(self, command):
        match command:
            case ["status"]:
                return self._status()
            case ["check"]:
                return {"cause_present": self._cause_is_present()}
            case ["start", name]:
                return self._start(name, MAX_FAILURE_SECONDS)
            case ["start", name, "--seconds", seconds]:
                return self._start(name, min(int(seconds), MAX_FAILURE_SECONDS))
            case ["reset"]:
                self._reset()
                return {"message": "Everything is back to normal. Waiting orders will now finish."}
            case ["orders", "start"]:
                self._orders.start()
                return {"message": "Orders are flowing. They stop by themselves after one hour."}
            case ["orders", "stop"]:
                self._orders.stop()
                return {"message": "Orders stopped."}
            case ["orders", "clean"]:
                return {"message": f"Deleted {self._clean(0)} finished orders made by the order flow."}
        raise Refused(f"Unknown command: {' '.join(command)}")

    def handle_game(self, command):
        match command:
            case ["start", name]:
                return self._start(name, GAME_FAILURE_SECONDS)
            case ["status"] | ["reset"] | ["orders", "start" | "stop"]:
                return self.handle(command)
            case ["shop", "buy", sku]:
                return {"order": shop.buy(self._state, sku)}
            case ["shop", "follow", since]:
                return {"order": shop.follow(self._state, float(since))}
            case ["shop", "show", order_id]:
                return shop.show(self._state, order_id)
        raise Refused("The game may not do this.")

    def _start(self, name, seconds):
        if name not in FAILURES:
            raise Refused(f"Unknown failure: {name}. Choose one of: {', '.join(FAILURES)}")
        with self._lock:
            if self._state.get("failure") is not None:
                raise Refused("A failure is already active. Reset it first.")
            self._orders.start()
            wait = NORMAL_SECONDS_BEFORE_FAILURE - self._orders.normal_seconds()
            if wait > 0:
                return {"wait": wait}
            # Saved before anything breaks, so a crash at any point still leads to a reset.
            self._state.set("failure", {"name": name, "ends_at": time.time() + seconds})
            try:
                FAILURES[name].start(seconds)
            except Exception:
                self._reset()
                raise
        return {"message": f"Started {name}. It resets by itself after {seconds} seconds."}

    def _reset(self):
        with self._lock:
            problems = []
            for name, failure in FAILURES.items():
                try:
                    failure.undo()
                except Exception as error:
                    problems.append(f"{name}: {error}")
            if problems:
                # The failure stays recorded as overdue, so the upkeep tries again every second.
                self._state.set("failure", {"name": "unfinished reset", "ends_at": 0})
                raise Refused(f"The reset is not finished and will be tried again. {'; '.join(problems)}")
            self._state.set("failure", None)

    def _reset_when_overdue(self):
        failure = self._state.get("failure")
        if failure is not None and time.time() >= failure["ends_at"]:
            self._reset()

    def _status(self):
        failure = self._state.get("failure")
        return {
            "failure": failure and failure["name"],
            "seconds_left": failure and max(0, int(failure["ends_at"] - time.time())),
            "orders": "running" if self._orders.running() else "stopped",
            "normal_seconds": int(self._orders.normal_seconds()),
        }

    def _cause_is_present(self):
        """Also false when a fix removed the cause before the failure ended."""
        failure = self._state.get("failure")
        return failure is not None and FAILURES[failure["name"]].is_present()

    def _clean(self, older_than_seconds):
        with self._lock:
            if self._state.get("failure") is not None:
                raise Refused("Orders are not deleted while a failure is active.")
            return cleanup.delete_finished_orders(self._state, older_than_seconds)

    def _upkeep(self):
        next_cleanup = 0
        while True:
            time.sleep(1)
            _log_errors(self._reset_when_overdue)
            _log_errors(self._orders.check)
            if time.time() >= next_cleanup and self._state.get("failure") is None:
                next_cleanup = time.time() + CLEANUP_INTERVAL_SECONDS
                _log_errors(lambda: self._clean(cleanup.KEEP_SECONDS))


def _log_errors(action):
    # The store may be stopped or restarting. The background work has to go on once it is back.
    try:
        action()
    except Exception as error:
        print(f"{type(error).__name__}: {error}")


def _request_handler(handle_command):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                reply = handle_command(json.loads(self.rfile.readline()))
            except Refused as refusal:
                reply = {"error": str(refusal)}
            except Exception as error:
                reply = {"error": f"{type(error).__name__}: {error}"}
            self.wfile.write(json.dumps(reply).encode())

    return Handler


def _listen(path, handle_command):
    if os.path.exists(path):
        os.remove(path)
    server = socketserver.ThreadingUnixStreamServer(path, _request_handler(handle_command))
    server.daemon_threads = True
    return server


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    controls = Controls(State("/state/state.json"))
    _log_errors(controls.recover)
    controls.run_in_background()
    with _listen(SOCKET, controls.handle) as commands, _listen(GAME_SOCKET, controls.handle_game) as game:
        threading.Thread(target=game.serve_forever, daemon=True).start()
        try:
            commands.serve_forever()
        finally:
            _log_errors(controls.recover)


if __name__ == "__main__":
    main()
