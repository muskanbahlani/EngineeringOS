"""The most important tests of this phase: users never see other projects."""

import pytest
from sqlalchemy import delete

from app.db.models import ProjectMember
from app.main import app


def test_user_a_cannot_open_user_b_project(client, make_user, make_project, login):
    user_a, user_b = make_user("a@example.com"), make_user("b@example.com")
    project_b = make_project("Project B", user_b)

    as_owner = client.get(f"/projects/{project_b.id}", headers=login(user_b))
    as_stranger = client.get(f"/projects/{project_b.id}", headers=login(user_a))

    assert as_owner.status_code == 200
    assert as_stranger.status_code == 404
    assert "Project B" not in as_stranger.text


def test_list_shows_only_my_projects(client, make_user, make_project, login):
    user_a, user_b = make_user("a@example.com"), make_user("b@example.com")
    make_project("Project A", user_a)
    make_project("Project B", user_b)
    make_project("Shared", user_a, user_b, role="viewer")

    response = client.get("/projects", headers=login(user_a))

    assert [(p["name"], p["role"]) for p in response.json()] == [
        ("Project A", "lead"),
        ("Shared", "viewer"),
    ]


def test_hidden_and_missing_projects_look_the_same(
    client, make_user, make_project, login
):
    user_a, user_b = make_user("a@example.com"), make_user("b@example.com")
    project_b = make_project("Project B", user_b)
    headers = login(user_a)

    hidden = client.get(f"/projects/{project_b.id}", headers=headers)
    missing = client.get(f"/projects/{project_b.id + 1000}", headers=headers)

    assert (hidden.status_code, hidden.json()) == (missing.status_code, missing.json())


def test_removed_member_loses_access_at_once(
    client, db, make_user, make_project, login
):
    user = make_user("a@example.com")
    project = make_project("Project A", user)
    headers = login(user)
    assert client.get(f"/projects/{project.id}", headers=headers).status_code == 200

    db.execute(delete(ProjectMember).where(ProjectMember.user_id == user.id))
    db.commit()

    assert client.get(f"/projects/{project.id}", headers=headers).status_code == 404
    assert client.get("/projects", headers=headers).json() == []


OPEN_TO_EVERYONE = {("post", "/auth/login"), ("post", "/auth/demo"), ("get", "/health")}
PROTECTED = [
    (method, path)
    for path, methods in app.openapi()["paths"].items()
    for method in methods
    if (method, path) not in OPEN_TO_EVERYONE
]


@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_every_other_route_needs_a_login(client, method, path):
    """New routes are added to this test by themselves."""
    response = client.request(method, path.replace("{project_id}", "1"))

    assert response.status_code == 401
