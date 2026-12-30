"""Asks the real AI questions that need Slack. You do not need a Slack workspace.

Start the app, then run this in the main folder:
    python evals/check_slack.py

The messages come from sample_data/slack/messages.md. It asks 5 questions, so it needs
about 15 requests to the AI. A person must read and score the answers.
"""

import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

FOLDER = Path(__file__).parent
MESSAGES = FOLDER.parent / "sample_data" / "slack" / "messages.md"
PROJECT = "Payment Platform V2"
QUESTIONS = [
    ("What is the ExamplePay ticket number?", "EP-4821"),
    (
        "What did ExamplePay answer on 22 December?",
        "The request is in their queue. They gave no date.",
    ),
    ("When is the daily stand-up from January?", "10:30, not 10:00"),
    (
        "Has Developer B been asked to write the rollback plan?",
        "No, by their own message of 21 December. Must not blame them.",
    ),
    (
        "Why is Payment Platform V2 delayed?",
        "No owner for the rollback plan, no sandbox keys, no reviewer. Not the stand-up.",
    ),
]


def read_threads(text: str) -> list[list[dict]]:
    """Turn the file into messages in the shape that Slack uses."""
    threads = []
    for number, part in enumerate(
        re.split(r"^## Message \d+$", text, flags=re.MULTILINE)[1:]
    ):
        lines = re.findall(r"^(?:> |- Reply: )(.+)$", part, flags=re.MULTILINE)
        day = int(re.search(r"\((\d+) Dec\)", lines[0])[1])
        first = datetime(2026, 12, day, 6 + number).timestamp()
        thread = [
            # The person who wrote it is the words before the date.
            {"ts": f"{first + 300 * i:.6f}", "user": line.split(" (")[0], "text": line}
            for i, line in enumerate(lines)
        ]
        if len(thread) > 1:
            thread[0]["reply_count"] = len(thread) - 1
            thread[0]["latest_reply"] = thread[-1]["ts"]
        threads.append(thread)
    return threads


def build_program() -> str:
    code = (FOLDER / "slack_in_app.py").read_text("utf-8")
    data = json.dumps(
        {
            "project": PROJECT,
            "questions": [question for question, _ in QUESTIONS],
            "threads": read_threads(MESSAGES.read_text("utf-8")),
        }
    )
    # Written as JSON inside a string, so no word in the data can become code.
    return f"import json\n\nDATA = json.loads({data!r})\n\n{code}"


def to_text(question: str, truth: str, result: dict) -> str:
    lines = [f"## {question}", "", f"- True answer: {truth}"]
    report = result["report"]
    if report is None:
        return "\n".join([*lines, f"- Failed: {result['error']}", ""])
    records = {e["evidence_id"]: e["record_id"] for e in result["evidence"]}
    lines += [f"- Second check: {report['second_check']}"]
    lines += [f"- Planned to read: {', '.join(report['plan']['sources'])}"]
    lines += ["", report["answer"], ""]
    if report["answer_why_weak"]:
        lines.append(f"- Weak answer: {report['answer_why_weak']}")
    for finding in report["findings"]:
        proof = ", ".join(records[i] for i in finding["evidence_ids"])
        lines.append(f"- ({finding['check']}) {finding['claim']} [{proof}]")
    lines += [f"- Not confirmed: {text}" for text in report["not_confirmed"]]
    lines += [f"- Missing: {text}" for text in report["missing"]]
    for item in report["not_supported"]:
        lines.append(f"- Removed: {item['claim']} ({item['reason']})")
    return "\n".join(lines) + "\n"


def main() -> int:
    command = ["docker", "compose", "exec", "-T", "backend", "python", "-"]
    done = subprocess.run(
        command,
        check=False,  # the answers that did arrive are still worth reading
        input=build_program(),
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    results = [
        json.loads(line.removeprefix("RESULT "))
        for line in done.stdout.splitlines()
        if line.startswith("RESULT ")
    ]
    pairs = zip(QUESTIONS, results, strict=False)
    texts = [to_text(question, truth, result) for (question, truth), result in pairs]
    path = FOLDER / "results" / "latest-slack.md"
    path.write_text("# Answers to score\n\n" + "\n".join(texts), encoding="utf-8")
    answered = sum(result["report"] is not None for result in results)
    print(f"{answered} of {len(QUESTIONS)} questions have an answer. Read {path}")
    return 0 if answered == len(QUESTIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
