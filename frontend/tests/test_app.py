"""Runs the real page code with a pretend backend."""

from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")
PROJECT = {
    "id": 1,
    "name": "Payment Platform V2",
    "jira_project_key": "PAY",
    "github_repo": None,
    "slack_channel_id": None,
    "role": "lead",
}


@pytest.fixture
def backend(monkeypatch):
    """Tests can change this dictionary to change what the backend answers."""
    answers = {
        "/auth/login": httpx.Response(200, json={"access_token": "token-1"}),
        "/projects": httpx.Response(200, json=[PROJECT]),
    }

    def fake_request(method, url, headers, **kwargs):
        path = httpx.URL(url).path
        if path == "/projects":
            assert headers == {"Authorization": "Bearer token-1"}
        answer = answers[path]
        if isinstance(answer, Exception):
            raise answer
        answer.request = httpx.Request(method, url)
        return answer

    monkeypatch.setattr(httpx, "request", fake_request)
    return answers


def log_in():
    page = AppTest.from_file(APP).run()
    page.text_input[0].input("Lead@example.com")
    page.text_input[1].input("some password")
    page.button[0].click().run()
    assert not page.exception
    return page


def test_login_shows_projects_and_logout_hides_them(backend):
    page = log_in()
    assert page.title[0].value == "Your projects"
    assert "Payment Platform V2" in [text.value for text in page.text]

    page.sidebar.button[0].click().run()

    assert page.title[0].value == "EngineeringOS"
    assert "Payment Platform V2" not in [text.value for text in page.text]


def test_wrong_password(backend):
    backend["/auth/login"] = httpx.Response(401)

    assert log_in().error[0].value == "Wrong email or password."


def test_expired_login_goes_back_to_the_login_page(backend):
    backend["/projects"] = httpx.Response(401)

    page = log_in()

    assert page.title[0].value == "EngineeringOS"
    assert "login has ended" in page.info[0].value


def test_backend_is_off(backend):
    backend["/auth/login"] = httpx.ConnectError("refused")

    assert "not answering" in log_in().error[0].value
