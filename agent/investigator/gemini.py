"""Talks to Gemini through the model gateway, which adds the API key. This program never has the key."""

import re

import httpx

from investigator.model import Call, ModelFailed, QuotaReached, TryLater

GATEWAY = "http://model-gateway:8080"
DEFAULT_WAIT_SECONDS = 5


class GeminiChat:
    def __init__(self, http, model, instructions, tools, first_message):
        self._http = http
        self._url = f"{GATEWAY}/v1beta/models/{model}:generateContent"
        self._request = {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "tools": [{"functionDeclarations": tools}],
            "contents": [{"role": "user", "parts": [{"text": first_message}]}],
            "generationConfig": {"thinkingConfig": {"thinkingLevel": "MEDIUM"}},
        }
        self.tokens = 0
        self.model_version = None

    def ask(self, timeout, only=None):
        """Sends one request and returns the tool calls the model wants. `only` limits it to one tool."""
        calling = {"mode": "ANY"}
        if only:
            calling["allowedFunctionNames"] = [only]
        body = {**self._request, "toolConfig": {"functionCallingConfig": calling}}
        try:
            response = self._http.post(self._url, json=body, timeout=timeout)
        except httpx.TransportError as error:
            raise TryLater(DEFAULT_WAIT_SECONDS, f"No answer from the model: {type(error).__name__}") from error
        if response.status_code != 200:
            raise _failure(response)
        return self._read(response.json())

    def add_results(self, results):
        """Adds the outcome of each call to the conversation."""
        parts = []
        for call, result in results:
            answer = {"name": call.name, "response": result}
            if call.id:
                answer["id"] = call.id
            parts.append({"functionResponse": answer})
        self._request["contents"].append({"role": "user", "parts": parts})

    def _read(self, reply):
        self.tokens += reply.get("usageMetadata", {}).get("totalTokenCount", 0)
        self.model_version = reply.get("modelVersion", self.model_version)
        candidate = (reply.get("candidates") or [{}])[0]
        content = candidate.get("content") or {}
        calls = [
            Call(part["functionCall"]["name"], part["functionCall"].get("args") or {}, part["functionCall"].get("id"))
            for part in content.get("parts", [])
            if "functionCall" in part
        ]
        if not calls:
            raise TryLater(0, f"The model called no tool: {candidate.get('finishReason', 'no reason given')}")
        # Sent back unchanged, because it holds signatures that Gemini checks on the next request.
        self._request["contents"].append({"role": "model", **content})
        return calls


def _failure(response):
    try:
        error = response.json()["error"]
        message = str(error.get("message", ""))
        details = error.get("details") or []
    except (ValueError, KeyError, TypeError, AttributeError):
        message, details = "", []
    text = f"The model answered {response.status_code}: {message[:300]}"
    if response.status_code == 429:
        if re.search(r"per_?day|daily", f"{details} {message}", re.IGNORECASE):
            return QuotaReached(text)
        return TryLater(_retry_delay(details), text, quota=True)
    if response.status_code == 408 or response.status_code >= 500:
        return TryLater(DEFAULT_WAIT_SECONDS, text)
    return ModelFailed(text)


def _retry_delay(details):
    for detail in details:
        match = re.fullmatch(r"([\d.]+)s", str(detail.get("retryDelay", ""))) if isinstance(detail, dict) else None
        if match:
            return float(match[1]) + 1
    return 15
