"""Runs the page for saved decisions with a pretend backend."""

import sys
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).parent.parent))
from memory import find_similar

APP = str(Path(__file__).parent.parent / "app.py")
DECISION = {
    "id": 5,
    "text": "The Data Lead approves. ![x](https://bad.example/x.png)",
    "source": "notes.md (4 December 2026)",
    "approved_by": "lead@example.com",
    "created_at": "2026-12-29T16:00:00+05:30",
}


@pytest.fixture
def backend(monkeypatch):
    class Backend:
        role = "lead"
        post_status = 201

        def __init__(self):
            self.decisions = [dict(DECISION)]
            self.added = []

        def request(self, method, url, **kwargs):
            path = httpx.URL(url).path
            answer = httpx.Response(200, json=self.decisions)
            if path == "/projects":
                project = {
                    "id": 1,
                    "name": "Payments",
                    "jira_project_key": None,
                    "github_repo": None,
                    "slack_channel_id": None,
                    "role": self.role,
                }
                answer = httpx.Response(200, json=[project])
            elif method == "POST":
                self.added.append(kwargs["json"])
                body = {"detail": "This decision is already saved."}
                answer = httpx.Response(self.post_status, json=body)
            elif method == "DELETE":
                number = int(path.rpartition("/")[2])
                self.decisions = [d for d in self.decisions if d["id"] != number]
                answer = httpx.Response(204)
            answer.request = httpx.Request(method, url)
            return answer

    fake = Backend()
    monkeypatch.setattr(httpx, "request", fake.request)
    return fake


def open_page():
    page = AppTest.from_file(APP)
    page.session_state.token = "token-1"
    page.session_state.email = "lead@example.com"
    page.run()
    return click(page, "Saved decisions")


def click(page, label):
    next(button for button in page.button if button.label == label).click()
    page.run()
    assert not page.exception
    return page


def texts(page):
    return [text.value for text in page.text]


def test_list_and_delete(backend):
    page = open_page()
    assert DECISION["text"] in texts(page)
    assert not any("bad.example" in markdown.value for markdown in page.markdown)
    assert "Approved by lead@example.com on 29 Dec 2026 at 16:00" in texts(page)

    click(page, "Yes, delete it")

    assert backend.decisions == []
    assert "no saved decisions" in page.info[0].value


def test_add_a_decision(backend):
    page = open_page()
    page.text_area[0].input("We use UPI.")
    page.text_input[0].input("Call, 20 December")
    click(page, "Save decision")

    assert backend.added == [{"text": "We use UPI.", "source": "Call, 20 December"}]
    assert "Saved" in page.success[0].value


@pytest.mark.parametrize(("status", "message"), [(409, "already"), (422, "both")])
def test_refused_decision(backend, status, message):
    backend.post_status = status

    assert message in click(open_page(), "Save decision").error[0].value


def test_a_member_can_only_read(backend):
    backend.role = "member"
    page = open_page()

    assert DECISION["text"] in texts(page)
    labels = {button.label for button in page.button}
    assert not {"Save decision", "Yes, delete it"} & labels


RULE = (
    "The Data Lead must approve the ledger schema before the migration runs, and only "
    "when a written rollback plan exists."
)
# Suggestions of the real AI on 29 December 2026.
SAME_AS_RULE = [
    (
        "Written on 27 November 2026, the Data Lead must approve the ledger schema before "
        "the migration."
    ),
    (
        "The Data Lead can approve the ledger schema only when a written rollback plan "
        "exists (written on 20 November 2026)."
    ),
    (
        "The Data Lead, not the Tech Lead, must approve the ledger schema before the "
        "migration (written on 27 November 2026)."
    ),
    (
        "On 27 November 2026, 05-database-migration-plan-v2.pdf, page 1 stated that the "
        "Data Lead, not the Tech Lead, must approve the ledger schema before the migration."
    ),
    (
        "The Data Lead must approve this schema before the migration runs in staging or "
        "production (20 November 2026)."
    ),
    (
        "A written rollback plan is required for the migration (written on 27 November "
        "2026)."
    ),
]
OTHERS = [
    "We chose ExamplePay on 19 November 2026.",
    (
        "Every pull request needs one approval from a person who did not write it, and the "
        "author asks for a reviewer by name (written on 12 November 2026)."
    ),
    (
        "The Tech Lead wrote on 12 November 2026 that release requires all automatic tests "
        "to pass, the end-to-end test to pass, the reconciliation report to work in "
        "staging, and the Tech Lead to give final approval."
    ),
]


@pytest.mark.parametrize("text", SAME_AS_RULE)
def test_the_same_decision_in_other_words_is_found(text):
    assert find_similar(text, [*OTHERS, RULE]) == RULE


@pytest.mark.parametrize("text", OTHERS)
def test_another_decision_is_not_similar(text):
    assert find_similar(text, [RULE, *(t for t in OTHERS if t != text)]) is None
