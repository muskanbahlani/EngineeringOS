"""Tests the one action that changes something: creating a Jira task after approval.

Jira is a pretend one here. It remembers its tasks, so the tests can count them.
"""

import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.actions import service
from app.connectors.jira import to_jira_text, to_plain_text
from app.db.models import ActionRequest, AuditLog, ProjectMember

SEARCH = "/ex/jira/cloud-1/rest/api/3/search/jql"
CREATE = "/ex/jira/cloud-1/rest/api/3/issue"
STEP = {"action": "Name a reviewer for PAY-14.", "evidence_ids": ["E1"]}
DRAFT = {
    "title": "Name a reviewer for the ledger schema",
    "description": "Choose who reviews PAY-14 (E1).\n\nDone when: a person is named.",
}


class FakeJira:
    """Creates tasks like Jira does: it does not notice duplicates."""

    def __init__(self, outside):
        self.outside = outside
        self.tasks = []
        self.lose_answer = None  # an error that comes after the task was created
        self.refuse = None  # an answer instead of creating the task
        self.search_shows_new_tasks = True
        self.usual_search = outside.answers[SEARCH]
        outside.answers[CREATE] = self.create
        outside.answers[SEARCH] = self.search

    def create(self, request):
        if self.refuse:
            return self.refuse
        self.tasks.append(json.loads(request.content)["fields"])
        if self.lose_answer:
            return self.lose_answer
        return httpx.Response(201, json={"key": f"PAY-{25 + len(self.tasks)}"})

    def search(self, request):
        jql = request.url.params["jql"]
        if "labels" not in jql:
            return self.usual_search(request)
        found = [
            {"key": f"PAY-{number}"}
            for number, task in enumerate(self.tasks, start=26)
            if f'"{task["labels"][0]}"' in jql and self.search_shows_new_tasks
        ]
        return httpx.Response(200, json={"issues": found})

    def creations(self):
        return [r for r in self.outside.requests if r.url.path == CREATE]


@pytest.fixture
def jira(outside):
    return FakeJira(outside)


@pytest.fixture
def team(db, client, jira, outside, make_user, make_project, login):
    class Team:
        user = make_user("a@example.com")
        project = make_project("Payments", user)
        headers = login(user)

        def set_role(self, role):
            db.get_one(ProjectMember, (self.project.id, self.user.id)).role = role
            db.commit()

        def send(self, method, path="", **body):
            return client.request(
                method, f"{self.url}{path}", json=body or None, headers=self.headers
            )

        def draft(self, reply=DRAFT):
            outside.ai_says(reply, step="writer")
            chosen = {"investigation_id": self.report_id, "number": 0}
            return self.send("POST", **chosen)

        def approve(self, action, **changes):
            return self.send(
                "POST", f"/{action['id']}/approve", **seen(action, changes)
            )

        def latest(self):
            return self.send("GET").json()[0]

    Team.project.jira_project_key = "PAY"
    db.commit()
    Team.url = f"/projects/{Team.project.id}/actions"
    reports = f"/projects/{Team.project.id}/investigations"
    outside.ai_says(
        {
            "answer": "PAY-14 waits for a reviewer.",
            "findings": [],
            "next_steps": [STEP],
            "not_confirmed": [],
            "decisions": [],
        }
    )
    question = {"question": "Why is it late?"}
    response = client.post(reports, json=question, headers=Team.headers)
    Team.report_id = response.json()["id"]
    return Team()


def seen(action, changes=()):
    names = ("title", "description", "version")
    return {name: action[name] for name in names} | dict(changes)


def events(action):
    return [item["event"] for item in action["history"]]


# The normal way


def test_draft_edit_approve_create(team, jira, outside):
    response = team.draft()
    draft = response.json()
    assert (response.status_code, draft["status"]) == (201, "pending")
    assert draft["title"] == DRAFT["title"]
    assert "(E1)" not in draft["description"]
    assert "Where this comes from:\n- PAY-12: https://" in draft["description"]
    assert jira.creations() == []

    edited = team.send("PUT", f"/{draft['id']}", **seen(draft, {"title": "New title"}))
    assert jira.creations() == []
    final = "First line\nsecond line\n\n<b>Not bold</b> [x](https://bad.example)"
    result = team.approve(edited.json(), description=final).json()

    [task] = jira.tasks
    assert task["summary"] == "New title"
    assert to_plain_text(task["description"]) == final.replace("\n\n", "\n") + "\n"
    assert task["labels"] == [draft["label"]]
    assert task["project"] == {"key": "PAY"}
    assert (result["status"], result["jira_key"]) == ("created", "PAY-26")
    assert result["jira_url"] == "https://example.atlassian.net/browse/PAY-26"
    assert events(result) == ["drafted", "edited", "approved", "created"]
    assert {item["user_email"] for item in result["history"]} == {"a@example.com"}
    assert result["history"][2]["description"] == final
    assert team.latest() == result


def test_only_creating_uses_the_key_that_can_write(team, jira, outside):
    team.approve(team.draft().json())

    [creation] = jira.creations()
    writer_login = httpx.BasicAuth("me@example.com", "secret-writer")._auth_header
    assert creation.headers["authorization"] == writer_login
    others = [r for r in outside.requests if r is not creation]
    assert writer_login not in [r.headers.get("authorization") for r in others]


# Never twice


def test_approve_is_clicked_twice(team, jira):
    draft = team.draft().json()

    first, second = team.approve(draft), team.approve(draft)

    assert (first.status_code, second.status_code) == (200, 409)
    assert len(jira.tasks) == 1


def test_many_clicks_at_the_same_moment(team, jira):
    draft = team.draft().json()

    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda _: team.approve(draft), range(8)))

    assert sorted(a.status_code for a in answers) == [200] + [409] * 7
    assert len(jira.tasks) == 1
    assert events(team.latest()) == ["drafted", "approved", "created"]


def test_a_click_while_jira_is_still_working(team, jira):
    draft = team.draft().json()
    during = []
    usual = jira.create

    def slow(request):
        during.append(team.latest()["status"])
        during.append(team.approve(draft).status_code)
        during.append(team.send("POST", f"/{draft['id']}/cancel").status_code)
        during.append(team.send("POST", f"/{draft['id']}/reopen").status_code)
        return usual(request)

    jira.outside.answers[CREATE] = slow

    assert team.approve(draft).json()["status"] == "created"
    assert during == ["running", 409, 409, 409]
    assert len(jira.tasks) == 1


LOST = [
    httpx.ReadTimeout("slow"),
    httpx.RemoteProtocolError("connection closed"),
    httpx.Response(502),
    httpx.Response(201, text="<html>"),
    httpx.Response(201, json={}),
]


@pytest.mark.parametrize("problem", LOST)
def test_the_answer_is_lost_but_the_task_is_found(team, jira, problem):
    jira.lose_answer = problem

    result = team.approve(team.draft().json()).json()

    assert (result["status"], result["jira_key"]) == ("created", "PAY-26")
    assert "found by its label" in result["history"][-1]["note"]
    assert len(jira.tasks) == 1


def test_the_answer_is_lost_and_the_search_does_not_show_it_yet(team, jira):
    jira.lose_answer = httpx.ReadTimeout("slow")
    jira.search_shows_new_tasks = False
    draft = team.draft().json()

    result = team.approve(draft).json()
    assert result["status"] == "unclear"
    assert team.approve(result).status_code == 409
    address = f"/{draft['id']}"
    assert team.send("POST", f"{address}/cancel").status_code == 409
    assert team.send("POST", f"{address}/check").json()["status"] == "unclear"

    jira.search_shows_new_tasks = True
    # Even "it is not there" looks once more before it believes the lead.
    result = team.send("POST", f"{address}/reopen").json()

    assert (result["status"], result["jira_key"]) == ("created", "PAY-26")
    assert len(jira.tasks) == 1


def test_a_second_try_looks_in_jira_first(team, jira):
    jira.lose_answer = httpx.ReadTimeout("slow")
    jira.search_shows_new_tasks = False
    draft = team.draft().json()
    team.approve(draft)
    reopened = team.send("POST", f"/{draft['id']}/reopen").json()
    assert reopened["status"] == "pending"

    jira.search_shows_new_tasks = True
    result = team.approve(reopened).json()

    assert result["status"] == "created"
    assert len(jira.tasks) == 1


def test_the_request_was_lost_so_a_second_try_creates_it(team, jira):
    jira.refuse = httpx.Response(503)
    draft = team.draft().json()
    assert team.approve(draft).json()["status"] == "unclear"
    assert len(jira.creations()) == 1  # it was not sent again by itself

    jira.refuse = None
    reopened = team.send("POST", f"/{draft['id']}/reopen").json()
    result = team.approve(reopened).json()

    assert result["status"] == "created"
    assert len(jira.tasks) == 1


def test_a_second_try_does_nothing_if_it_cannot_look_first(team, jira, outside):
    jira.refuse = httpx.Response(503)
    draft = team.draft().json()
    team.approve(draft)
    reopened = team.send("POST", f"/{draft['id']}/reopen").json()
    jira.refuse, outside.answers[SEARCH] = None, httpx.Response(401)

    assert team.approve(reopened).json()["status"] == "unclear"
    assert jira.tasks == []
    assert team.send("POST", f"/{draft['id']}/check").status_code == 409


def test_the_app_stops_while_it_creates_the_task(team, jira, db):
    draft = team.draft().json()
    db.get_one(ActionRequest, draft["id"]).status = "running"
    db.commit()

    service.mark_unfinished_as_unclear()

    result = team.latest()
    assert result["status"] == "unclear"
    assert result["history"][-1]["user_email"] is None
    assert team.approve(result).status_code == 409


def test_an_unexpected_error_is_unclear(team, monkeypatch):
    monkeypatch.setattr("app.actions.service.create_issue", lambda *_: 1 / 0)

    assert team.approve(team.draft().json()).json()["status"] == "unclear"


def test_the_same_suggestion_gives_one_draft(team, outside):
    first = team.draft()
    second = team.draft()

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json() == first.json()
    assert len(outside.ai_requests("writer")) == 1

    team.send("POST", f"/{first.json()['id']}/cancel")
    third = team.draft()
    assert third.status_code == 201
    assert third.json()["label"] != first.json()["label"]


# Jira says no, so nothing was created


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (httpx.Response(401), "write:jira-work"),
        (httpx.Response(403), "write:jira-work"),
        (httpx.Response(429), "too many"),
        (httpx.Response(400, json={"errors": {"summary": "Too long"}}), "Too long"),
        (httpx.Response(400, json=["odd"]), "did not accept"),
        (httpx.ConnectError("no internet"), "Could not connect"),
    ],
)
def test_a_clear_refusal_can_be_tried_again(team, jira, answer, message):
    jira.refuse = answer
    draft = team.draft().json()

    result = team.approve(draft).json()

    assert result["status"] == "pending"
    assert message in result["error"]
    assert "secret" not in str(result)
    assert events(result)[-1] == "not_created"
    assert team.approve(draft).status_code == 409  # an old click does nothing

    jira.refuse = None
    assert team.approve(result).json()["status"] == "created"
    assert len(jira.tasks) == 1


def test_without_the_second_key_nothing_is_sent(team, jira, settings, monkeypatch):
    from pydantic import SecretStr

    monkeypatch.setattr(settings, "jira_write_token", SecretStr(""))

    result = team.approve(team.draft().json()).json()

    assert result["status"] == "pending"
    assert "JIRA_WRITE_TOKEN" in result["error"]
    assert jira.creations() == []


# Who may do what


def test_a_viewer_can_only_read(team, jira):
    draft = team.draft().json()
    team.set_role("viewer")

    address = f"/{draft['id']}"
    chosen = {"investigation_id": team.report_id, "number": 0}
    for method, path, body in (
        ("POST", "", chosen),
        ("PUT", address, seen(draft)),
        ("POST", f"{address}/approve", seen(draft)),
        ("POST", f"{address}/check", {}),
        ("POST", f"{address}/reopen", {}),
        ("POST", f"{address}/cancel", {}),
    ):
        assert team.send(method, path, **body).status_code == 403
    assert jira.creations() == []
    assert team.latest() == draft


def test_a_member_can_draft_but_not_approve(team, jira):
    team.set_role("member")
    draft = team.draft().json()
    edited = team.send("PUT", f"/{draft['id']}", **seen(draft))

    assert edited.status_code == 200
    assert team.approve(edited.json()).status_code == 403
    for name in ("check", "reopen"):
        assert team.send("POST", f"/{draft['id']}/{name}").status_code == 403
    assert team.send("POST", f"/{draft['id']}/cancel").json()["status"] == "cancelled"
    assert jira.creations() == []


def test_another_project(team, jira, client, make_user, make_project, login):
    draft = team.draft().json()
    stranger = make_user("b@example.com")
    project = make_project("Project B", stranger)
    headers = login(stranger)

    def post(url, body):
        return client.post(url, json=body, headers=headers).status_code

    assert client.get(team.url, headers=headers).status_code == 404
    assert post(f"{team.url}/{draft['id']}/approve", seen(draft)) == 404
    own = f"/projects/{project.id}/actions"
    assert client.get(own, headers=headers).json() == []
    assert post(f"{own}/{draft['id']}/approve", seen(draft)) == 404
    assert post(f"{own}/{draft['id']}/cancel", None) == 404
    chosen = {"investigation_id": team.report_id, "number": 0}
    assert post(own, chosen) == 409  # this project has no Jira
    assert jira.creations() == []


# The text


def test_the_lead_must_have_seen_the_newest_text(team, jira):
    draft = team.draft().json()
    team.send("PUT", f"/{draft['id']}", **seen(draft, {"title": "Someone changed it"}))

    assert team.approve(draft).status_code == 409
    assert team.send("PUT", f"/{draft['id']}", **seen(draft)).status_code == 409
    assert jira.creations() == []


@pytest.mark.parametrize(
    "bad",
    [
        {"title": " "},
        {"title": "x" * 256},
        {"title": "two\nlines"},
        {"description": ""},
        {"description": "x" * 5001},
        {"description": "bad \x00 text"},
    ],
)
def test_bad_text_is_refused(team, jira, bad):
    assert team.approve(team.draft().json(), **bad).status_code == 422
    assert jira.creations() == []


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(429),
        "not JSON",
        {"title": "Finish PAY-777", "description": "Do it."},
        {"title": "", "description": "Do it."},
    ],
)
def test_without_a_usable_ai_draft_the_suggestion_is_used(team, reply):
    draft = team.draft(reply).json()

    assert draft["title"] == STEP["action"]
    assert draft["description"].startswith(STEP["action"])


def test_a_very_long_draft_is_cut(team):
    draft = team.draft({"title": "word " * 100, "description": "word " * 2000}).json()

    assert len(draft["title"]) <= 255 and len(draft["description"]) <= 5000
    assert "Where this comes from" in draft["description"]


@pytest.mark.parametrize("number", [-1, 1])
def test_a_suggestion_that_does_not_exist(team, number):
    chosen = {"investigation_id": team.report_id, "number": number}

    assert team.send("POST", **chosen).status_code == 404


def test_daily_limit(team, settings, monkeypatch):
    monkeypatch.setattr(settings, "daily_questions", 0)

    assert team.draft().status_code == 429


def test_the_shape_of_the_text_for_jira():
    def line(words):
        return {"type": "text", "text": words}

    assert to_jira_text("a\r\nb\n \n\nc")["content"] == [
        {"type": "paragraph", "content": [line("a"), {"type": "hardBreak"}, line("b")]},
        {"type": "paragraph", "content": [line("c")]},
    ]


# The audit log


@pytest.mark.parametrize(
    "command", ["UPDATE audit_logs SET note = 'x'", "DELETE FROM audit_logs"]
)
def test_the_history_cannot_be_changed(team, db, command):
    team.draft()

    with pytest.raises(DBAPIError, match="can only grow"):
        db.execute(text(command))
    db.rollback()
    assert len(db.scalars(select(AuditLog)).all()) == 1


def test_the_history_stays_when_the_project_is_deleted(team, db):
    team.draft()
    db.delete(team.project)
    db.commit()

    assert db.scalars(select(ActionRequest)).all() == []
    [row] = db.scalars(select(AuditLog)).all()
    assert (row.user_email, row.title) == ("a@example.com", DRAFT["title"])
