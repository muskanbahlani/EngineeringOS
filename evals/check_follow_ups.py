"""Asks the running app follow-up questions, and writes the answers to a file.

Start the app, then run this in the main folder:  python evals/check_follow_ups.py

It uses the real AI: about 3 requests for each answer, and 3 to read the live data. The
earlier answers are written by us, so we know what "that blocker" means and what has
changed since. See follow_up_questions.json. A person must read and score the answers.
"""

import argparse
import copy
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from run_questions import (
    SECONDS_FOR_EACH_AI_CALL,
    check_ids,
    to_text,
)
from run_questions import ask_again_if_busy as ask

FOLDER = Path(__file__).parent
DAYS_AGO = 3


def make_past(question: dict, evidence: list[dict]) -> dict:
    """The earlier question of the conversation, with the data it was made from."""
    evidence = copy.deepcopy([e for e in evidence if e["source"] in ("jira", "github")])
    for item in evidence:
        read_at = datetime.fromisoformat(item["fetched_at"])
        item["fetched_at"] = (read_at - timedelta(days=DAYS_AGO)).isoformat()
    for change in question["past"]:
        if "add_pull_request" in change:
            pull = next(e for e in evidence if e["record_type"] == "pull_request")
            new = {"record_id": change["add_pull_request"], "title": change["title"]}
            evidence.append({**pull, **new})
            continue
        item = next(e for e in evidence if e["record_id"] == change["record"])
        if change["now"] not in item["content"]:
            sys.exit(f"{change['record']} is different in Jira now. Update the test.")
        item["content"] = item["content"].replace(change["now"], change["then"])
    return {
        **question["earlier"],
        "asked_at": evidence[0]["fetched_at"],
        "claims": [],
        "evidence": evidence,
    }


def check_comparison(question: dict, result: dict) -> str:
    """Did our own code find the change? The AI is not part of this check."""
    texts = [e["content"] for e in result["evidence"] if e["source"] == "comparison"]
    if len(texts) != 1:
        return "NO COMPARISON"
    if question.get("comparison_has", "") not in texts[0]:
        return "COMPARISON WRONG"
    return "comparison right"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--times", type=int, default=2, help="runs of each question")
    parser.add_argument("--name", default="latest-follow-ups")
    args = parser.parse_args()
    data = json.loads((FOLDER / "follow_up_questions.json").read_text("utf-8"))

    live = ask(data["project"], "Why is this project delayed?", [])
    if live["status"] != "done":
        sys.exit(f"The live data could not be read: {live['error']}")
    runs: dict[int, list[dict]] = {q["id"]: [] for q in data["questions"]}
    problems = 0
    for turn in range(1, args.times + 1):
        for question in data["questions"]:
            started = time.monotonic()
            past = json.dumps([make_past(question, live["evidence"])])
            result = ask(data["project"], question["question"], ["--follow-up"], past)
            runs[question["id"]].append(result)
            found = check_comparison(question, result)
            problems += result["report"] is None or found != "comparison right"
            print(
                f"Run {turn}, question {question['id']}: {found}; "
                f"{check_ids(question, result)} ({result['seconds']} s)",
                flush=True,
            )
            wait = SECONDS_FOR_EACH_AI_CALL * max(1, result["ai_calls"])
            time.sleep(max(0, wait - (time.monotonic() - started)))

    texts = []
    for question in data["questions"]:
        understood = [
            f"- Run {number} understood it as: {run['report']['understood_as']}"
            for number, run in enumerate(runs[question["id"]], start=1)
            if run["report"]
        ]
        texts.append(
            f"Earlier question: {question['earlier']['question']}\n\n"
            f"Earlier answer: {question['earlier']['answer']}\n\n"
            + "\n".join(understood)
            + "\n\n"
            + to_text(question, runs[question["id"]])
        )
    path = FOLDER / "results" / f"{args.name}.md"
    path.write_text("# Follow-ups to score\n\n" + "\n".join(texts), encoding="utf-8")
    print(f"Read the answers in {path}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
