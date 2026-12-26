"""The faults command. It passes its arguments to the daemon and prints the reply."""

import json
import socket
import sys
import time

from controls.daemon import SOCKET
from controls.failures import FAILURES

USAGE = """Usage:
  faults start FAILURE [--seconds N]    one of: {failures}
  faults check                          is the cause of the active failure still there?
  faults reset
  faults status
  faults orders start | stop | clean"""
MAX_WAIT_SECONDS = 5 * 60


def send(command):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(SOCKET)
        connection.sendall(json.dumps(command).encode() + b"\n")
        return json.loads(connection.makefile().read())


def main():
    command = sys.argv[1:]
    if not command or command[0] in ("help", "--help"):
        print(USAGE.format(failures=", ".join(FAILURES)))
        return
    reply = send(command)
    give_up_at = time.time() + MAX_WAIT_SECONDS
    while "wait" in reply:
        if time.time() > give_up_at:
            sys.exit("Orders are not flowing normally, so no failure was started.")
        print(f"Waiting for {reply['wait']:.0f} more seconds of normal orders...", flush=True)
        time.sleep(min(10, max(1, reply["wait"])))
        reply = send(command)
    if "error" in reply:
        sys.exit(reply["error"])
    print(reply.get("message") or json.dumps(reply))


if __name__ == "__main__":
    main()
