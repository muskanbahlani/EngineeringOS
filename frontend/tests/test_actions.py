"""Runs the page for drafts of Jira tasks with a pretend backend."""

from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest
from test_report import REPORT

APP = str(Path(__file__).parent.parent / "app.py")
APPROVE = "Approve and create in Jira"
EVENT = {
    "event": "drafted",
    "user_email": "lead@example.com",
    "title": "Old title",
    "description": "Old text",
    "jira_key": None,
    "note": None,
    "created_at": "2026-12-29T16:00:00+05:30",
}
ACTION = {
    "id": 5,
    "title": "Name a reviewer",
    "description": "Choose one. ![x](https://bad.example/x.png)",
    "status": "pending",
    "version": 3,
    "label": "eos-1234",
    "error": None,
    "jira_key": None,
    "jira_url": None,
    "created_at": "2026-12-29T16:00:00+05:30",
    "history": [EVENT],
}


@pytest.fixture
def backend(monkeypatch):
    class Backend:
        role = "lead"
        answer = (200, {})

        def __init__(self):
            self.actions = [dict(ACTION)]
            self.sent = []

        def request(self, method, url, **kwargs):
            path = httpx.URL(url).path
            if path == "/projects":
                project = {
                    "id": 1,
                    "name": "Payments",
                    "jira_project_key": "PAY",
                    "github_repo": None,
                    "slack_channel_id": None,
                    "role": self.role,
                }
                answer = httpx.Response(200, json=[project])
            elif method != "GET":
                self.sent.append((method, path, kwargs["json"]))
                answer = httpx.Response(self.answer[0], json=self.answer[1])
            elif path.endswith("/actions"):
                answer = httpx.Response(200, json=self.actions)
            elif path.endswith("/decisions"):
                answer = httpx.Response(200, json=[])
            else:
                step = {"action": "Name a reviewer", "evidence_ids": ["E1"]}
                report = {**REPORT["report"], "next_steps": [step]}
                data = {**REPORT, "report": report}
                answer = httpx.Response(
                    200, json=[data] if path.endswith("investigations") else data
                )
            answer.request = httpx.Request(method, url)
            return answer

    fake = Backend()
    monkeypatch.setattr(httpx, "request", fake.request)
    return fake


def open_page(name="Jira drafts"):
    page = AppTest.from_file(APP, default_timeout=10)
    page.session_state.token = "token-1"
    page.session_state.email = "lead@example.com"
    if name == "Ask the AI":
        page.session_state.report_id = 7
    page.run()
    return click(page, name)


def click(page, label):
    next(button for button in page.button if button.label == label).click()
    page.run()
    assert not page.exception
    return page


def labels(page):
    return {button.label for button in page.button}


def texts(page):
    return [text.value for text in page.text]


def test_approve_sends_exactly_the_text_on_the_screen(backend):
    page = open_page()
    assert page.text_input[0].value == ACTION["title"]
    page.text_input[0].input("Better title")
    click(page, APPROVE)

    text = {
        "title": "Better title",
        "description": ACTION["description"],
        "version": 3,
    }
    assert backend.sent == [("POST", "/projects/1/actions/5/approve", text)]


@pytest.mark.parametrize(
    ("button", "method", "end"),
    [("Save changes", "PUT", "/5"), ("Cancel this draft", "POST", "/5/cancel")],
)
def test_the_other_buttons(backend, button, method, end):
    click(open_page(), button)

    [(used, path, _)] = backend.sent
    assert (used, path) == (method, f"/projects/1/actions{end}")


@pytest.mark.parametrize(
    ("status", "message"), [(409, "Look at it again"), (422, "title")]
)
def test_a_refusal_is_shown(backend, status, message):
    backend.answer = (status, {"detail": "Look at it again."})

    page = click(open_page(), APPROVE)

    assert any(message in text for text in texts(page))
    assert len(page.error) == 1


@pytest.mark.parametrize("status", ["running", "created"])
def test_the_second_click_of_a_double_click_shows_no_error(backend, status):
    page = open_page()
    backend.answer = (409, {"detail": "Look at it again."})
    backend.actions[0] |= {"status": status, "jira_key": "PAY-26", "jira_url": "x"}

    click(page, APPROVE)

    assert not page.error
    assert "Look at it again." not in texts(page)


def test_the_dashboard_is_read_again_after_a_change(backend):
    page = open_page()
    page.session_state.dashboard = {"old": True}

    click(page, APPROVE)

    assert "dashboard" not in page.session_state


def test_a_member_cannot_approve(backend):
    backend.role = "member"

    assert APPROVE not in labels(open_page())
    assert "Save changes" in labels(open_page())


def test_a_viewer_can_only_read(backend):
    backend.role = "viewer"
    page = open_page()

    assert ACTION["description"] in texts(page)
    assert not any("bad.example" in markdown.value for markdown in page.markdown)
    assert not {APPROVE, "Save changes", "Cancel this draft"} & labels(page)
    assert "Draft a Jira task" not in labels(open_page("Ask the AI"))


def test_a_created_task(backend):
    url = "https://example.atlassian.net/browse/PAY-26"
    created = {**EVENT, "event": "created", "jira_key": "PAY-26", "note": "A note"}
    backend.actions[0] |= {
        "status": "created",
        "jira_key": "PAY-26",
        "jira_url": url,
        "history": [EVENT, created],
    }
    page = open_page()

    assert APPROVE not in labels(page)
    [link] = page.get("link_button")
    assert (link.proto.label, link.proto.url) == ("Open PAY-26", url)
    assert "29 Dec 2026, 16:00: lead@example.com asked the AI for this draft" in texts(
        page
    )
    assert "29 Dec 2026, 16:00: The task was created in Jira as PAY-26" in texts(page)


def test_a_failed_try_can_be_repeated(backend):
    backend.actions[0]["error"] = "Jira refused the key."
    page = open_page()

    assert "Nothing was created" in page.warning[0].value
    assert "Jira refused the key." in texts(page)
    assert APPROVE in labels(page)


def test_when_it_is_not_clear_if_the_task_exists(backend):
    backend.actions[0] |= {"status": "unclear", "error": "No answer."}
    page = open_page()
    assert APPROVE not in labels(page)
    assert any("eos-1234" in text for text in texts(page))

    click(page, "Look in Jira for me")
    click(page, "It is not in Jira, go back to the draft")
    ends = [path.rpartition("/")[2] for _, path, _ in backend.sent]
    assert ends == ["check", "reopen"]

    backend.role = "member"
    assert "Look in Jira for me" not in labels(open_page())


def test_draft_from_a_report(backend):
    other = {**ACTION, "id": 6, "title": "Another draft"}
    backend.actions.insert(0, other)
    backend.answer = (201, ACTION)
    page = click(open_page("Ask the AI"), "Draft a Jira task")

    chosen = {"investigation_id": 7, "number": 0}
    assert backend.sent == [("POST", "/projects/1/actions", chosen)]
    assert page.title[0].value == "Jira drafts"
    # Only the new draft is there, so nobody approves another one by mistake.
    assert [box.value for box in page.text_input] == [ACTION["title"]]

    click(page, "Show all drafts")
    assert len(page.text_input) == 2


def test_a_draft_that_is_refused(backend):
    backend.answer = (429, {"detail": "Too many drafts."})

    page = click(open_page("Ask the AI"), "Draft a Jira task")

    assert "Too many drafts." in page.error[0].value


def test_no_drafts(backend):
    backend.actions = []

    assert "no drafts" in open_page().info[0].value
