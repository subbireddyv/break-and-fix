"""Saves finished rounds in the project and the round in progress in a private place."""

import gzip
import json
import os
from pathlib import Path


class Storage:
    def __init__(self, results, private):
        self._results = Path(results)
        # Holds the failure while it is still a secret, so it is not in the project folder.
        self._unfinished = Path(private) / "unfinished.json"
        self._orders = Path(private) / "orders-started-at"

    def save_result(self, record):
        folder = self._results / record["kind"]
        folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(record, separators=(",", ":"), ensure_ascii=False)
        # Without the time of saving, the same round always gives the same file.
        _replace(folder / f"{record['id']}.json.gz", gzip.compress(text.encode(), mtime=0))

    def save_unfinished(self, record):
        _replace(self._unfinished, json.dumps(record).encode())

    def unfinished(self):
        return json.loads(self._unfinished.read_text(encoding="utf-8")) if self._unfinished.exists() else None

    def forget_unfinished(self):
        self._unfinished.unlink(missing_ok=True)

    def orders_started_at(self):
        """When the game last started the flow of orders, or None if it did not. Survives a crash."""
        return float(self._orders.read_text()) if self._orders.exists() else None

    def save_orders_started_at(self, seconds):
        if seconds is None:
            self._orders.unlink(missing_ok=True)
        else:
            _replace(self._orders, str(seconds).encode())


def _replace(path, content):
    temporary = path.with_name(path.name + ".new")
    temporary.write_bytes(content)
    os.replace(temporary, path)
