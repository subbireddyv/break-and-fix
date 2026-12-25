import json
import re

import httpx
import pytest

LOG_LINES = [("payments", "WARN", "Could not save the charge")]


def saved_reply(*calls):
    """A saved model answer in the format of Gemini."""
    parts = [
        {"functionCall": {"name": name, "args": arguments, "id": f"call-{number}"}, "thoughtSignature": f"sig-{number}"}
        for number, (name, arguments) in enumerate(calls)
    ]
    return {
        "candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}],
        "usageMetadata": {"totalTokenCount": 100},
        "modelVersion": "saved-answer",
    }


def answer(**changes):
    return {
        "explanation": "Payments cannot save its charges.",
        "cause": "payments-errors",
        "service": "payments",
        "confidence": "high",
        "evidence": [{"result_id": "r1", "quote": "payments WARN Could not save the charge", "meaning": "It fails."}],
        "fix": "restore-payments-permissions",
        **changes,
    }


class Network:
    """Stands in for the monitoring containers and the model gateway, and remembers every request."""

    def __init__(self):
        self.requests = []
        self.model_replies = []
        self.log_lines = LOG_LINES
        self.metric_values = {}

    def client(self):
        return httpx.Client(transport=httpx.MockTransport(self._answer))

    def model_requests(self):
        return [json.loads(r.content) for r in self.requests if r.url.host == "model-gateway"]

    def _answer(self, request):
        self.requests.append(request)
        match request.url.host:
            case "model-gateway":
                reply = self.model_replies.pop(0)
                if isinstance(reply, Exception):
                    raise reply
                return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)
            case "loki":
                return httpx.Response(200, json={"data": {"result": [
                    {"stream": {"service_name": service, "severity_text": level, "trace_id": "abc123"},
                     "values": [[str(1_000_000_000_000_000_000 + number), line]]}
                    for number, (service, level, line) in enumerate(self.log_lines)
                ]}})
            case "prometheus" if request.url.path.endswith("/query"):
                query = request.url.params["query"]
                value = next((v for pattern, v in self.metric_values.items() if re.search(pattern, query)), None)
                result = [] if value is None else [{"metric": {}, "value": [0, str(value)]}]
                return httpx.Response(200, json={"data": {"result": result}})
            case "prometheus":
                return httpx.Response(200, json={"data": {"result": [
                    {"metric": {"service": "orders"}, "values": [[1_000_000_000, "1.5"], [1_000_000_010, "NaN"]]}
                ]}})
        return httpx.Response(200, json={"traces": []})


class Clock:
    """A clock that moves only when something sleeps, so that tests do not wait."""

    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def network():
    return Network()


@pytest.fixture
def clock():
    return Clock()
