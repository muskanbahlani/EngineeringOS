import json

import pytest
from check_follow_ups import FOLDER, check_comparison, make_past

EVIDENCE = [
    {
        "record_id": record_id,
        "record_type": kind,
        "source": source,
        "title": "Name",
        "content": content,
        "fetched_at": "2026-12-29T10:00:00+05:30",
    }
    for record_id, kind, source, content in (
        ("PAY-19", "issue", "jira", "Status: In Progress\nOwner: Ana"),
        ("PAY-17", "issue", "jira", "Status: In Progress\nOwner: Ana"),
        ("#4", "pull_request", "github", "Status: open, waiting for review"),
        ("notes.md", "passage", "document", "Text"),
    )
]
QUESTIONS = json.loads((FOLDER / "follow_up_questions.json").read_text("utf-8"))


def test_every_past_can_be_made():
    pasts = {q["id"]: make_past(q, EVIDENCE) for q in QUESTIONS["questions"]}

    assert pasts[31]["evidence"][0]["content"] == "Status: To Do\nOwner: Ana"
    assert [e["record_id"] for e in pasts[34]["evidence"]] == [
        "PAY-19",
        "PAY-17",
        "#4",
        "#90",
    ]
    assert pasts[32]["asked_at"] == "2026-12-26T10:00:00+05:30"
    assert EVIDENCE[0]["content"].startswith("Status: In Progress")  # not changed


def test_the_test_stops_if_jira_is_different():
    other = [{**EVIDENCE[0], "content": "Status: Done"}, *EVIDENCE[1:]]
    with pytest.raises(SystemExit, match="Update the test"):
        make_past(QUESTIONS["questions"][0], other)


def test_check_comparison():
    question = {"comparison_has": "is now"}
    found = {"source": "comparison", "content": "x is now y"}

    assert check_comparison(question, {"evidence": [found]}) == "comparison right"
    found["content"] = "Nothing changed"
    assert check_comparison(question, {"evidence": [found]}) == "COMPARISON WRONG"
    assert check_comparison(question, {"evidence": []}) == "NO COMPARISON"
