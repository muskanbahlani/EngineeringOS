"""Shared test setup. Tests use their own database, never your real one."""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

# This must happen before anything from "app" is imported, because the app
# reads its settings on import.
base_url = make_url(
    os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://engineeringos:local-only@localhost:5432/engineeringos",
    )
)
test_url = base_url.set(database="engineeringos_test")
os.environ["DATABASE_URL"] = test_url.render_as_string(hide_password=False)
os.environ["SECRET_KEY"] = "a-key-used-only-by-the-automatic-tests"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth.security import hash_password  # noqa: E402
from app.db.models import Base, Project, ProjectMember, User  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "correct horse battery"
PASSWORD_HASH = hash_password(PASSWORD)
ALEMBIC_CONFIG = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))


@pytest.fixture(scope="session", autouse=True)
def test_database():
    """Make an empty test database, then build the tables with the migrations."""
    admin = create_engine(base_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(
            text("DROP DATABASE IF EXISTS engineeringos_test WITH (FORCE)")
        )
        connection.execute(text("CREATE DATABASE engineeringos_test"))
    admin.dispose()
    command.upgrade(ALEMBIC_CONFIG, "head")
    yield
    engine.dispose()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session
        session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()


@pytest.fixture
def client(db):
    return TestClient(app)


@pytest.fixture
def make_user(db):
    def _make_user(email: str) -> User:
        user = User(email=email, password_hash=PASSWORD_HASH)
        db.add(user)
        db.commit()
        return user

    return _make_user


@pytest.fixture
def make_project(db):
    def _make_project(name: str, *members: User, role: str = "lead") -> Project:
        project = Project(name=name)
        db.add(project)
        db.flush()
        for user in members:
            db.add(ProjectMember(project_id=project.id, user_id=user.id, role=role))
        db.commit()
        return project

    return _make_project


@pytest.fixture
def login(client):
    """Log in through the real login route and return the headers to send."""

    def _login(user: User) -> dict[str, str]:
        response = client.post(
            "/auth/login", data={"username": user.email, "password": PASSWORD}
        )
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login
