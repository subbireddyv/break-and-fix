"""One investigation: the model asks for data until it answers or reaches a limit."""

import json
import time

from investigator import evidence, tools
from investigator.choices import CAUSES, CONFIDENCE, FIXES, NO_FIX, NO_PROBLEM, NO_SERVICE, NOT_SURE
from investigator.model import ModelFailed, QuotaReached, TryLater

MAX_REQUESTS = 10
MAX_TOOL_CALLS = 12
MAX_SECONDS = 120
MAX_REQUEST_SECONDS = 60
# The last requests and seconds are kept for the answer.
REQUESTS_FOR_ANSWER = 2
SECONDS_FOR_ANSWER = 30


def investigate(chat, http, window, record, on_step=lambda: None, clock=time.monotonic, sleep=time.sleep):
    """Fills the record. Every way to end is an outcome, so nothing is raised."""
    record.update(outcome=None, requests=0, tool_calls=[], original_answer=None, answer=None, removed_evidence=0)
    started = clock()
    try:
        record["outcome"] = _ask_until_answered(chat, http, window, record, on_step, started, clock, sleep)
    except QuotaReached as error:
        record.update(outcome="quota-reached", problem=str(error))
    except ModelFailed as error:
        record.update(outcome="model-failed", problem=str(error))
    except Exception as error:
        record.update(outcome="internal-error", problem=f"{type(error).__name__}: {error}")
    record.update(seconds=round(clock() - started, 1), tokens=chat.tokens, model_version=chat.model_version)


def _ask_until_answered(chat, http, window, record, on_step, started, clock, sleep):
    results = {}
    while True:
        seconds_left = MAX_SECONDS - (clock() - started)
        if seconds_left <= 0:
            return "time-limit"
        if record["requests"] >= MAX_REQUESTS:
            return "request-limit"
        must_answer = (
            record["requests"] >= MAX_REQUESTS - REQUESTS_FOR_ANSWER
            or len(record["tool_calls"]) >= MAX_TOOL_CALLS
            or seconds_left <= SECONDS_FOR_ANSWER
        )
        record["requests"] += 1
        try:
            calls = chat.ask(min(seconds_left, MAX_REQUEST_SECONDS), only="give_answer" if must_answer else None)
        except TryLater as error:
            record["problem"] = str(error)
            if error.seconds >= MAX_SECONDS - (clock() - started):
                return "quota-reached" if error.quota else "model-failed"
            sleep(error.seconds)
            continue

        replies = []
        for call in calls:
            if call.name == "give_answer":
                mistake = _mistake_in(call.arguments)
                if mistake is None:
                    return _finish(call.arguments, results, record)
                replies.append((call, {"error": mistake}))
            elif len(record["tool_calls"]) >= MAX_TOOL_CALLS:
                replies.append((call, {"error": "No tool calls are left. Call give_answer."}))
            else:
                replies.append((call, _use_tool(call, http, window, results, record)))
                on_step()
        chat.add_results(replies)


def _use_tool(call, http, window, results, record):
    result_id = f"r{len(record['tool_calls']) + 1}"
    text, worked = tools.use(http, window, call.name, call.arguments)
    if worked:
        results[result_id] = evidence.Result(call.name, text)
    record["tool_calls"].append(
        {"result_id": result_id, "tool": call.name, "arguments": call.arguments, "worked": worked, "text": text}
    )
    return {"result_id": result_id, "result": text} if worked else {"error": text}


def _mistake_in(answer):
    if answer.get("cause") not in (*CAUSES, NOT_SURE):
        return "cause is not on the list"
    if answer.get("service") not in (*tools.SERVICES, NO_SERVICE, NOT_SURE):
        return "service is not on the list"
    if answer.get("fix") not in (*FIXES, NO_FIX):
        return "fix is not on the list"
    if answer.get("confidence") not in CONFIDENCE:
        return "confidence must be high, medium or low"
    if not isinstance(answer.get("evidence"), list):
        return "evidence must be a list"
    if not isinstance(answer.get("explanation"), str):
        return "explanation is missing"
    return None


def _finish(answer, results, record):
    kept = [item for item in answer["evidence"] if evidence.is_real(item, results)]
    record["original_answer"] = json.loads(json.dumps(answer))
    record["removed_evidence"] = len(answer["evidence"]) - len(kept)
    final = {**answer, "evidence": kept}
    if answer["cause"] != NOT_SURE and not kept:
        final = {
            "cause": NOT_SURE,
            "service": NOT_SURE,
            "fix": NO_FIX,
            "confidence": "low",
            "evidence": [],
            "explanation": "None of the evidence for the original answer was found in the tool results.",
        }
    elif answer["cause"] == NOT_SURE:
        final["fix"] = NO_FIX
    elif answer["cause"] == NO_PROBLEM:
        final.update(service=NO_SERVICE, fix=NO_FIX)
    record["answer"] = final
    return NOT_SURE if final["cause"] == NOT_SURE else "answered"
