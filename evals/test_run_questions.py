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
        "ai_calls": 3,
        "evidence": [{"evidence_id": "E1", "record_id": "PAY-14"}],
        "report": {
            "answer": text,
            "findings": [
                {
                    "claim": "It waits.",
                    "kind": "fact",
                    "evidence_ids": ["E1"],
                    "check": "supported",
                }
            ],
            "next_steps": [],
            "not_confirmed": ["The date."],
            "missing": [],
            "removed": [],
            "decisions": [{"text": "The Data Lead approves."}],
            "not_supported": [{"claim": "It is late.", "reason": "No date."}],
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
    assert "- (fact, supported) It waits. [PAY-14]" in text
    assert "- Removed by the Verifier: It is late. (No date.)" in text
    assert "Failed: 0 of 20" in capsys.readouterr().out


def test_document_check():
    question = QUESTIONS[2]  # wants page 3 of the schema design
    result = answer("It waits.")
    assert "was not found" in run_questions.check_document(question, result)

    page = {
        "evidence_id": "E2",
        "record_id": "03-ledger-schema-design.pdf, page 3",
    }
    result["evidence"].append(page)
    assert "but not used" in run_questions.check_document(question, result)

    result["report"]["findings"][0]["evidence_ids"].append("E2")
    assert "found and used" in run_questions.check_document(question, result)
    assert run_questions.check_document(QUESTIONS[0], result) is None


def test_a_version_can_be_chosen(monkeypatch, tmp_path):
    asked = []

    def ask(project, question, options, data=""):
        asked.append((question, options))
        return answer("Could not confirm.")

    monkeypatch.setattr(run_questions, "FOLDER", tmp_path)
    monkeypatch.setattr(run_questions, "ask", ask)
    monkeypatch.setattr(run_questions.time, "sleep", lambda _: None)
    options = ["--times=1", "--questions=new_questions", "--without=planner"]
    monkeypatch.setattr("sys.argv", ["run_questions.py", *options, "--model=other"])

    assert run_questions.main() == 0

    assert len(asked) == 10
    monkeypatch.setattr("sys.argv", ["run_questions.py", "--times=2", "--only=1"])
    run_questions.main()
    assert asked[10:] == [("Why is Payment Platform V2 delayed?", [])] * 2
    assert asked[0] == (
        "What has to happen before the database migration can run?",
        ["--without=planner", "--model=other"],
    )


def test_a_busy_ai_is_asked_again(monkeypatch):
    failed = {**answer(""), "report": None, "error": "The AI limit is used up."}
    unchecked = answer("It waits.")
    unchecked["report"]["second_check"] = "failed"
    replies = [failed, unchecked, answer("It waits."), answer("Not asked.")]
    monkeypatch.setattr(run_questions, "ask", lambda *_: replies.pop(0))
    monkeypatch.setattr(run_questions.time, "sleep", lambda _: None)

    result = run_questions.ask_again_if_busy("P", "Why?", [])

    assert result["report"]["answer"] == "It waits."
    assert len(replies) == 1
