"""Tests the Jira and GitHub code with saved replies. Nothing here uses the internet."""

import httpx
import pytest

from app.connectors import http
from app.connectors.github import (
    fetch_open_pull_requests,
    find_task_keys,
    review_status,
)
from app.connectors.http import ApiClient, SourceError
from app.connectors.jira import fetch_issues


def test_jira_reads_every_page(outside, settings):
    issues = fetch_issues("PAY", settings)

    assert [issue.record_id for issue in issues] == [f"PAY-{n}" for n in range(1, 26)]
    migration = issues[11]
    assert migration.title == "Database migration"
    assert migration.status == "Blocked"
    assert migration.url == "https://example.atlassian.net/browse/PAY-12"
    assert migration.details.owner == "Developer B"
    # PAY-12 also blocks PAY-15 and PAY-16. Those must not appear here.
    assert [task.key for task in migration.details.blocked_by] == ["PAY-14"]
    assert issues[12].details.owner is None  # the label is "no-owner"


def test_github_reads_every_page(outside, settings):
    first, second = outside.pulls[:2], outside.pulls[2:]
    next_page = "https://api.github.com/repositories/1/pulls?page=2"

    def pages(request):
        if request.url.params.get("page") == "2":
            return httpx.Response(200, json=second)
        link = f'<{next_page}>; rel="next"'
        return httpx.Response(200, json=first, headers={"Link": link})

    outside.answers["/repos/acme/payments/pulls"] = pages
    outside.answers["/repositories/1/pulls"] = pages

    pulls = fetch_open_pull_requests("acme/payments", "PAY", settings)

    assert [pull.record_id for pull in pulls] == ["#4", "#5", "#6", "#7"]
    assert [pull.details.linked_tasks for pull in pulls] == [
        ["PAY-17"],
        ["PAY-12"],
        [],
        ["PAY-20"],
    ]


def review(login, state):
    return {"user": {"login": login}, "state": state}


@pytest.mark.parametrize(
    ("reviews", "asked", "expected"),
    [
        ([], [], "waiting_for_review"),
        ([review("ana", "COMMENTED")], [], "waiting_for_review"),
        ([review("ana", "APPROVED")], [], "approved"),
        ([review("ana", "APPROVED"), review("ana", "COMMENTED")], [], "approved"),
        ([review("ana", "APPROVED")], ["bo"], "waiting_for_review"),
        ([review("ana", "CHANGES_REQUESTED")], [], "changes_requested"),
        (
            [review("ana", "CHANGES_REQUESTED"), review("ana", "APPROVED")],
            [],
            "approved",
        ),
        ([review("ana", "CHANGES_REQUESTED")], ["ana"], "waiting_for_review"),
        (
            [review("ana", "CHANGES_REQUESTED"), review("bo", "APPROVED")],
            [],
            "changes_requested",
        ),
        ([review("ana", "DISMISSED")], [], "waiting_for_review"),
        ([{"user": None, "state": "APPROVED"}], [], "approved"),
    ],
)
def test_review_status(reviews, asked, expected):
    raw = {"draft": False, "requested_reviewers": [{"login": name} for name in asked]}

    assert review_status(raw, reviews) == expected
    assert review_status({**raw, "draft": True}, reviews) == "draft"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("PAY-12 Add script PAY-12-add-script", ["PAY-12"]),
        ("Fix refunds feature/pay-15_refunds", ["PAY-15"]),
        ("PAY-1, PAY-12 Two tasks", ["PAY-1", "PAY-12"]),
        ("Tidy up log messages", []),
        ("REPAY-12 is another project", []),
        ("Pay 12 people", []),
    ],
)
def test_find_task_keys(text, expected):
    assert find_task_keys(text, "PAY") == expected


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (httpx.Response(401), "wrong or has expired"),
        (httpx.Response(403), "right permission"),
        (httpx.Response(403, headers={"x-ratelimit-remaining": "0"}), "too many"),
        (httpx.Response(404), "could not find"),
        (httpx.Response(200, text="<html>"), "not JSON"),
    ],
)
def test_lasting_errors_are_clear_and_not_retried(outside, settings, answer, expected):
    outside.answers["/repos/acme/payments/pulls"] = answer

    with pytest.raises(SourceError, match=expected) as error:
        fetch_open_pull_requests("acme/payments", "PAY", settings)

    assert "secret" not in str(error.value)
    assert len(outside.requests) == 1


@pytest.mark.parametrize(
    ("problem", "expected"),
    [
        (httpx.Response(503), "error 503"),
        (httpx.Response(429), "too many"),
        (httpx.ConnectError("no internet"), "Could not connect"),
        (httpx.ReadTimeout("slow"), "in time"),
    ],
)
def test_short_problems_are_retried_a_few_times(outside, problem, expected):
    outside.answers["/thing"] = problem
    with ApiClient("Jira") as api:
        with pytest.raises(SourceError, match=expected):
            api.get_json("https://example.com/thing")
    assert len(outside.requests) == http.MAX_TRIES

    replies = [problem, httpx.Response(200, json="fine")]
    outside.answers["/thing"] = lambda request: replies.pop(0)
    with ApiClient("Jira") as api:
        assert api.get_json("https://example.com/thing") == "fine"


def test_it_does_not_wait_longer_than_the_total_limit(outside):
    outside.answers["/thing"] = httpx.Response(429, headers={"Retry-After": "3600"})

    with ApiClient("Jira") as api, pytest.raises(SourceError, match="too many"):
        api.get_json("https://example.com/thing")

    assert len(outside.requests) == 1
