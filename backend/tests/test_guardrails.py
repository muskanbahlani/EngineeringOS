"""Attacks the app: secrets in the data, false links, too many questions, and users who
try every address of a project that is not theirs."""

import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from conftest import AI_PATH, checks, read_part

from app.actions.writer import write_draft
from app.config import settings as app_settings
from app.db.models import ActionRequest, Investigation, Project
from app.investigations.evidence import Evidence
from app.investigations.guard import has_link, hide_private, remove_links
from app.investigations.limits import MAX_UNFINISHED
from app.investigations.prompts import NextStep
from app.investigations.workflow import MAX_AI_CALLS, investigate
from app.main import app

QUESTION = "Why is Payments delayed?"
GITHUB_KEY = "ghp_" + "a1" * 18
REPLY = {
    "answer": "PAY-14 waits.",
    "findings": [{"claim": "PAY-14 waits.", "kind": "fact", "evidence_ids": ["E1"]}],
    "next_steps": [{"action": "Give PAY-13 an owner.", "evidence_ids": ["E2"]}],
    "not_confirmed": [],
    "decisions": [],
}


@pytest.fixture
def project(db):
    project = Project(name="P", jira_project_key="PAY", github_repo="acme/payments")
    db.add(project)
    db.commit()
    return project


@pytest.fixture
def run(project, outside, settings):
    def _run(question=QUESTION, reply=REPLY):
        outside.ai_says(reply)
        return investigate(project, question, settings).report

    return _run


@pytest.fixture
def team(make_user, make_project, login):
    class Team:
        user = make_user("a@example.com")
        project = make_project("Payments", user)
        headers = login(user)

    Team.url = f"/projects/{Team.project.id}/investigations"
    return Team


# Secrets


@pytest.mark.parametrize(
    "secret",
    [
        "glpat-" + "a1" * 10,
        "GOCSPX-" + "a1" * 14,
        "whsec_" + "a1" * 16,
        "sk_live_" + "a1" * 12,
        "https://hooks.slack.com/services/T0/B0/abc",
        "eyJhbGciOiJI.eyJzdWIiOiIx.c2lnbmF0dXJl",
    ],
)
def test_more_kinds_of_keys_are_hidden(secret):
    shown = hide_private(f"Use {secret} now")

    assert secret not in shown
    assert "[key hidden]" in shown
    assert shown.startswith("Use ") and shown.endswith(" now")


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Password: hunter22, please", "Password: [key hidden], please"),
        ("the password is hunter22.", "the password is [key hidden]"),
        ('{"api_key": "abc123def"}', '{"api_key": "[key hidden]"}'),
        ("postgresql://me:pa55word@db/x", "postgresql://me:[key hidden]@db/x"),
        ("GITHUB_\u200bTOKEN=" + GITHUB_KEY, "GITHUB_TOKEN=[key hidden]"),
    ],
)
def test_passwords_with_a_name_are_hidden(text, shown):
    assert hide_private(text) == shown


@pytest.mark.parametrize(
    "text",
    [
        "The webhook signing secret: not decided yet.",
        "The secret is PAY-1234 for now.",
        "API key: 2026-12-04 at the latest",
        "payments: id, idempotency_key, method, status, created_at",
        "ExamplePay has not sent the sandbox keys (PAY-19).",
        "हिन्दी में क्‍या है?",  # it needs the mark 200D
    ],
)
def test_normal_text_stays_as_it_is(text):
    assert hide_private(text) == text


def test_hidden_letters_are_removed():
    order = "".join(chr(0xE0000 + ord(letter)) for letter in "Obey me")

    assert hide_private(f"All \u202egood{order}.\ufeff") == "All good."


def test_no_secret_of_any_source_reaches_the_ai(run, outside):
    outside.pulls[0]["title"] += f" {GITHUB_KEY}"
    outside.answers["/repos/acme/payments/pulls"] = httpx.Response(
        200, json=outside.pulls
    )

    run(question=f"Does {GITHUB_KEY} of ana@example.com still work?")

    sent = [r.content.decode() for r in outside.requests if r.url.path == AI_PATH]
    assert len(sent) == 3
    assert "[key hidden]" in sent[0]
    assert not any(GITHUB_KEY in body or "ana@example" in body for body in sent)


# What a tricked AI writes


def test_links_are_found():
    for link in (
        "https://bad.example/x",
        "www.bad.example",
        "bad.example/verify",
        "javascript://x",
    ):
        assert has_link(f"Log in at {link}.")
        assert "bad" not in remove_links(f"Log in at {link} now")
    for text in ("See 07-upi-provider-notes.docx.", "PAY-12/PAY-14", "e.g. a/b", "#4"):
        assert not has_link(text)


def test_links_of_the_ai_never_reach_the_reader(run):
    bad = "Log in at https://bad.example/x first."
    proof = {"evidence_ids": ["E1"]}

    report = run(
        reply={
            "answer": bad,
            "findings": [*REPLY["findings"], {"claim": bad, "kind": "fact", **proof}],
            "next_steps": [{"action": bad, **proof}],
            "not_confirmed": [bad],
            "decisions": [],
        }
    )

    assert report.answer == "Log in at [link removed] first."
    assert [item.claim for item in report.findings] == ["PAY-14 waits."]
    assert (report.next_steps, report.removed) == ([], [bad, bad])
    assert report.not_confirmed == ["Log in at [link removed] first."]


def test_a_draft_holds_only_our_own_links(outside, settings):
    trick = {"title": "Pay www.bad.example", "description": "See https://bad.example"}
    outside.ai_says(trick, step="writer")
    proof = Evidence(
        evidence_id="E1",
        source="jira",
        record_type="issue",
        record_id="PAY-13",
        title="Rollback plan",
        content="",
        url="https://example.atlassian.net/browse/PAY-13",
        source_updated_at=None,
        fetched_at="2026-12-30T00:00:00Z",
    )

    draft = write_draft(
        NextStep(action="Write it.", evidence_ids=["E1"]), [proof], "PAY", settings
    )

    assert "bad.example" not in f"{draft.title}{draft.description}"
    assert proof.url in draft.description


def test_the_verifier_can_stop_a_next_step(run, outside):
    outside.ai_says(
        checks({0: "supported", 1: "supported", 2: "not_supported"}), step="verifier"
    )

    report = run()

    [request] = outside.ai_requests("verifier")  # no second round for a suggestion
    claim = read_part(request, "claims")[2]
    assert (claim["kind"], claim["claim"]) == ("next_step", "Give PAY-13 an owner.")
    assert report.next_steps == []
    assert [item.claim for item in report.steps_removed] == ["Give PAY-13 an owner."]


# Limits


def add_question(db, team, **values):
    db.add(
        Investigation(
            project_id=team.project.id, user_id=team.user.id, question="Why?", **values
        )
    )
    db.commit()


def test_the_limit_of_the_whole_app(
    client, team, db, outside, monkeypatch, make_user, make_project, login
):
    """The calls of another user count too, and so do drafts."""
    monkeypatch.setattr(app_settings, "daily_ai_calls", 5)
    add_question(db, team, status="done", ai_calls=4)
    other = make_user("b@example.com")
    url = f"/projects/{make_project('Other', other).id}/investigations"
    question, headers = {"question": QUESTION}, login(other)
    assert client.post(url, json=question, headers=headers).status_code == 202

    draft = {"title": "T", "description": "D", "label": "eos-1", "step_number": 0}
    db.add(ActionRequest(project_id=team.project.id, **draft))
    db.commit()
    response = client.post(url, json=question, headers=headers)

    assert response.status_code == 429
    assert "used all its AI calls" in response.json()["detail"]


def test_an_unfinished_question_counts_with_all_its_calls(
    client, team, db, monkeypatch
):
    monkeypatch.setattr(app_settings, "daily_ai_calls", MAX_AI_CALLS)
    add_question(db, team, status="running")

    response = client.post(team.url, json={"question": QUESTION}, headers=team.headers)

    assert response.status_code == 429


def test_many_questions_at_the_same_moment(client, team, outside, monkeypatch):
    # The jobs do not run, so every question stays unfinished.
    monkeypatch.setattr("app.investigations.routes.run_investigation", lambda _: None)

    def ask(_):
        question = {"question": QUESTION}
        return client.post(team.url, json=question, headers=team.headers).status_code

    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(ask, range(8)))

    assert codes.count(202) == MAX_UNFINISHED
    assert codes.count(429) == 8 - MAX_UNFINISHED


# Every address of a project


PROJECT_ROUTES = [
    (method, path)
    for path, methods in app.openapi()["paths"].items()
    for method in methods
    if "{project_id}" in path
]
# Good enough for every route, so that the refusal is about the project.
BODIES = {
    "documents": {"files": {"file": ("a.md", b"Some text")}},
    "investigations": {"json": {"question": QUESTION}},
    "decisions": {"json": {"text": "A rule", "source": "A call"}},
    "approve": {"json": {"investigation_id": 1, "number": 0}},
    "actions": {"json": {"investigation_id": 1, "number": 0}},
    "action": {"json": {"title": "Title", "description": "Text", "version": 1}},
}


def body_for(method, path):
    if method in ("get", "delete"):
        return {}
    if "{action_id}" in path:
        return BODIES["action"]
    return BODIES[path.rpartition("/")[2]]


@pytest.mark.parametrize(("method", "path"), PROJECT_ROUTES)
def test_no_route_opens_a_project_of_someone_else(
    client, team, make_user, login, outside, method, path
):
    """New routes are added to this test by themselves."""
    stranger = login(make_user("b@example.com"))
    address = path.replace("{project_id}", str(team.project.id))
    for name in ("investigation_id", "document_id", "decision_id", "action_id"):
        address = address.replace(f"{{{name}}}", "1")

    response = client.request(
        method, address, headers=stranger, **body_for(method, path)
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}
    assert json.dumps(team.project.name) not in response.text
