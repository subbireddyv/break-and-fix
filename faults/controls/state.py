"""Facts that must survive a crash, kept in one file on a Docker volume."""

import json
import os
import secrets
import threading


class State:
    def __init__(self, path):
        self._path = path
        self._lock = threading.Lock()
        self._values = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as file:
                self._values = json.load(file)
        if "order_key_prefix" not in self._values:
            # Random, so that nobody can place an order that looks as if the order flow made it.
            self.set("order_key_prefix", secrets.token_hex(16))

    def get(self, name):
        with self._lock:
            return self._values.get(name)

    def set(self, name, value):
        with self._lock:
            self._values[name] = value
            # Written to a second file first, so a crash never leaves half a file behind.
            temporary = self._path + ".new"
            with open(temporary, "w", encoding="utf-8") as file:
                json.dump(self._values, file)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self._path)
