"""The long-running program behind the faults command.

It listens on a Unix socket inside its container and opens no network port.
"""

import json
import os
import signal
import socketserver
import sys
import threading
import time

from controls import cleanup
from controls.orders import OrderFlow
from controls.state import State

SOCKET = "/tmp/controls.sock"
CLEANUP_INTERVAL_SECONDS = 30


class Refused(Exception):
    pass


class Controls:
    def __init__(self, state):
        self._state = state
        self._orders = OrderFlow(state)
        # Held while a failure starts or resets and while orders are deleted, so the two never overlap.
        self._lock = threading.RLock()

    def run_in_background(self):
        threading.Thread(target=self._orders.run, daemon=True).start()
        threading.Thread(target=self._upkeep, daemon=True).start()

    def handle(self, command):
        match command:
            case ["status"]:
                return self._status()
            case ["orders", "start"]:
                self._orders.start()
                return {"message": "Orders are flowing. They stop by themselves after one hour."}
            case ["orders", "stop"]:
                self._orders.stop()
                return {"message": "Orders stopped."}
            case ["orders", "clean"]:
                return {"message": f"Deleted {self._clean(0)} finished orders made by the order flow."}
        raise Refused(f"Unknown command: {' '.join(command)}")

    def _status(self):
        return {
            "orders": "running" if self._orders.running() else "stopped",
            "normal_seconds": int(self._orders.normal_seconds()),
        }

    def _clean(self, older_than_seconds):
        with self._lock:
            if self._state.get("failure") is not None:
                raise Refused("Orders are not deleted while a failure is active.")
            return cleanup.delete_finished_orders(self._state, older_than_seconds)

    def _upkeep(self):
        next_cleanup = 0
        while True:
            time.sleep(1)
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


def _request_handler(controls):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                reply = controls.handle(json.loads(self.rfile.readline()))
            except Refused as refusal:
                reply = {"error": str(refusal)}
            except Exception as error:
                reply = {"error": f"{type(error).__name__}: {error}"}
            self.wfile.write(json.dumps(reply).encode())

    return Handler


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    controls = Controls(State("/state/state.json"))
    controls.run_in_background()
    if os.path.exists(SOCKET):
        os.remove(SOCKET)
    with socketserver.ThreadingUnixStreamServer(SOCKET, _request_handler(controls)) as server:
        server.daemon_threads = True
        server.serve_forever()


if __name__ == "__main__":
    main()
