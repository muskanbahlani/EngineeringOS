import json

import pytest
import run_questions

QUESTIONS = json.loads(run_questions.QUESTIONS.read_text(encoding="utf-8"))["questions"]


def answer(text):
    return {
        "error": None,
        "seconds": 5.0,
        "tokens_in": 100,
        "tokens_out": 10,
        "evidence": [{"evidence_id": "E1", "record_id": "PAY-14"}],
        "report": {
            "answer": text,
            "findings": [
                {"claim": "It waits.", "kind": "fact", "evidence_ids": ["E1"]}
            ],
            "next_steps": [],
            "not_confirmed": ["The date."],
            "missing": [],
            "removed": [],
        },
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("They are #4 and #6.", "right"),
        ("It is #4.", "missing #6"),
        ("#4 and #6. #5 is a draft.", "also names #5"),
        ("Only #5.", "missing #4, #6; also names #5"),
    ],
)
def test_ids_are_compared(text, expected):
    assert run_questions.check_ids(QUESTIONS[8], answer(text)) == expected


def test_failed_run():
    result = {**answer(""), "report": None, "error": "Gemini is off."}

    assert run_questions.check_ids(QUESTIONS[0], result) == "failed: Gemini is off."


def test_all_questions_are_asked_and_saved(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(run_questions, "FOLDER", tmp_path)
    monkeypatch.setattr(run_questions, "ask", lambda *_: answer("Could not confirm."))
    monkeypatch.setattr(run_questions.time, "sleep", lambda _: None)
    monkeypatch.setattr("sys.argv", ["run_questions.py", "--times", "2"])

    assert run_questions.main() == 0

    text = (tmp_path / "results" / "latest.md").read_text(encoding="utf-8")
    assert text.count("### Run 2: ") == 10
    assert "- (fact) It waits. [PAY-14]" in text
    assert "Failed: 0 of 20" in capsys.readouterr().out
