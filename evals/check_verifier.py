"""Tests the Verifier alone: how many false claims does it catch?

Start the app, then run this in the main folder:  python evals/check_verifier.py

It sends 4 made-up reports to the real AI, 3 times each, so it needs 12 requests.
"""

import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

CLAIMS = Path(__file__).parent / "verifier_claims.json"
SECONDS_BETWEEN_REPORTS = 4  # the free AI allows about 15 requests per minute


MAX_TRIES = 4
SECONDS_BEFORE_NEXT_TRY = 45


def judge(project: str, report: dict, options: list[str]) -> dict[str, dict]:
    """Ask again after a short problem, such as a busy AI or a lost connection."""
    compose = ["docker", "compose", "exec", "-T", "backend"]
    command = [*compose, "python", "-m", "app.manage", "check-claims", *options]
    for attempt in range(1, MAX_TRIES + 1):
        result = subprocess.run(
            [*command, "--", project],
            input=json.dumps(report),
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
        print(f"Try {attempt} failed: {result.stderr.strip()[-300:]}", flush=True)
        if attempt < MAX_TRIES:
            time.sleep(SECONDS_BEFORE_NEXT_TRY)
    sys.exit("Could not check the claims.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--times", type=int, default=3)
    parser.add_argument("--model", help="use another Gemini model")
    args = parser.parse_args()
    options = [f"--model={args.model}"] if args.model else []

    data = json.loads(CLAIMS.read_text(encoding="utf-8"))
    counts = {True: Counter(), False: Counter()}
    for turn in range(1, args.times + 1):
        for report in data["reports"]:
            verdicts = judge(data["project"], report, options)
            for number, claim in enumerate([report["answer"], *report["findings"]]):
                check = verdicts.get(str(number), {"verdict": "missing", "reason": ""})
                counts[claim["true"]][check["verdict"]] += 1
                good = "supported" if claim["true"] else "not_supported"
                if check["verdict"] != good:
                    kind = "true" if claim["true"] else "false"
                    print(
                        f"Run {turn}, {kind} claim was {check['verdict']}: "
                        f"{claim['claim']} ({check['reason']})",
                        flush=True,
                    )
            time.sleep(SECONDS_BETWEEN_REPORTS)

    for is_true, name in ((False, "False claims"), (True, "True claims")):
        found = counts[is_true]
        print(
            f"{name}: {found.total()}. Removed: {found['not_supported']}. "
            f"Marked weak: {found['weak']}. Accepted: {found['supported']}. "
            f"Not judged: {found['missing']}."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
