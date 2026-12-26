"""Answers like Gemini, but follows a fixed script. It is not a model and says so in every reply.

The script reads three metrics and picks a cause with simple rules. Like the real model did in the saved runs, it
suggests the wrong fix for slow queries. The file /tmp/mode changes how it behaves: wrong, not-sure, quota or slow.
"""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NAME = "stand-in"
MODE = Path("/tmp/mode")
METRICS = ("message_errors", "database_query_time", "kafka_readers")
SLOW_SECONDS = 60


def reply(calls):
    parts = [{"functionCall": {"name": name, "args": arguments}} for name, arguments in calls]
    return {"candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}], "modelVersion": NAME}


def values(results, metric, service):
    text = next((result["text"] for result in results if result["metric"] == metric), "")
    line = next((line for line in text.splitlines() if line.startswith(f"{service}: ")), "")
    return [word.split("=") for word in line.split()[1:]]


def give_answer(results, mode):
    def last(metric, service):
        found = values(results, metric, service)
        return float(found[-1][1]) if found else 0

    readers = [float(value) for _, value in values(results, "kafka_readers", "inventory")]
    if mode == "wrong":
        choice = ("memory-pressure", "orders", "renew-orders-connections", "kafka_readers")
    elif mode == "not-sure":
        choice = ("not-sure", "not-sure", "none", "kafka_readers")
    elif last("message_errors", "payments") > 0:
        choice = ("payments-errors", "payments", "restore-payments-permissions", "message_errors")
    elif last("database_query_time", "inventory") > 1:
        choice = ("slow-database-queries", "inventory", "refresh-stock-statistics", "database_query_time")
    elif readers and readers[-1] < readers[0]:
        choice = ("consumer-stopped", "inventory", "start-inventory-reader", "kafka_readers")
    else:
        choice = ("no-problem", "none", "none", "kafka_readers")
    cause, service, fix, metric = choice
    source = "inventory" if service in ("none", "not-sure") else service
    evidence = [
        {"result_id": next(r["id"] for r in results if r["metric"] == metric), "quote": f"{source}: {time}={value}",
         "meaning": "The last value that the script looked at."}
        for time, value in values(results, metric, source)[-1:]
    ]
    return reply([("give_answer", {
        "explanation": "This answer comes from a script with fixed rules, not from a model.", "cause": cause,
        "service": service, "fix": fix, "confidence": "low" if mode == "not-sure" else "high", "evidence": evidence})])


def answer(request):
    mode = MODE.read_text().strip() if MODE.exists() else ""
    if mode == "quota":
        return 429, {"error": {"message": "Stand-in: the limit per day is reached."}}
    replies = [part["functionResponse"]["response"] for turn in request["contents"] for part in turn["parts"]
               if "functionResponse" in part]
    if not replies:
        return 200, reply([("read_metric", {"name": name}) for name in METRICS])
    if mode == "slow":
        time.sleep(SLOW_SECONDS - 5)
    time.sleep(5)
    results = [{"metric": metric, "id": item.get("result_id"), "text": item.get("result", "")}
               for metric, item in zip(METRICS, replies)]
    return 200, give_answer(results, mode)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._send(204, None)

    def do_POST(self):
        self._send(*answer(json.loads(self.rfile.read(int(self.headers["Content-Length"])))))

    def _send(self, status, body):
        content = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
