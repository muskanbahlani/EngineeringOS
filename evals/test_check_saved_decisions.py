import ast
import json

from check_saved_decisions import FOLDER, build_program, to_text

STEPS = json.loads((FOLDER / "saved_decisions.json").read_text("utf-8"))["steps"]


def test_the_program_is_valid_and_keeps_the_data():
    program = build_program([{**STEPS[0], "what": "Quotes ' \" and\nnew lines"}])

    first_value = ast.parse(program).body[1].value.args[0]
    data = json.loads(ast.literal_eval(first_value))
    assert data["steps"][0]["what"] == "Quotes ' \" and\nnew lines"


def test_the_text_to_score():
    result = {
        "question": "Which tasks are overdue?",
        "error": None,
        "evidence": [{"evidence_id": "E9", "record_id": "Saved decision 3"}],
        "report": {
            "answer": "PAY-12.",
            "answer_why_weak": None,
            "understood_as": None,
            "findings": [
                {"claim": "It is late.", "check": "supported", "evidence_ids": ["E9"]}
            ],
            "not_confirmed": [],
            "decisions": [{"text": "A rule."}],
            "not_supported": [],
        },
    }
    failed = {"question": "Why?", "report": None, "error": "Gemini is off."}

    text = to_text(STEPS[3], [result, failed])

    assert "- (supported) It is late. [Saved decision 3]" in text
    assert "- IDs: missing PAY-13" in text
    assert "- Suggested decision: A rule." in text
    assert "Failed: Gemini is off." in text
