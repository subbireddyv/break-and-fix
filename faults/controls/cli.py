"""The faults command. It passes its arguments to the daemon and prints the reply."""

import json
import socket
import sys

from controls.daemon import SOCKET

USAGE = """Usage:
  faults status
  faults orders start | stop | clean"""


def send(command):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(SOCKET)
        connection.sendall(json.dumps(command).encode() + b"\n")
        return json.loads(connection.makefile().read())


def main():
    command = sys.argv[1:]
    if not command or command[0] in ("help", "--help"):
        print(USAGE)
        return
    reply = send(command)
    if "error" in reply:
        sys.exit(reply["error"])
    print(reply.get("message") or json.dumps(reply))


if __name__ == "__main__":
    main()
