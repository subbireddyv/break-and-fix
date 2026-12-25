"""The approve command. It shows the suggested fix and asks before anything is changed."""

import sys

import httpx

SOCKET = "/run/fixes/fixes.sock"
USAGE = """Usage:
  approve RUN           Show the suggested fix of a run and decide about it
  approve RUN --script  Approve without a question. Only for the test runs, which record this."""


def main():
    match sys.argv[1:]:
        case [run_id]:
            by = "person"
        case [run_id, "--script"]:
            by = "script"
        case _:
            sys.exit(USAGE)

    with httpx.Client(transport=httpx.HTTPTransport(uds=SOCKET), base_url="http://fixes", timeout=30) as http:
        proposal = _read(http.get(f"/proposals/{run_id}"))
        print(f"Suggested fix: {proposal['description']}")
        approved = by == "script" or _ask()
        decision = {"run_id": run_id, "fix": proposal["fix"], "approved": approved, "by": by}
        outcome = _read(http.post("/decisions", json=decision))
    if not approved:
        print("Declined. Nothing was changed.")
    elif outcome["worked"]:
        print(f"{outcome['detail']} The first window shows whether the store recovers.")
    else:
        sys.exit(f"The fix could not be completed: {outcome['detail']}")


def _ask():
    if not sys.stdin.isatty():
        sys.exit("A person has to approve this in a terminal.")
    return input("Type yes to run it: ").strip().lower() == "yes"


def _read(response):
    if response.status_code != 200:
        sys.exit(str(response.json()["detail"]))
    return response.json()


if __name__ == "__main__":
    main()
