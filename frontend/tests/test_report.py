"""Runs the page for AI reports with made-up data from a pretend backend."""

import copy
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")
PROJECT = {
    "id": 1,
    "name": "Payment Platform V2",
    "jira_project_key": "PAY",
    "github_repo": "acme/payments",
    "role": "lead",
}
EVIDENCE = {
    "evidence_id": "E1",
    "source": "jira",
    "record_type": "issue",
    "record_id": "PAY-14",
    "title": "Approve ledger schema",
    "content": "Status: Blocked",
    "url": "https://example.atlassian.net/browse/PAY-14",
    "source_updated_at": "2026-12-22T10:30:00Z",
}
REPORT = {
    "id": 7,
    "question": "Why is it late?",
    "status": "done",
    "step": "verifier",
    "created_at": "2026-12-22T16:00:00+05:30",
    "error": None,
    "model": "test-model",
    "ai_calls": 1,
    "tokens_in": 1000,
    "tokens_out": 250,
    "seconds": 6.4,
    "evidence": [EVIDENCE],
    "report": {
        "answer": "The schema is not approved. ![x](https://bad.example/x.png)",
        "answer_why_weak": None,
        "findings": [
            {
                "claim": "PAY-14 is blocked.",
                "kind": "fact",
                "evidence_ids": ["E1"],
                "check": "supported",
                "why_weak": None,
            }
        ],
        "next_steps": [],
        "not_confirmed": ["The new launch date."],
        "missing": [],
        "removed": [],
        "plan": {
            "sources": ["documents"],
            "search_phrases": ["rollback plan"],
            "points": ["Who must act?"],
        },
        "second_check": "done",
        "not_supported": [{"claim": "Ana is late.", "reason": "Nobody says so."}],
        "rewritten": True,
    },
}


@pytest.fixture
def backend(monkeypatch):
    class Backend:
        def __init__(self):
            self.reports = {}
            self.new_report = copy.deepcopy(REPORT)
            self.post_status = 202
            self.questions = []

        def request(self, method, url, **kwargs):
            path = httpx.URL(url).path
            if path == "/projects":
                answer = httpx.Response(200, json=[PROJECT])
            elif method == "POST":
                self.questions.append(kwargs["json"]["question"])
                answer = httpx.Response(self.post_status, json={"detail": "Too many"})
                if self.post_status == 202:
                    self.reports[self.new_report["id"]] = self.new_report
                    answer = httpx.Response(202, json=self.new_report)
            elif path == "/projects/1/investigations":
                answer = httpx.Response(200, json=list(self.reports.values()))
            else:
                report = self.reports[int(path.rpartition("/")[2])]
                answer = httpx.Response(200, json=report)
            answer.request = httpx.Request(method, url)
            return answer

    fake = Backend()
    monkeypatch.setattr(httpx, "request", fake.request)
    return fake


def open_ask_page():
    page = AppTest.from_file(APP)
    page.session_state.token = "token-1"
    page.session_state.email = "lead@example.com"
    page.run()
    click(page, "Ask the AI")
    return page


def click(page, label):
    next(button for button in page.button if button.label == label).click()
    page.run()
    assert not page.exception


def texts(page):
    return [text.value for text in page.text]


def test_ask_and_read_the_report(backend):
    page = open_ask_page()
    click(page, "Ask")

    assert backend.questions == ["Why is this project delayed?"]
    assert "PAY-14 is blocked." in texts(page)
    assert "• The new launch date." in texts(page)
    # The AI cannot add a picture: its words are shown as plain text only.
    assert REPORT["report"]["answer"] in texts(page)
    assert not any("bad.example" in markdown.value for markdown in page.markdown)
    [table] = page.dataframe
    assert list(table.value["Record"]) == ["PAY-14"]
    assert any("1,000 in, 250 out" in caption.value for caption in page.caption)


def test_partial_report_says_what_is_missing(backend):
    backend.new_report["status"] = "partial"
    backend.new_report["report"]["missing"] = ["Jira task data is missing."]
    page = open_ask_page()
    click(page, "Ask")

    assert "not complete" in page.warning[0].value
    assert "• Jira task data is missing." in texts(page)


def test_page_waits_for_the_report(backend):
    backend.new_report.update(status="running", step="verifier", report=None)
    page = open_ask_page()
    click(page, "Ask")
    assert "Step 4 of 4" in page.info[0].value

    backend.reports[7] = REPORT
    page.run()
    assert "PAY-14 is blocked." in texts(page)


def test_failed_report_can_be_tried_again(backend):
    backend.new_report.update(status="failed", report=None, error="Gemini is off.")
    page = open_ask_page()
    click(page, "Ask")
    assert "Gemini is off." in texts(page)

    backend.new_report = REPORT
    click(page, "Try again")

    assert backend.questions[1] == "Why is it late?"
    assert "PAY-14 is blocked." in texts(page)


def test_open_an_old_report(backend):
    backend.reports[7] = REPORT
    page = open_ask_page()
    assert "PAY-14 is blocked." not in texts(page)

    page.selectbox[0].select(7).run()

    assert not page.exception
    assert "PAY-14 is blocked." in texts(page)


@pytest.mark.parametrize(("status", "message"), [(429, "Too many"), (422, "3 to 500")])
def test_refused_question(backend, status, message):
    backend.post_status = status
    page = open_ask_page()
    click(page, "Ask")

    assert message in page.error[0].value


def test_go_to_the_dashboard_and_back(backend):
    page = open_ask_page()
    click(page, "All projects")

    assert page.title[0].value == "Your projects"


def test_a_document_shows_the_part_that_was_read(backend):
    passage = {
        "evidence_id": "E2",
        "source": "document",
        "record_type": "passage",
        "record_id": "design.pdf, page 3",
        "title": "Ledger Schema Design | 20 November 2026",
        "content": "The Data Lead must approve.",
        "url": None,
        "source_updated_at": None,
    }
    backend.new_report["evidence"].append(passage)
    # Two findings with the same proof: both must show it.
    claim = {
        "claim": "Approval is needed.",
        "kind": "fact",
        "evidence_ids": ["E2"],
        "check": "weak",
        "why_weak": "It does not name a person.",
    }
    backend.new_report["report"]["findings"] += [claim, claim]
    page = open_ask_page()
    click(page, "Ask")

    assert texts(page).count("The Data Lead must approve.") == 2
    assert texts(page).count("The check says: It does not name a person.") == 2
    assert "Ledger Schema Design | 20 November 2026" in texts(page)
    assert list(page.dataframe[0].value["Record"])[1] == "design.pdf, page 3"


def test_how_the_report_was_made(backend):
    page = open_ask_page()
    click(page, "Ask")

    shown = "\n".join(texts(page))
    assert "It planned to read: Jira, your documents." in shown
    assert "• rollback plan" in shown
    assert "• Who must act?" in shown
    assert "it wrote the report again" in shown
    assert "Ana is late.\n   Why: Nobody says so." in shown
    assert any("Proof checked" in badge.value for badge in page.markdown)


def test_weak_short_answer(backend):
    backend.new_report["report"]["answer_why_weak"] = "No source names a cause."
    page = open_ask_page()
    click(page, "Ask")

    assert "The check says: No source names a cause." in texts(page)


def test_report_without_a_second_check(backend):
    backend.new_report["report"]["second_check"] = "failed"
    backend.new_report["report"]["findings"][0]["check"] = "not_checked"
    page = open_ask_page()
    click(page, "Ask")

    assert "too busy to check" in page.info[0].value
    assert any("Proof not checked" in badge.value for badge in page.markdown)


def test_report_from_before_phase_5(backend):
    report = backend.new_report["report"]
    report.update(plan=None, second_check="off", not_supported=[], rewritten=False)
    report["findings"][0]["check"] = "not_checked"
    page = open_ask_page()
    click(page, "Ask")

    assert "PAY-14 is blocked." in texts(page)
    assert not any("not checked" in badge.value for badge in page.markdown)
    assert not any("How the AI" in expander.label for expander in page.expander)
    assert any("Jira, GitHub, your documents" in c.value for c in page.caption)


def test_page_names_only_the_sources_of_the_plan(backend):
    backend.new_report["report"]["plan"]["sources"] = []
    backend.new_report["report"]["removed"] = ["PAY-999 is late."]
    page = open_ask_page()
    click(page, "Ask")

    captions = [caption.value for caption in page.caption]
    assert any(text.endswith("It planned to read Jira.") for text in captions)
    assert any("Left out: 1 sentence(s)" in text for text in captions)
