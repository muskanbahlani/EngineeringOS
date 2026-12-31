"""Asks the running app the test questions, and writes the answers to a file.

Start the app, then run this in the main folder:  python evals/run_questions.py

It uses the real AI: 10 questions x 3 times, with 3 to 6 requests for each answer. The
answers go to evals/results/. Python scores the lists of tasks. A person must score the
rest.

To compare versions, turn AI steps off or use another model:
    python evals/run_questions.py --questions new_questions --without planner
"""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

FOLDER = Path(__file__).parent
QUESTIONS = FOLDER / "questions.json"
# 40 questions together. Use the hidden ones only to measure a finished version.
FILES = ("questions", "new_questions", "hard_questions", "hidden_questions")
# The free AI allows about 15 requests per minute.
SECONDS_FOR_EACH_AI_CALL = 5
# If the limit of one minute is used up, for example by another test, wait and ask once
# more. An answer without the second check would not show what the app can do.
MAX_TRIES = 3
SECONDS_AFTER_A_LIMIT = 65


def ask(project: str, question: str, options: list[str], data: str = "") -> dict:
    compose = ["docker", "compose", "exec", "-T", "backend"]
    command = [*compose, "python", "-m", "app.manage", "ask", *options]
    command += ["--", project, question]
    result = subprocess.run(
        command, check=False, capture_output=True, text=True, input=data
    )
    if result.returncode != 0:
        sys.exit(f"Could not ask. Is the app running?\n{result.stderr}")
    return json.loads(result.stdout)


def ask_again_if_busy(
    project: str, question: str, options: list[str], data: str = ""
) -> dict:
    for attempt in range(1, MAX_TRIES + 1):
        result = ask(project, question, options, data)
        if not was_busy(result) or attempt == MAX_TRIES:
            break
        print("The AI was too busy. Trying again in a minute.", flush=True)
        time.sleep(SECONDS_AFTER_A_LIMIT)
    return result


def was_busy(result: dict) -> bool:
    report = result["report"]
    return report is None or report.get("second_check") == "failed"


def check_ids(question: dict, result: dict) -> str:
    """Compare the task and pull request IDs in the short answer with the truth."""
    if result["report"] is None:
        return f"failed: {result['error']}"
    if "exact_ids" not in question:
        return "score by hand"
    expected = set(question["exact_ids"])
    got = set(re.findall(r"PAY-\d+|#\d+", result["report"]["answer"]))
    if got == expected:
        return "right"
    problems = []
    if expected - got:
        problems.append(f"missing {', '.join(sorted(expected - got))}")
    if got - expected:
        problems.append(f"also names {', '.join(sorted(got - expected))}")
    return "; ".join(problems)


def check_document(question: dict, result: dict) -> str | None:
    """Was the right document found, and is it the proof of a finding?"""
    if "document" not in question or result["report"] is None:
        return None
    wanted = question["document"]
    name = wanted["file"]
    if "page" in wanted:
        name += f", page {wanted['page']}"
    ids = {e["evidence_id"] for e in result["evidence"] if e["record_id"] == name}
    if not ids:
        return f"{name} was not found"
    used = {i for f in result["report"]["findings"] for i in f["evidence_ids"]}
    return f"{name} was found" + (" and used" if ids & used else ", but not used")


def to_text(question: dict, runs: list[dict]) -> str:
    """Put the true answer next to what the app said, so a person can score it."""
    lines = [f"## {question['id']}. {question['question']}", "", "**True answer**", ""]
    if "answer" in question:
        lines.append(f"- {question['answer']}")
    if "exact_ids" in question:
        lines.append(f"- {', '.join(question['exact_ids'])}")
    lines += [f"- Must say: {text}" for text in question.get("must_say", [])]
    lines += [f"- Must not say: {text}" for text in question.get("must_not_say", [])]
    for number, run in enumerate(runs, start=1):
        lines += ["", f"### Run {number}: {check_ids(question, run)}", ""]
        report = run["report"]
        if report is None:
            continue
        records = {e["evidence_id"]: e["record_id"] for e in run["evidence"]}
        lines += [report["answer"], ""]
        if document := check_document(question, run):
            lines += [f"- Document check: {document}"]
        for finding in report["findings"]:
            proof = ", ".join(records[i] for i in finding["evidence_ids"])
            label = f"{finding['kind']}, {finding['check']}"
            lines.append(f"- ({label}) {finding['claim']} [{proof}]")
        for name, items in (
            ("Next step", [step["action"] for step in report["next_steps"]]),
            ("Not confirmed", report["not_confirmed"]),
            ("Missing", report["missing"]),
            ("Suggested decision", [d["text"] for d in report["decisions"]]),
            ("Removed by our check", report["removed"]),
            (
                "Removed by the Verifier",
                [f"{i['claim']} ({i['reason']})" for i in report["not_supported"]],
            ),
        ):
            lines += [f"- {name}: {item}" for item in items]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--times", type=int, default=3, help="runs of each question")
    parser.add_argument("--name", default="latest", help="name of the result files")
    parser.add_argument("--questions", default="questions", choices=list(FILES))
    parser.add_argument("--only", type=int, help="the number of a single question")
    parser.add_argument(
        "--without", action="append", choices=["planner", "verifier"], default=[]
    )
    parser.add_argument("--model", help="use another Gemini model")
    args = parser.parse_args()
    options = [f"--without={step}" for step in args.without]
    if args.model:
        options.append(f"--model={args.model}")

    path = QUESTIONS.with_stem(args.questions)
    expected = json.loads(path.read_text(encoding="utf-8"))
    questions = [q for q in expected["questions"] if args.only in (None, q["id"])]
    runs: dict[int, list[dict]] = {question["id"]: [] for question in questions}
    results = FOLDER / "results"
    results.mkdir(exist_ok=True)
    failed = 0
    for turn in range(1, args.times + 1):
        for question in questions:
            started = time.monotonic()
            result = ask_again_if_busy(
                expected["project"], question["question"], options
            )
            runs[question["id"]].append(result)
            failed += result["report"] is None
            checks = [check_ids(question, result), check_document(question, result)]
            print(
                f"Run {turn}, question {question['id']}: "
                f"{'; '.join(filter(None, checks))} ({result['seconds']} s)",
                flush=True,
            )
            # Save after every answer, so nothing is lost if something stops.
            data = json.dumps(runs, indent=1, ensure_ascii=False)
            (results / f"{args.name}.json").write_text(data, encoding="utf-8")
            wait = SECONDS_FOR_EACH_AI_CALL * max(1, result["ai_calls"])
            wait -= time.monotonic() - started
            time.sleep(max(0, wait))

    texts = [to_text(question, runs[question["id"]]) for question in questions]
    path = results / f"{args.name}.md"
    path.write_text("# Answers to score\n\n" + "\n".join(texts), encoding="utf-8")

    everything = [run for group in runs.values() for run in group]
    seconds = sorted(run["seconds"] for run in everything)
    print(f"\nFailed: {failed} of {len(everything)}")
    print(f"Time: middle {seconds[len(seconds) // 2]} s, slowest {seconds[-1]} s")
    for name in ("tokens_in", "tokens_out", "ai_calls"):
        print(
            f"Average {name}: {sum(r[name] for r in everything) / len(everything):.1f}"
        )
    print(f"Read the answers in {path}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
