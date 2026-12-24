"""Checks that the document search finds the right page. It uses no AI and no keys.

Start the app and run scripts/load_sample_documents.py once. Then run this in the main
folder:  python evals/check_retrieval.py
"""

import json
import subprocess
import sys
from pathlib import Path

QUESTIONS = Path(__file__).parent / "document_questions.json"
# At least this share of the questions must be a hit, or the check fails.
GOAL = 0.9


def search(project: str, text: str) -> list[dict]:
    compose = ["docker", "compose", "exec", "-T", "backend"]
    command = [*compose, "python", "-m", "app.manage", "search", project, text]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"Could not search. Is the app running?\n{result.stderr}")
    return json.loads(result.stdout)


def name(place: list | tuple) -> str:
    file, page = place
    return f"{file}, page {page}" if page else file


def main() -> int:
    expected = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    project = expected["project"]
    hits = 0
    for question in expected["questions"]:
        found = [
            (p["filename"], p["page"]) for p in search(project, question["question"])
        ]
        places = [tuple(place) for place in question["found_in"]]
        ranks = [found.index(place) + 1 for place in places if place in found]
        hits += bool(ranks)
        result = f"found at place {min(ranks)}" if ranks else "NOT FOUND"
        print(f"{result}: {question['question']}", flush=True)
        if not ranks:
            print(f"  looked for: {'; '.join(map(name, places))}")
            print(f"  got: {'; '.join(map(name, found)) or 'nothing'}")

    wrong = 0
    for text in expected["nothing_to_find"]:
        found = search(project, text)
        wrong += bool(found)
        print(f"{'WRONG, found something' if found else 'found nothing'}: {text}")

    count = len(expected["questions"])
    print(f"\nRetrieval hit rate: {hits} of {count} ({hits / count:.0%})")
    return 0 if hits / count >= GOAL and not wrong else 1


if __name__ == "__main__":
    sys.exit(main())
