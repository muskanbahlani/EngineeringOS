from measure import count_scores, load_questions, measure
from test_run_questions import answer

QUESTIONS = load_questions()


def run(text, sources=("documents",), **changes):
    result = answer(text)
    result["report"] |= {
        "plan": {"sources": list(sources)},
        "answer_why_weak": None,
        **changes,
    }
    return result


def test_there_are_40_questions_and_10_are_hidden():
    assert sorted(QUESTIONS) == list(range(1, 41))
    for question in QUESTIONS.values():
        assert "needs" in question
        assert "answer" in question or "exact_ids" in question


def test_recall_and_precision():
    """The example of the blueprint: 4 true ones, 5 reported, 3 of them right."""
    question = {**QUESTIONS[2], "exact_ids": ["PAY-1", "PAY-2", "PAY-3", "PAY-4"]}
    runs = {
        2: [run("PAY-1, PAY-2, PAY-3, PAY-8 and PAY-9."), {**run(""), "report": None}]
    }

    table = measure({2: question}, runs)

    assert table["Recall of the lists"] == "3 of 4 (75%)"
    assert table["Precision of the lists"] == "3 of 5 (60%)"
    assert table["Lists that are exactly right"] == "0 of 1 (0%)"
    assert table["Questions with an answer"] == "1 of 2 (50%)"
    assert table["Right document used as proof"] == "nothing to count"


def test_plans_and_documents():
    good = run("It waits.")
    page = {"evidence_id": "E1", "record_id": "03-ledger-schema-design.pdf, page 3"}
    good["evidence"] = [page]
    runs = {3: [good, run("It waits.", sources=["github"], answer_why_weak="Why?")]}

    table = measure(QUESTIONS, runs)

    assert table["Plans with all sources that are needed"] == "1 of 2 (50%)"
    assert table["Right document used as proof"] == "1 of 2 (50%)"
    assert table["Short answers marked weak"] == "1 of 2 (50%)"


def test_scores_of_a_person():
    full = {"score": "full", "claims": 4, "unsupported": 0}
    wrong = {"score": "wrong", "claims": 1, "unsupported": 1}

    table = count_scores(QUESTIONS, {3: [full], 6: [full, wrong]})

    assert table["Answers: full"] == "2 of 3 (67%)"
    assert table['Right "I do not know"'] == "1 of 2 (50%)"
    assert table["Findings that their proof supports"] == "8 of 9 (89%)"
