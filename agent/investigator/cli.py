"""The investigate command. It starts a run and prints what happens until the run is finished."""

import json
import sys
import time

import httpx

from investigator import instructions
from investigator.choices import CAUSES, FIXES, NO_FIX, NOT_SURE

SOCKET = "/run/agent/agent.sock"
USAGE = """Usage:
  investigate                 Start an investigation
  investigate --instructions  Show everything the model is told
  investigate --show RUN      Print a saved run as JSON"""


def main():
    match sys.argv[1:]:
        case []:
            _investigate()
        case ["--instructions"]:
            print(f"Version {instructions.version()}\n\n{instructions.full_text()}")
        case ["--show", run_id]:
            print(json.dumps(_request("GET", f"/runs/{run_id}"), indent=2))
        case _:
            sys.exit(USAGE)


def _request(method, path):
    with httpx.Client(transport=httpx.HTTPTransport(uds=SOCKET), base_url="http://agent") as http:
        response = http.request(method, path)
    if response.status_code != 200:
        sys.exit(response.json()["detail"])
    return response.json()


def _investigate():
    run_id = _request("POST", "/runs")["id"]
    print(f"Run {run_id}", flush=True)
    steps_shown, status_shown = 0, "investigating"
    while True:
        record = _request("GET", f"/runs/{run_id}")
        for step in record.get("tool_calls", [])[steps_shown:]:
            arguments = ", ".join(f"{name}={value}" for name, value in step["arguments"].items())
            print(f"  {step['result_id']} {step['tool']}({arguments})", flush=True)
            steps_shown += 1
        if record["status"] != status_shown:
            if status_shown == "investigating":
                _print_answer(record)
            if record["status"] == "checking-recovery":
                print("\nThe fix ran. Checking whether the store recovers...", flush=True)
            if record["status"] == "finished":
                _print_end(record)
                return
            status_shown = record["status"]
        time.sleep(1)


def _print_answer(record):
    answer = record.get("answer")
    if answer is None:
        print(f"\nNo answer: {record.get('outcome')}. {record.get('problem', '')}", flush=True)
        return
    print(f"\nCause: {CAUSES.get(answer['cause'], 'Not sure')}")
    if answer["cause"] != NOT_SURE:
        print(f"Service: {answer['service']}")
        print(f"Confidence: {answer['confidence']}")
    print(answer["explanation"])
    for item in answer["evidence"]:
        print(f"  {item['result_id']}: \"{item['quote']}\"\n      {item.get('meaning', '')}")
    if record["removed_evidence"]:
        print(f"Removed {record['removed_evidence']} pieces of evidence that no tool returned.")
    print(f"Used {record['requests']} requests and {record['seconds']} seconds.")
    print(f"Suggested fix: {FIXES.get(answer['fix'], 'none')}")
    if answer["fix"] != NO_FIX:
        print("\nNothing has been changed. To decide about the fix, run this in a second window within "
              f"{record['approve_before'] - record['answered_at']:.0f} seconds:\n"
              f"  docker compose exec fixes approve {record['id']}")
    sys.stdout.flush()


def _print_end(record):
    decision, recovered = record.get("decision"), record.get("recovery")
    if recovered is None:
        if record.get("approve_before"):
            print("\nThe fix was declined." if decision else "\nNobody approved the fix in time. Nothing was changed.")
        return
    if not decision["worked"]:
        print(f"\nThe fix could not be completed: {decision['detail']}")
    if recovered["status"] == "recovered":
        if record["problems_before_fix"]:
            print(f"\nThe store recovered {recovered['seconds']} seconds after the fix.")
        else:
            print("\nThe store works normally, but it showed no problem before the fix either.")
    elif recovered["status"] == "not-recovered":
        print(f"\nThe store did not recover within {recovered['seconds']} seconds: {', '.join(recovered['problems'])}.")
    else:
        print("\nIt is unknown whether the store recovered: no orders arrive or the metrics cannot be read.")


if __name__ == "__main__":
    main()
