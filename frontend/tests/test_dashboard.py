"""Runs the dashboard page with made-up data from a pretend backend."""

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
    "slack_channel_id": None,
    "role": "lead",
}


def task(number, status, blocked_by=(), due=None):
    return {
        "record_id": f"PAY-{number}",
        "title": f"Task {number}",
        "status": status,
        "url": f"https://example.atlassian.net/browse/PAY-{number}",
        "details": {"owner": None, "due_date": due, "blocked_by": list(blocked_by)},
    }


BLOCKERS = [
    {"key": "PAY-1", "title": "Task 1", "status": "Done", "done": True},
    {"key": "PAY-3", "title": "Task 3", "status": "To Do", "done": False},
]
DATA = {
    "today": "2026-12-22",
    "fetched_at": "2026-12-22T10:30:00+05:30",
    "tasks": {
        "state": "ok",
        "message": None,
        "records": [
            task(1, "Done"),
            task(2, "Blocked", BLOCKERS, due="2026-12-20"),
            task(3, "To Do", due="2026-12-12"),
        ],
    },
    "task_facts": {
        "done": ["PAY-1"],
        "in_progress": [],
        "blocked": ["PAY-2"],
        "to_do": ["PAY-3"],
        "waiting": [],
        "overdue": ["PAY-2", "PAY-3"],
    },
    "pull_requests": {
        "state": "ok",
        "message": None,
        "records": [
            {
                "title": "Tidy up",
                "status": "waiting_for_review",
                "url": "https://github.com/acme/payments/pull/6",
                "details": {"linked_tasks": [], "created_at": "2026-12-20T10:00:00Z"},
            }
        ],
    },
    "pull_request_facts": {
        "waiting_for_review": ["#6"],
        "changes_requested": [],
        "approved": [],
        "draft": [],
        "no_linked_task": ["#6"],
    },
    "commits": {"state": "ok", "message": None, "records": []},
}


@pytest.fixture
def backend(monkeypatch):
    class Backend:
        data = copy.deepcopy(DATA)
        status = 200
        dashboard_calls = 0

        def request(self, method, url, **kwargs):
            answer = httpx.Response(200, json=[PROJECT])
            if url.endswith("/projects/1/dashboard"):
                self.dashboard_calls += 1
                answer = httpx.Response(self.status, json=self.data)
            answer.request = httpx.Request(method, url)
            return answer

    fake = Backend()
    monkeypatch.setattr(httpx, "request", fake.request)
    return fake


def open_dashboard():
    page = AppTest.from_file(APP)
    page.session_state.token = "token-1"
    page.session_state.email = "lead@example.com"
    page.run()
    click(page, "Open dashboard")
    return page


def click(page, label):
    next(button for button in page.button if button.label == label).click()
    page.run()
    assert not page.exception


def numbers(page):
    return {metric.label: metric.value for metric in page.metric}


def test_dashboard_shows_numbers_and_tables(backend):
    page = open_dashboard()

    assert numbers(page)["Blocked"] == "1"
    assert numbers(page)["Overdue"] == "2"
    assert numbers(page)["PRs waiting for review"] == "1"
    blocked, overdue, _all_tasks, pulls = [table.value for table in page.dataframe]
    # The finished blocker, PAY-1, is not shown.
    assert list(blocked["Waiting for"]) == ["PAY-3 Task 3"]
    assert list(overdue["Days late"]) == [10, 2]  # the latest task comes first
    assert list(pulls["Task"]) == ["No linked task"]


def test_jira_is_off_but_the_page_works(backend):
    message = "Could not connect to Jira. Try again later."
    backend.data["tasks"] = {"state": "failed", "message": message, "records": []}
    backend.data["task_facts"] = None

    page = open_dashboard()

    assert page.warning[0].value == f"Task data is missing. {message}"
    assert numbers(page)["Blocked"] == "–"
    assert numbers(page)["PRs waiting for review"] == "1"


def test_only_refresh_reads_again(backend):
    page = open_dashboard()
    page.run()
    assert backend.dashboard_calls == 1

    click(page, "Refresh")
    assert backend.dashboard_calls == 2

    click(page, "All projects")
    assert page.title[0].value == "Your projects"


def test_user_was_removed_from_the_project(backend):
    backend.status = 404

    page = open_dashboard()

    assert "cannot open this project" in page.error[0].value
    assert not page.metric


def test_login_ends_while_the_dashboard_is_open(backend):
    backend.status = 401

    page = open_dashboard()

    assert page.title[0].value == "EngineeringOS"
    assert "login has ended" in page.info[0].value
