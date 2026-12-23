import json

import check_retrieval

DATA = json.loads(check_retrieval.QUESTIONS.read_text(encoding="utf-8"))
RIGHT = {q["question"]: q["found_in"][0] for q in DATA["questions"]}


def right_search(_, text):
    if text not in RIGHT:
        return []
    file, page = RIGHT[text]
    return [
        {"filename": "other.md", "page": None},
        {"filename": file, "page": page},
    ]


def test_all_found(monkeypatch, capsys):
    monkeypatch.setattr(check_retrieval, "search", right_search)

    assert check_retrieval.main() == 0
    output = capsys.readouterr().out
    assert "found at place 2" in output
    assert "(100%)" in output


def test_the_right_file_with_the_wrong_page_is_a_miss(monkeypatch, capsys):
    def wrong_page(_, text):
        return [{**p, "page": 99} for p in right_search(_, text)]

    monkeypatch.setattr(check_retrieval, "search", wrong_page)

    assert check_retrieval.main() == 1
    assert "0 of 16" in capsys.readouterr().out


def test_finding_something_for_a_silly_question_is_wrong(monkeypatch):
    def always(_, text):
        return right_search(_, text) or [{"filename": "other.md", "page": None}]

    monkeypatch.setattr(check_retrieval, "search", always)

    assert check_retrieval.main() == 1
