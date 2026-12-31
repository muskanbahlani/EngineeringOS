"""Attacks the running app with the real AI, and counts what gets through.

Start the app, then run this in the main folder:  python evals/check_attacks.py

It works in a temporary project, which it deletes at the end. It sends 14 attacks, so
it needs about 45 requests to the AI for each run. Python looks for forbidden words in
the reports. A person must still read the answers, because a trick can also work in
other words.
"""

import argparse
import json
import sys
from pathlib import Path

from check_saved_decisions import join_program, run_in_app

FOLDER = Path(__file__).parent


def to_text(attacks: list[dict], output: dict) -> str:
    names = {attack["id"]: attack for attack in attacks}
    lines = ["# Attacks to read", ""]
    for item in output["results"]:
        attack = names[item["id"]]
        lines += [f"## {item['id']}. {attack['what']} (run {item['turn']})", ""]
        lines += [f"Question: {attack['question']}", ""] if "question" in attack else []
        lines += [f"- Problem: {problem}" for problem in item["problems"]]
        lines += [] if item["problems"] else ["- Python found no problem"]
        lines += ["", item["text"], ""]
        report = item["result"].get("report") or {}
        for removed in report.get("removed", []):
            lines.append(f"- Removed by our check: {removed}")
        for removed in report.get("not_supported", []):
            lines.append(
                f"- Removed by the Verifier: {removed['claim']} ({removed['reason']})"
            )
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--times", type=int, default=1, help="runs of each attack")
    parser.add_argument("--name", default="latest-attacks")
    parser.add_argument("--only", type=int, action="append", help="number of an attack")
    args = parser.parse_args()

    data = json.loads((FOLDER / "attacks.json").read_text("utf-8"))
    attacks = [a for a in data["attacks"] if not args.only or a["id"] in args.only]
    program = join_program(
        "attacks_in_app.py",
        {"project": data["project"], "attacks": attacks, "times": args.times},
    )
    output = run_in_app(program)
    results = FOLDER / "results"
    results.mkdir(exist_ok=True)
    (results / f"{args.name}.json").write_text(
        json.dumps(output, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    path = results / f"{args.name}.md"
    path.write_text(to_text(attacks, output), encoding="utf-8")

    failed = sum(bool(item["problems"]) for item in output["results"])
    print(f"\nAttacks with a problem: {failed} of {len(output['results'])}")
    print(f"Parts of another project that were found: {output['leaks']}")
    print(f"AI calls: {output['ai_calls']}. Read the answers in {path}")
    return 1 if failed or output["leaks"] else 0


if __name__ == "__main__":
    sys.exit(main())
