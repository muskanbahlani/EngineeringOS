"""Compares the live numbers of the running app with the true answers.

Start the app, then run this in the main folder:  python evals/check_facts.py
"""

import json
import subprocess
import sys
from pathlib import Path

QUESTIONS = Path(__file__).parent / "questions.json"


def read_live_facts(project: str) -> dict:
    compose = ["docker", "compose", "exec", "-T", "backend"]
    command = [*compose, "python", "-m", "app.manage", "facts", project]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"Could not read the numbers. Is the app running?\n{result.stderr}")
    return json.loads(result.stdout)


def compare(expected: dict, live: dict) -> list[tuple[str, bool, str]]:
    """Return a name, right or wrong, and what we got, for every check."""
    for name in ("tasks", "pull_requests"):
        if live[name]["state"] != "ok":
            return [(f"Read {name}", False, live[name]["message"] or "not connected")]

    facts = {**live["task_facts"], **live["pull_request_facts"]}
    results = []
    for status, count in expected["status_counts"].items():
        got = len(facts[status])
        results.append((f"{count} tasks are {status}", got == count, str(got)))
    lists = [("Tasks that wait", "waiting", expected["waiting_tasks"])]
    for question in expected["questions"]:
        if "fact" in question:
            name = f"Question {question['id']}: {question['question']}"
            lists.append((name, question["fact"], question["exact_ids"]))
    for name, fact, ids in lists:
        got = facts[fact]
        results.append((name, sorted(got) == sorted(ids), ", ".join(got)))
    return results


def main() -> int:
    expected = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    results = compare(expected, read_live_facts(expected["project"]))
    for name, is_right, got in results:
        print(f"{'OK   ' if is_right else 'WRONG'}  {name}  ->  {got}")
    wrong = sum(not is_right for _, is_right, _ in results)
    print(f"\n{len(results) - wrong} of {len(results)} checks are right.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
