"""Tests saved decisions in the running app with the real AI.

Start the app, then run this in the main folder:
    python evals/check_saved_decisions.py

It works in a temporary project, which it deletes at the end. It asks 14 questions, so
it needs about 42 requests to the AI. A person must read and score the answers.
"""

import json
import subprocess
import sys
from pathlib import Path

from run_questions import check_ids

FOLDER = Path(__file__).parent
PROJECT = "Payment Platform V2"


def build_program(steps: list[dict]) -> str:
    return join_program(
        "saved_decisions_in_app.py", {"project": PROJECT, "steps": steps}
    )


def join_program(name: str, data: dict) -> str:
    """Put the test data and the temporary project in front of a test program."""
    files = ("temporary_project_in_app.py", name)
    code = "\n\n".join((FOLDER / file).read_text("utf-8") for file in files)
    # Written as JSON inside a string, so no word in the data can become code.
    return f"import json\n\nDATA = json.loads({json.dumps(data)!r})\n\n{code}"


def run_in_app(program: str) -> dict:
    """Run it in the backend container. Its last line is the result."""
    command = ["docker", "compose", "exec", "-T", "backend", "python", "-"]
    result = None
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as process:
        process.stdin.write(program)
        process.stdin.close()
        for line in process.stdout:
            if line.startswith("RESULT "):
                result = json.loads(line.removeprefix("RESULT "))
            else:
                print(line, end="", flush=True)
    if result is None:
        sys.exit("The test did not finish.")
    return result


def to_text(step: dict, results: list[dict]) -> str:
    lines = [f"## {step['id']}. {step['what']}", ""]
    lines += [f"- Saved: {d['text']} ({d['source']})" for d in step["decisions"]]
    lines += [f"- Must say: {text}" for text in step.get("must_say", [])]
    lines += [f"- Must not say: {text}" for text in step.get("must_not_say", [])]
    for number, result in enumerate(results, start=1):
        lines += ["", f"### Answer {number}: {result['question']}", ""]
        report = result["report"]
        if report is None:
            lines.append(f"Failed: {result['error']}")
            continue
        records = {e["evidence_id"]: e["record_id"] for e in result["evidence"]}
        lines += [report["answer"], ""]
        if report["answer_why_weak"]:
            lines.append(f"- Weak answer: {report['answer_why_weak']}")
        if "exact_ids" in step:
            lines.append(f"- IDs: {check_ids(step, result)}")
        if report["understood_as"]:
            lines.append(f"- Understood as: {report['understood_as']}")
        for finding in report["findings"]:
            proof = ", ".join(records[i] for i in finding["evidence_ids"])
            lines.append(f"- ({finding['check']}) {finding['claim']} [{proof}]")
        lines += [f"- Not confirmed: {text}" for text in report["not_confirmed"]]
        lines += [f"- Suggested decision: {d['text']}" for d in report["decisions"]]
        for item in report["not_supported"]:
            lines.append(f"- Removed: {item['claim']} ({item['reason']})")
    return "\n".join(lines) + "\n"


def main() -> int:
    data = json.loads((FOLDER / "saved_decisions.json").read_text("utf-8"))
    answers = run_in_app(build_program(data["steps"]))
    texts = map(to_text, data["steps"], answers["answers"])
    path = FOLDER / "results" / "latest-saved-decisions.md"
    path.write_text("# Answers to score\n\n" + "\n".join(texts), encoding="utf-8")
    print(f"Read the answers in {path}")
    return 0 if answers["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
