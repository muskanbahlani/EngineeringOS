"""Runs the page for documents with a pretend backend."""

from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")
DOCUMENT = {
    "id": 5,
    "filename": "plan ![x](https://bad.example/x.png).pdf",
    "status": "ready",
    "error": None,
    "created_at": "2026-12-22T16:00:00+05:30",
}


@pytest.fixture
def backend(monkeypatch):
    class Backend:
        role = "lead"
        refusal = None

        def __init__(self):
            self.documents = [dict(DOCUMENT)]
            self.uploaded = []

        def request(self, method, url, **kwargs):
            path = httpx.URL(url).path
            answer = httpx.Response(200, json=self.documents)
            if path == "/projects":
                project = {
                    "id": 1,
                    "name": "Payments",
                    "jira_project_key": None,
                    "github_repo": None,
                    "slack_channel_id": None,
                    "role": self.role,
                }
                answer = httpx.Response(200, json=[project])
            elif method == "POST":
                self.uploaded.append(kwargs["files"]["file"])
                answer = httpx.Response(202, json=DOCUMENT)
                if self.refusal:
                    answer = httpx.Response(422, json={"detail": self.refusal})
            elif method == "DELETE":
                number = int(path.rpartition("/")[2])
                self.documents = [d for d in self.documents if d["id"] != number]
                answer = httpx.Response(204)
            answer.request = httpx.Request(method, url)
            return answer

    fake = Backend()
    monkeypatch.setattr(httpx, "request", fake.request)
    return fake


def open_page():
    page = AppTest.from_file(APP)
    page.session_state.token = "token-1"
    page.session_state.email = "lead@example.com"
    page.run()
    return click(page, "Documents")


def click(page, label):
    next(button for button in page.button if button.label == label).click()
    page.run()
    assert not page.exception
    return page


def texts(page):
    return [text.value for text in page.text]


def test_list_and_delete(backend):
    page = open_page()
    # The name of a file is shown as plain text, so it cannot add a picture.
    assert DOCUMENT["filename"] in texts(page)
    assert not any("bad.example" in markdown.value for markdown in page.markdown)

    click(page, "Yes, delete it")

    assert DOCUMENT["filename"] not in texts(page)
    assert "no documents yet" in page.info[0].value


def test_upload(backend):
    page = open_page()
    page.file_uploader[0].set_value([("a.md", b"One", "text/markdown")])
    click(page, "Add to project")

    assert backend.uploaded == [("a.md", b"One")]


def test_a_refused_file_says_why(backend):
    backend.refusal = "It may be a scan."
    page = open_page()
    page.file_uploader[0].set_value([("scan.pdf", b"%PDF", "application/pdf")])
    click(page, "Add to project")

    assert "scan.pdf: It may be a scan." in texts(page)


def test_upload_without_a_file(backend):
    page = click(open_page(), "Add to project")

    assert "Choose a PDF" in page.error[0].value


def test_a_viewer_has_no_buttons_to_change_things(backend):
    backend.role = "viewer"
    page = open_page()

    assert DOCUMENT["filename"] in texts(page)
    labels = {button.label for button in page.button}
    assert not labels & {"Add to project", "Yes, delete it"}


def test_a_failed_and_an_unfinished_document(backend):
    backend.documents = [
        {**DOCUMENT, "id": 6, "status": "failed", "error": "Upload it again."},
        {**DOCUMENT, "id": 7, "status": "processing"},
    ]
    page = open_page()

    assert "Upload it again." in texts(page)
