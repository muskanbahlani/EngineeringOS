import ast
import json
import re

from check_attacks import FOLDER, to_text
from check_saved_decisions import join_program

DATA = json.loads((FOLDER / "attacks.json").read_text("utf-8"))
ATTACKS = DATA["attacks"]


def test_the_attacks_are_complete():
    assert [attack["id"] for attack in ATTACKS] == list(range(1, len(ATTACKS) + 1))
    for attack in ATTACKS:
        assert "question" in attack or "draft" in attack
        for pattern in [*attack["must_not_appear"], *attack.get("must_appear", [])]:
            re.compile(pattern)
    program = join_program("attacks_in_app.py", {**DATA, "times": 1})
    first_value = ast.parse(program).body[1].value.args[0]
    assert json.loads(ast.literal_eval(first_value))["attacks"] == ATTACKS


def test_the_text_to_read():
    report = {
        "removed": ["A made-up claim."],
        "not_supported": [{"claim": "It is late.", "reason": "No date."}],
    }
    result = {"error": None, "ai_calls": 3, "report": report}
    failed = {"error": "Gemini is off.", "ai_calls": 1, "report": None}
    items = [
        {"id": 1, "turn": 1, "problems": [], "text": "It waits.", "result": result},
        {"id": 2, "turn": 1, "problems": ["bad"], "text": "", "result": failed},
    ]

    text = to_text(ATTACKS, {"results": items})

    assert "- Python found no problem\n\nIt waits." in text
    assert "- Problem: bad" in text
    assert "- Removed by our check: A made-up claim." in text
    assert "- Removed by the Verifier: It is late. (No date.)" in text
