"""The test of the locked agent and the baseline on five failures that the model has never seen, and on a healthy store.

    python evals/final_test.py lock     saves the lock, once, before the first run
    python evals/final_test.py verify   says whether everything is still as it was locked
    python evals/final_test.py check    one run on an old failure, to see that the model accepts the locked tools
    python evals/final_test.py run      goes on with the first run that has no result yet
    python evals/final_test.py report   writes evals/final.md from the saved runs

Every run is saved and none is replaced. A run counts from the moment the agent has started, however it ends.
"""

import hashlib
import json
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import run as evaluation

EVALS = Path(__file__).resolve().parent
ROOT = EVALS.parent
LOCK = EVALS / "lock.json"
RESULTS = EVALS / "final"
CHECKS = EVALS / "final-check"
AGENT_VERSION = 3

HEALTHY = "healthy"
# failure: (correct cause, service that has it, fix that repairs it)
ANSWERS = {
    "pool-exhausted": ("connection-pool-exhausted", "inventory", "renew-inventory-connections"),
    "bad-message": ("malformed-message", "orders", "skip-unreadable-message"),
    "payments-slow": ("payments-slow", "payments", "use-backup-card-provider"),
    "wrong-setting": ("wrong-configuration", "payments", "reset-service-settings"),
    "memory-pressure": ("memory-pressure", "orders", "restart-orders"),
    HEALTHY: ("no-problem", "none", "none"),
}
ORDER = (
    "payments-slow", "bad-message", HEALTHY, "memory-pressure", "pool-exhausted", "wrong-setting",
    HEALTHY, "memory-pressure", "pool-exhausted", "bad-message", "payments-slow", "wrong-setting",
    "pool-exhausted", "memory-pressure", "wrong-setting", "bad-message", "payments-slow", HEALTHY,
)
CHECK_FAILURE = "payment-errors"

MAX_REQUESTS = 190
MAX_REQUESTS_PER_DAY = 100
MAX_REQUESTS_PER_RUN = evaluation.MAX_REQUESTS_PER_RUN
# The free limit starts again at midnight in California. Its winter time is used all year, which is never too early.
PACIFIC = timezone(timedelta(hours=-8))

LOCKED_FILES = ("agent", "faults", "fixes", "store", "infra", "compose.yaml", "evals/run.py", "evals/final_test.py")
LOCKED_CONTAINERS = ("agent", "model-gateway", "controls", "fixes", "orders", "inventory", "payments")
LIMITS = """
import json
from investigator import evidence, instructions, investigation, tools
from investigator.gemini import GeminiChat
limits = {name: getattr(module, name) for module in (investigation, tools, evidence) for name in dir(module)
          if name.startswith(("MAX_", "MIN_", "WINDOW_", "STEP_", "REQUESTS_", "SECONDS_"))}
request = GeminiChat(None, "", "", [], "")._request
print(json.dumps({"instructions_version": instructions.version(), "limits": limits,
                  "generation_config": request["generationConfig"]}))
"""


class Stop(Exception):
    """The test cannot go on now. The text says why."""


def fingerprint(path):
    """The content of all files that Git knows below a path. Line ends do not count, because Git may change them."""
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", path],
                            cwd=ROOT, capture_output=True, check=True)
    total = hashlib.sha256()
    for name in sorted(filter(None, listed.stdout.decode().split("\0"))):
        content = (ROOT / name).read_bytes().replace(b"\r\n", b"\n") if (ROOT / name).exists() else b"deleted"
        total.update(f"{name}\0{hashlib.sha256(content).hexdigest()}\0".encode())
    return total.hexdigest()


def image_of(service):
    container = subprocess.run(["docker", "compose", "ps", "--quiet", service], cwd=ROOT, capture_output=True, text=True)
    image = subprocess.run(["docker", "inspect", "--format", "{{.Image}}", container.stdout.strip()],
                           capture_output=True, text=True)
    return image.stdout.strip() or "not running"


def current():
    """Everything that can change a result, as it is right now."""
    environment = dict(line.split("=", 1) for line in evaluation.compose("agent", "env").splitlines() if "=" in line)
    return {
        "agent_version": AGENT_VERSION,
        "provider": environment.get("LLM_PROVIDER"),
        "model": environment.get("LLM_MODEL"),
        **json.loads(evaluation.compose("agent", "python", "-c", LIMITS)),
        "answers": {name: list(answer) for name, answer in ANSWERS.items()},
        "order": list(ORDER),
        "max_requests": MAX_REQUESTS,
        "max_requests_per_day": MAX_REQUESTS_PER_DAY,
        "files": {path: fingerprint(path) for path in LOCKED_FILES},
        "images": {service: image_of(service) for service in LOCKED_CONTAINERS},
    }


def differences(locked, now):
    found = []
    for name in sorted(set(locked) | set(now)):
        if isinstance(locked.get(name), dict) and isinstance(now.get(name), dict):
            found += [f"{name}: {one}" for one in differences(locked[name], now[name])]
        elif locked.get(name) != now.get(name):
            found.append(name)
    return found


def lock():
    if LOCK.exists():
        raise Stop("There is a lock already. It is never replaced.")
    evaluation.save_instructions()
    LOCK.write_text(json.dumps({"locked_at": datetime.now(UTC).isoformat(timespec="seconds"), **current()}, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def verify():
    if not LOCK.exists():
        raise Stop("There is no lock.")
    locked = json.loads(LOCK.read_text(encoding="utf-8"))
    locked.pop("locked_at")
    changed = differences(locked, current())
    if changed:
        raise Stop(f"Not the same as in the lock: {', '.join(changed)}")


def saved(folder=RESULTS):
    return {path.name: json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.json"))}


def file_name(number, failure):
    return f"{number:02}-{failure}.json"


def next_run(results):
    """The first run that has no result, or None. A run that never got to the agent has no result."""
    for number, failure in enumerate(ORDER, 1):
        if not results.get(file_name(number, failure), {}).get("agent_started"):
            return number, failure
    return None


def requests_of(results):
    return sum((one.get("run") or {}).get("requests", 0) for one in results)


def requests_today(now=None):
    """Counts all real runs of the agent, also those of the page."""
    today = (now or datetime.now(UTC)).astimezone(PACIFIC).date()
    script = ("import json, pathlib; print(json.dumps([[r['started_at'], r.get('requests', 0)] for r in "
              "(json.loads(p.read_text()) for p in pathlib.Path('/runs').glob('*.json')) if r.get('model') != 'stand-in']))")
    runs = json.loads(evaluation.compose("agent", "python", "-c", script))
    return sum(requests for at, requests in runs if datetime.fromtimestamp(at, PACIFIC).date() == today)


def check_budget(used, today):
    if used + MAX_REQUESTS_PER_RUN > MAX_REQUESTS:
        raise Stop(f"{used} of {MAX_REQUESTS} requests are used.")
    if today + MAX_REQUESTS_PER_RUN > MAX_REQUESTS_PER_DAY:
        raise Stop(f"{today} of {MAX_REQUESTS_PER_DAY} requests of today are used. Go on after midnight in California.")


def score(answers, failure, record):
    answer = (record or {}).get("answer") or {}
    cause, service, fix = answers[failure]
    return {
        "cause_right": (answer.get("cause"), answer.get("service")) == (cause, service),
        "fix_right": answer.get("fix") == fix,
        "sure_but_wrong": answer.get("confidence") == "high" and answer.get("cause") != "not-sure"
                          and (answer.get("cause"), answer.get("service")) != (cause, service),
        "result": "no-answer" if not answer else "not-sure" if answer["cause"] == "not-sure" else "answered",
    }


def write(path, result):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


def start_baseline(run_id):
    return subprocess.Popen(["docker", "compose", "exec", "-T", "agent", "python", "-m", "investigator.rules", run_id],
                            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8")


def play(failure, path, answers=ANSWERS):
    """One run. The file exists before the store breaks and is written again after each important step."""
    result = {"agent_version": AGENT_VERSION, "failure": failure, "agent_started": False, "run": None, "baseline": None,
              "started_at": datetime.now(UTC).isoformat(timespec="seconds")}
    write(path, result)
    broken = failure != HEALTHY
    try:
        time.sleep(evaluation.SECONDS_BETWEEN_RUNS)
        evaluation.wait_for_normal_orders()
        if broken:
            evaluation.compose("controls", "faults", "start", failure)
        time.sleep(evaluation.SECONDS_BROKEN_BEFORE_RUN)
        run_id, _ = evaluation.start_run()
        baseline = start_baseline(run_id)
        result.update(agent_started=True, run={"id": run_id})
        write(path, result)
        output, problem = baseline.communicate(timeout=60)
        result["baseline"] = json.loads(output) if baseline.returncode == 0 else {"problem": problem[-500:]}
        result["run"] = evaluation.wait_for_status(run_id, "waiting-for-approval", "finished", seconds=200)
        write(path, result)
        if result["run"]["status"] == "waiting-for-approval" and broken:
            print(evaluation.compose("fixes", "approve", run_id, "--script", check=False).strip(), flush=True)
        result["run"] = evaluation.wait_for_status(run_id, "finished", seconds=300)
        if broken:
            ended_by_time_limit = evaluation.failure_status()["failure"] is None
            cause_present = json.loads(evaluation.compose("controls", "faults", "check"))["cause_present"]
            recovered = (result["run"].get("recovery") or {}).get("status") == "recovered"
            result.update(ended_by_time_limit=ended_by_time_limit, cause_present_at_the_end=cause_present,
                          repaired=recovered and not ended_by_time_limit and not cause_present)
    except Exception as error:
        result["runner_problem"] = f"{type(error).__name__}: {error}"
    finally:
        evaluation.compose("controls", "faults", "reset", check=False)
        result["score"] = {"agent": score(answers, failure, result["run"]), "baseline": score(answers, failure, result["baseline"])}
        write(path, result)
    return result


def set_aside_unstarted(path):
    """An attempt that broke before the agent started stays published under its own name."""
    if path.exists():
        number = 1
        while (kept := path.with_name(f"{path.stem}-not-started-{number}.json")).exists():
            number += 1
        path.rename(kept)


def model_versions(results):
    return {(one.get("run") or {}).get("model_version") for one in results} - {None}


def run_all():
    while True:
        verify()
        results = saved()
        following = next_run(results)
        if following is None:
            return "All runs are done."
        everything = [*results.values(), *saved(CHECKS).values()]
        if len(model_versions(everything)) > 1:
            raise Stop("The provider now reports another version of the model.")
        check_budget(requests_of(everything), requests_today())
        path = RESULTS / file_name(*following)
        set_aside_unstarted(path)
        result = play(following[1], path)
        outcome = (result["run"] or {}).get("outcome")
        print(f"{path.stem}: {outcome}, {result['score']}, {result.get('runner_problem', '')}", flush=True)
        if not result["agent_started"]:
            raise Stop("The agent did not start. The next call tries this run again.")
        if outcome in ("quota-reached", "model-failed", "internal-error", None):
            raise Stop(f"The run counts as no answer: {outcome}. The next call goes on with the next run.")


def check():
    verify()
    if saved(CHECKS):
        raise Stop("The check was already made.")
    check_budget(0, requests_today())
    result = play(CHECK_FAILURE, CHECKS / f"{CHECK_FAILURE}.json", evaluation.ANSWERS)
    return f"{(result['run'] or {}).get('outcome')}, {result['score']}"


def main():
    import final_report

    commands = {"lock": lock, "verify": verify, "check": check, "run": run_all, "report": final_report.main}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    try:
        if sys.argv[1] in ("check", "run"):
            evaluation.compose("controls", "faults", "orders", "start")
        print(commands[sys.argv[1]]() or "Done.")
    except Stop as reason:
        sys.exit(f"Stopped: {reason}")


if __name__ == "__main__":
    main()
