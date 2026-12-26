"""Talks to the three containers that do the work. Each one shares a folder with a Unix socket, not a network."""

import json
import socket

import httpx

CONTROLS_SOCKET = "/run/controls/game.sock"
AGENT_SOCKET = "/run/agent/agent.sock"
FIXES_SOCKET = "/run/fixes/fixes.sock"
TIMEOUT_SECONDS = 30


class Refused(Exception):
    """Carries no details, because the text of the controls can name the failure."""


class Controls:
    def status(self):
        return self._send("status")

    def start(self, failure):
        """Returns False when orders have not run normally for long enough."""
        return "wait" not in self._send("start", failure)

    def reset(self):
        self._send("reset")

    def start_orders(self):
        self._send("orders", "start")

    def stop_orders(self):
        self._send("orders", "stop")

    def buy(self, sku):
        """Returns None when the visitor has bought too much."""
        return self._send("shop", "buy", sku)["order"]

    def follow(self, since):
        """Returns an order that waits, or None."""
        return self._send("shop", "follow", str(since))["order"]

    def show(self, order_id):
        return self._send("shop", "show", order_id)

    @staticmethod
    def _send(*command):
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(TIMEOUT_SECONDS)
            connection.connect(CONTROLS_SOCKET)
            connection.sendall(json.dumps(command).encode() + b"\n")
            reply = json.loads(connection.makefile().read())
        if "error" in reply:
            raise Refused
        return reply


class _Http:
    def __init__(self, path):
        self._http = httpx.Client(transport=httpx.HTTPTransport(uds=path), base_url="http://part", timeout=TIMEOUT_SECONDS)

    def _send(self, method, path, **options):
        response = self._http.request(method, path, **options)
        if response.status_code != 200:
            raise Refused
        return response.json()


class Agent(_Http):
    def __init__(self):
        super().__init__(AGENT_SOCKET)

    def choices(self):
        return self._send("GET", "/choices")

    def start_run(self, window_seconds):
        return self._send("POST", "/runs", params={"for_game": True, "window_seconds": window_seconds})["id"]

    def run(self, run_id):
        return self._send("GET", f"/runs/{run_id}")

    def evidence(self, run_id):
        return self._send("GET", f"/runs/{run_id}/evidence")

    def live(self, since):
        return self._send("GET", "/store", params={"since": since})


class Fixes(_Http):
    def __init__(self):
        super().__init__(FIXES_SOCKET)

    def descriptions(self):
        return self._send("GET", "/fixes")

    def run(self, run_id, attempt, fix):
        return self._send("POST", "/visitor-decisions", json={"run_id": run_id, "attempt": attempt, "fix": fix})
