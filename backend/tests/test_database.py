import pytest
from alembic import command
from conftest import ALEMBIC_CONFIG
from sqlalchemy.exc import IntegrityError

from app.db.models import ProjectMember
from app.manage import create_demo


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_migrations_match_the_models():
    """Fails if someone changes models.py and forgets to make a migration."""
    command.check(ALEMBIC_CONFIG)


def test_unknown_role_is_refused(db, make_user, make_project):
    user = make_user("a@example.com")
    project = make_project("Project A")

    db.add(ProjectMember(project_id=project.id, user_id=user.id, role="boss"))

    with pytest.raises(IntegrityError):
        db.commit()


def test_demo_can_run_twice(client, db):
    first = create_demo(db)
    second = create_demo(db)

    def try_login(password):
        return client.post(
            "/auth/login", data={"username": "lead@example.com", "password": password}
        )

    assert try_login(first["lead@example.com"]).status_code == 401
    token = try_login(second["lead@example.com"]).json()["access_token"]
    projects = client.get("/projects", headers={"Authorization": f"Bearer {token}"})
    assert [p["name"] for p in projects.json()] == ["Payment Platform V2"]
