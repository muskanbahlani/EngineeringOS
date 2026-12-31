"""Shared test setup. Tests use their own database, never your real one."""

import hashlib
import json
import os
import re
from pathlib import Path

import httpx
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
# Made-up values, so that a test can never use your real keys.
os.environ["JIRA_SITE"] = "https://example.atlassian.net/"
os.environ["JIRA_EMAIL"] = "me@example.com"
os.environ["JIRA_API_TOKEN"] = "secret-jira"
os.environ["JIRA_WRITE_TOKEN"] = "secret-writer"
os.environ["GITHUB_TOKEN"] = "secret-github"
os.environ["SLACK_BOT_TOKEN"] = "secret-slack"
os.environ["GEMINI_API_KEY"] = "secret-gemini"
os.environ["GEMINI_MODEL"] = "test-model"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["TIME_ZONE"] = "Asia/Kolkata"
os.environ["DEMO_EMAIL"] = ""

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.actions import writer  # noqa: E402
from app.auth.limits import login_limiter  # noqa: E402
from app.auth.security import hash_password  # noqa: E402
from app.config import settings as app_settings  # noqa: E402
from app.connectors import http  # noqa: E402
from app.db.models import Base, Project, ProjectMember, User  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.investigations import planner, verifier  # noqa: E402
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
        # The database refuses to delete single rows of the audit log.
        session.execute(text("TRUNCATE audit_logs"))
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()


@pytest.fixture(autouse=True)
def no_earlier_logins():
    login_limiter.tries.clear()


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


DATA = Path(__file__).parent / "data"
AI_PATH = "/v1beta/models/test-model:generateContent"
EMBEDDINGS_PATH = "/v1/embeddings"


def fake_embedding(text: str) -> list[float]:
    """Texts that share words get similar numbers. The real model knows meaning."""
    vector = [0.0] * 768
    for word in re.findall(r"\w+", text.split(":", 2)[-1].lower()):
        vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % 768] += 1
    return vector


def ai_step(body: dict) -> str:
    """Which step sent this request to the AI?"""
    instructions = body["systemInstruction"]["parts"][0]["text"]
    if instructions.startswith(planner.INSTRUCTIONS):
        return "planner"
    if instructions == writer.INSTRUCTIONS:
        return "writer"
    return "verifier" if instructions.startswith(verifier.INSTRUCTIONS) else "analyst"


def read_part(body: dict, tag: str) -> object:
    """Read one part of the data that the AI got, such as "claims"."""
    text = body["contents"][0]["parts"][0]["text"]
    return json.loads(text.split(f"<{tag}>\n")[1].split("\n")[0])


def checks(verdicts: dict[int, str]) -> dict:
    """A reply of the Verifier."""
    return {
        "checks": [
            {"claim_number": number, "reason": "The proof says so.", "verdict": verdict}
            for number, verdict in verdicts.items()
        ]
    }


class Outside:
    """Pretends to be Jira, GitHub and the AI. Tests can change "answers"."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.ai_replies: dict[str, list] = {}
        self.pulls = json.loads((DATA / "github_open_pulls.json").read_text())
        jira_pages = json.loads((DATA / "jira_pages.json").read_text())
        commits = json.loads((DATA / "github_commits.json").read_text())

        def jira_search(request: httpx.Request) -> httpx.Response:
            assert request.headers["authorization"].startswith("Basic ")
            is_second = request.url.params.get("nextPageToken") == "page-2"
            return httpx.Response(200, json=jira_pages[is_second])

        repo = "/repos/acme/payments"
        # An answer is a response, an error, or a function that makes one of them.
        self.answers = {
            "/_edge/tenant_info": httpx.Response(200, json={"cloudId": "cloud-1"}),
            "/ex/jira/cloud-1/rest/api/3/search/jql": jira_search,
            f"{repo}/pulls": httpx.Response(200, json=self.pulls),
            f"{repo}/pulls/4/reviews": httpx.Response(200, json=[]),
            f"{repo}/pulls/6/reviews": httpx.Response(200, json=[]),
            f"{repo}/commits": httpx.Response(200, json=commits),
            EMBEDDINGS_PATH: self.embed,
        }

    def embed(self, request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        data = [
            {"index": number, "embedding": fake_embedding(text)}
            for number, text in enumerate(texts)
        ]
        # The order is mixed on purpose. The app must look at "index".
        return httpx.Response(200, json={"data": data[::-1]})

    def ai_says(self, *replies: object, step: str = "analyst") -> None:
        """Give one AI step a reply for each call. A reply is text, or data that
        becomes JSON, or a response such as an error. The Planner and the Verifier
        have a usual reply, so most tests set only the Analyst."""
        self.ai_replies[step] = list(replies)
        self.answers[AI_PATH] = self.answer_as_ai

    def answer_as_ai(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        step = ai_step(body)
        if step in self.ai_replies:
            reply = self.ai_replies[step].pop(0)
        elif step == "planner":
            reply = {
                "sources": ["github", "documents"],
                "search_phrases": [],
                "points": [],
            }
            if "<earlier_questions>" in body["contents"][0]["parts"][0]["text"]:
                reply = {"question": read_part(body, "question"), "plan": reply}
        else:
            claims = read_part(body, "claims")
            reply = checks({claim["claim_number"]: "supported" for claim in claims})
        if isinstance(reply, httpx.Response):
            return reply
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": text}]}}],
                "usageMetadata": {
                    "promptTokenCount": 1000,
                    "candidatesTokenCount": 200,
                    "thoughtsTokenCount": 50,
                },
            },
        )

    def ai_requests(self, step: str = "analyst") -> list[dict]:
        bodies = [json.loads(r.content) for r in self.requests if r.url.path == AI_PATH]
        return [body for body in bodies if ai_step(body) == step]

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers[request.url.path]
        if callable(answer):
            answer = answer(request)
        if isinstance(answer, Exception):
            raise answer
        # A response can be read only once, so give each request its own copy.
        return httpx.Response(
            answer.status_code, headers=answer.headers, content=answer.content
        )


@pytest.fixture
def outside(monkeypatch):
    fake = Outside()
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: fake.handle(request)
    )
    monkeypatch.setattr(http.time, "sleep", lambda seconds: None)
    return fake


@pytest.fixture
def settings():
    return app_settings
