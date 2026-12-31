"""Works out the numbers of an evaluation from the saved answers. It uses no AI.

First run evals/run_questions.py. Then give this the names of the results:
    python evals/measure.py final-questions final-hidden_questions

A person reads the answers and writes the scores in a file such as
evals/results/phase-8-scores.json. Add --scores FILE to count those too.
"""

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

from run_questions import FILES, FOLDER

SCORES = ("full", "partial", "wrong")


def load_questions() -> dict[int, dict]:
    questions = {}
    for name in FILES:
        data = json.loads((FOLDER / f"{name}.json").read_text("utf-8"))
        questions |= {question["id"]: question for question in data["questions"]}
    return questions


def percent(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "nothing to count"


def measure(questions: dict[int, dict], runs: dict[int, list[dict]]) -> dict[str, str]:
    """Everything that Python can count without understanding a sentence."""
    everything = [run for group in runs.values() for run in group]
    answered = [(i, run) for i, group in runs.items() for run in group if run["report"]]
    found = named = expected = right_lists = lists = 0
    good_plans = plans = places = used = 0
    checks = {"supported": 0, "weak": 0, "not_checked": 0}
    weak_answers = 0
    for number, run in answered:
        question, report = questions[number], run["report"]
        if "exact_ids" in question:
            wanted = set(question["exact_ids"])
            got = set(re.findall(r"PAY-\d+|#\d+", report["answer"]))
            found, named = found + len(wanted & got), named + len(got)
            expected, lists = expected + len(wanted), lists + 1
            right_lists += wanted == got
        if report["plan"]:
            plans += 1
            good_plans += set(question["needs"]) <= set(report["plan"]["sources"])
        if "document" in question:
            wanted = question["document"]
            name = wanted["file"]
            name += f", page {wanted['page']}" if "page" in wanted else ""
            ids = {e["evidence_id"] for e in run["evidence"] if e["record_id"] == name}
            places += 1
            used += any(ids & set(f["evidence_ids"]) for f in report["findings"])
        weak_answers += bool(report["answer_why_weak"])
        for finding in report["findings"]:
            checks[finding["check"]] += 1
    seconds = [run["seconds"] for run in everything]
    findings = sum(checks.values())
    return {
        "Questions with an answer": percent(len(answered), len(everything)),
        "Lists that are exactly right": percent(right_lists, lists),
        "Recall of the lists": percent(found, expected),
        "Precision of the lists": percent(found, named),
        "Plans with all sources that are needed": percent(good_plans, plans),
        "Right document used as proof": percent(used, places),
        "Findings marked weak by the Verifier": percent(checks["weak"], findings),
        "Short answers marked weak": percent(weak_answers, len(answered)),
        "Time": f"middle {statistics.median(seconds):.1f} s, slowest {max(seconds)} s",
        **{
            f"Average {name.replace('_', ' ')}": f"{statistics.mean(run[name] for run in everything):,.1f}"
            for name in ("ai_calls", "tokens_in", "tokens_out")
        },
    }


def count_scores(
    questions: dict[int, dict], scores: dict[int, list[dict]]
) -> dict[str, str]:
    """What a person has scored. "claims" is the number of findings in an answer and
    "unsupported" says how many of them their proof does not back."""
    everything = [(i, score) for i, group in scores.items() for score in group]
    output = {
        f"Answers: {name}": percent(
            sum(score["score"] == name for _, score in everything), len(everything)
        )
        for name in SCORES
    }
    refused = [
        s["score"] == "full" for i, s in everything if is_unanswerable(i, questions)
    ]
    claims = sum(score["claims"] for _, score in everything)
    unsupported = sum(score["unsupported"] for _, score in everything)
    return {
        **output,
        'Right "I do not know"': percent(sum(refused), len(refused)),
        "Findings that their proof supports": percent(claims - unsupported, claims),
        "Findings without real support": percent(unsupported, claims),
    }


def is_unanswerable(number: int, questions: dict[int, dict]) -> bool:
    return questions[number].get("unanswerable", False)


def with_numbers(data: dict[str, list]) -> dict[int, list]:
    return {int(number): items for number, items in data.items()}  # JSON has only text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="+", help="results without .json")
    parser.add_argument("--scores", help="the scores of a person, a JSON file")
    args = parser.parse_args()
    questions = load_questions()
    runs: dict[int, list[dict]] = {}
    for name in args.names:
        text = (FOLDER / "results" / f"{name}.json").read_text("utf-8")
        for number, group in with_numbers(json.loads(text)).items():
            runs.setdefault(number, []).extend(group)
    table = measure(questions, runs)
    if args.scores:
        scores = json.loads(Path(args.scores).read_text("utf-8"))["answers"]
        table |= count_scores(questions, with_numbers(scores))
    for name, value in table.items():
        print(f"{name}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
