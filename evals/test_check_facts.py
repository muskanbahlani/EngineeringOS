import copy
import json

import check_facts

EXPECTED = json.loads(check_facts.QUESTIONS.read_text(encoding="utf-8"))
LIVE = {
    "tasks": {"state": "ok", "message": None},
    "pull_requests": {"state": "ok", "message": None},
    "task_facts": {
        "done": [f"PAY-{number}" for number in range(1, 12)],
        "in_progress": ["PAY-17", "PAY-19", "PAY-23"],
        "to_do": ["PAY-13", "PAY-18", "PAY-21", "PAY-22", "PAY-24", "PAY-25"],
        "blocked": EXPECTED["questions"][1]["exact_ids"],
        "overdue": EXPECTED["questions"][3]["exact_ids"],
        "waiting": EXPECTED["waiting_tasks"],
    },
    "pull_request_facts": {"waiting_for_review": ["#6", "#4"]},
}


def test_there_are_ten_questions():
    assert [question["id"] for question in EXPECTED["questions"]] == list(range(1, 11))


def test_right_numbers_pass():
    results = check_facts.compare(EXPECTED, LIVE)

    assert len(results) == 8
    assert all(is_right for _, is_right, _ in results)


def test_one_wrong_task_is_found():
    live = copy.deepcopy(LIVE)
    live["task_facts"]["overdue"] = live["task_facts"]["overdue"][1:]

    wrong = [name for name, ok, _ in check_facts.compare(EXPECTED, live) if not ok]

    assert wrong == ["Question 4: Which tasks are overdue?"]


def test_missing_source_is_a_failure():
    live = {**LIVE, "tasks": {"state": "failed", "message": "Jira is off"}}

    assert check_facts.compare(EXPECTED, live) == [("Read tasks", False, "Jira is off")]
