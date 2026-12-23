from datetime import date

import httpx
import pytest

from app.connectors.jira import fetch_issues
from app.dashboard.facts import count_tasks


@pytest.fixture
def open_dashboard(client, db, make_user, make_project, login):
    user = make_user("a@example.com")
    project = make_project("Payments", user)
    project.jira_project_key, project.github_repo = "PAY", "acme/payments"
    db.commit()
    headers = login(user)

    def _open():
        response = client.get(f"/projects/{project.id}/dashboard", headers=headers)
        assert response.status_code == 200
        return response.json()

    return _open


def test_numbers_match_the_answer_sheet(outside, settings):
    """The expected numbers are copied by hand from evals/answer-sheet.md."""
    facts = count_tasks(fetch_issues("PAY", settings), today=date(2026, 12, 22))

    def keys(*numbers):
        return [f"PAY-{number}" for number in numbers]

    assert facts.done == keys(*range(1, 12))
    assert facts.in_progress == keys(17, 19, 23)
    assert facts.blocked == keys(12, 14, 15, 16, 20)
    assert facts.to_do == keys(13, 18, 21, 22, 24, 25)
    assert facts.waiting == keys(18, 21, 22, 25)
    assert facts.overdue == keys(12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 25)


def test_a_task_is_overdue_only_after_its_due_date(outside, settings):
    issues = fetch_issues("PAY", settings)  # PAY-14 is due on 4 December

    assert "PAY-14" not in count_tasks(issues, date(2026, 12, 4)).overdue
    assert "PAY-14" in count_tasks(issues, date(2026, 12, 5)).overdue


def test_dashboard_shows_all_sources(outside, open_dashboard):
    dashboard = open_dashboard()

    assert len(dashboard["tasks"]["records"]) == 25
    assert dashboard["pull_request_facts"] == {
        "waiting_for_review": ["#4", "#6"],
        "changes_requested": [],
        "approved": [],
        "draft": ["#5", "#7"],
        "no_linked_task": ["#6"],
    }
    assert dashboard["commits"]["records"][0]["title"].startswith("PAY-6 ")


def test_jira_is_off(outside, open_dashboard):
    outside.answers["/_edge/tenant_info"] = httpx.ConnectError("refused")

    dashboard = open_dashboard()

    assert dashboard["tasks"]["state"] == "failed"
    assert "Could not connect to Jira" in dashboard["tasks"]["message"]
    assert dashboard["task_facts"] is None  # unknown, which is not zero
    assert dashboard["pull_request_facts"]["waiting_for_review"] == ["#4", "#6"]


def test_github_key_has_expired(outside, open_dashboard):
    outside.answers["/repos/acme/payments/pulls"] = httpx.Response(401)

    dashboard = open_dashboard()

    assert "expired" in dashboard["pull_requests"]["message"]
    assert dashboard["pull_request_facts"] is None
    assert len(dashboard["task_facts"]["blocked"]) == 5


def test_strange_answer_does_not_break_the_page(outside, open_dashboard):
    outside.answers["/_edge/tenant_info"] = httpx.Response(200, json=["surprise"])

    assert "does not understand" in open_dashboard()["tasks"]["message"]


def test_project_without_sources(outside, client, make_user, make_project, login):
    user = make_user("a@example.com")
    project = make_project("Empty", user)

    response = client.get(f"/projects/{project.id}/dashboard", headers=login(user))

    assert response.json()["tasks"]["state"] == "not_connected"
    assert response.json()["pull_requests"]["state"] == "not_connected"
    assert outside.requests == []


def test_stranger_gets_nothing(outside, client, db, make_user, make_project, login):
    project = make_project("Project B", make_user("b@example.com"))
    project.jira_project_key = "PAY"
    db.commit()

    response = client.get(
        f"/projects/{project.id}/dashboard", headers=login(make_user("a@example.com"))
    )

    assert response.status_code == 404
    assert outside.requests == []
