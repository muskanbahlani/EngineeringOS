"""Tests uploading, reading, splitting and searching documents.

The embeddings are pretend ones. evals/check_retrieval.py tests the real model.
"""

import io
import zipfile

import docx
import httpx
import pypdf
import pytest
from conftest import EMBEDDINGS_PATH, fake_embedding
from sqlalchemy import func, select

from app.db.models import Document, DocumentChunk, ProjectMember
from app.documents import extract, service
from app.documents.extract import DocumentError, Page, read_pages
from app.documents.search import search
from app.documents.service import fail_unfinished_documents
from app.documents.split import MAX_CHARACTERS, OVERLAP, split_pages, split_text
from app.manage import add_file

TEXT = (
    b"Ledger Schema Design\nVersion 1 | 20 November 2026\nThe Data Lead must approve."
)


def make_pdf(*pages: str) -> bytes:
    """Write a very small PDF by hand. An empty text makes a page without text."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", ""]
    kids = []
    for text in pages:
        lines = "".join(f"({line}) Tj T* " for line in text.split("\n") if line)
        stream = f"BT /F1 12 Tf 14 TL 72 720 Td {lines}ET"
        number = len(objects) + 1
        kids.append(f"{number} 0 R")
        objects += [
            f"<< /Type /Page /Parent 2 0 R /Contents {number + 1} 0 R /Resources "
            "<< /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> "
            ">> >> /MediaBox [0 0 612 792] >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        ]
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    data = b"%PDF-1.4\n"
    places = []
    for number, body in enumerate(objects, start=1):
        places.append(len(data))
        data += f"{number} 0 obj\n{body}\nendobj\n".encode()
    table = "".join(f"{place:010} 00000 n \n" for place in places)
    size = len(objects) + 1
    return (
        data
        + (
            f"xref\n0 {size}\n0000000000 65535 f \n{table}"
            f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{len(data)}\n%%EOF"
        ).encode()
    )


def make_docx() -> bytes:
    document = docx.Document()
    document.add_heading("Provider notes", level=1)
    document.add_paragraph("We chose ExamplePay.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Test keys"
    table.rows[0].cells[1].text = "Not sent"
    document.add_paragraph("The end.")
    file = io.BytesIO()
    document.save(file)
    return file.getvalue()


@pytest.fixture
def team(db, make_user, make_project, login):
    class Team:
        user = make_user("a@example.com")
        project = make_project("Payments", user)
        headers = login(user)

    Team.url = f"/projects/{Team.project.id}/documents"
    return Team


@pytest.fixture
def upload(client, team, outside):
    def _upload(name="design.txt", data=TEXT, url=team.url, headers=team.headers):
        return client.post(url, files={"file": (name, data)}, headers=headers)

    return _upload


# Reading files


def test_pdf_keeps_page_numbers():
    pages = read_pages("a.PDF", make_pdf("Page 1 of 3\nFirst", "", "Page 3 of 3\nLast"))

    # Page 2 has no text. The numbers of the other pages must not move.
    assert [(page.number, page.text) for page in pages] == [(1, "First"), (3, "Last")]


def test_docx_keeps_headings_and_tables_in_order():
    [page] = read_pages("notes.docx", make_docx())

    assert page.number is None
    assert page.text.splitlines() == [
        "# Provider notes",
        "We chose ExamplePay.",
        "Test keys | Not sent",
        "The end.",
    ]


def test_text_files():
    text = "\ufeffHello\x00  there\r\n\r\nनमस्ते"

    assert read_pages("a.md", text.encode())[0].text == "Hello there\nनमस्ते"


def locked_pdf() -> bytes:
    writer = pypdf.PdfWriter(clone_from=io.BytesIO(make_pdf("Secret")))
    writer.encrypt("password", algorithm="RC4-128")
    file = io.BytesIO()
    writer.write(file)
    return file.getvalue()


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("scan.pdf", make_pdf("", ""), "It may be a scan"),
        ("empty.txt", b" \n ", "has no text"),
        ("broken.pdf", b"this is not a PDF", "damaged"),
        ("broken.docx", b"this is not a Word file", "damaged"),
        ("locked.pdf", locked_pdf(), "locked with a password"),
        ("latin.txt", "é".encode("latin-1"), "UTF-8"),
        ("program.exe", b"text", "PDF, DOCX, TXT or MD"),
        ("no-ending", b"text", "PDF, DOCX, TXT or MD"),
    ],
)
def test_files_that_cannot_be_read(name, data, message):
    with pytest.raises(DocumentError, match=message):
        read_pages(name, data)


def test_limits(monkeypatch):
    big_zip = io.BytesIO()
    with zipfile.ZipFile(big_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * 5000)
    monkeypatch.setattr(extract, "MAX_UNZIPPED_BYTES", 4000)
    monkeypatch.setattr(extract, "MAX_PAGES", 1)
    monkeypatch.setattr(extract, "MAX_CHARACTERS", 10)
    for name, data, message in (
        ("bomb.docx", big_zip.getvalue(), "too large"),
        ("long.pdf", make_pdf("a", "b"), "more than 1 pages"),
        ("long.txt", b"a" * 11, "too long"),
    ):
        with pytest.raises(DocumentError, match=message):
            read_pages(name, data)
    monkeypatch.setattr(extract, "MAX_FILE_BYTES", 3)
    with pytest.raises(DocumentError, match="10 MB"):
        read_pages("a.txt", b"four")


# Splitting


def test_a_chunk_never_crosses_a_page():
    chunks = split_pages([Page(number=1, text="one"), Page(number=2, text="two")])

    assert [(chunk.page, chunk.text) for chunk in chunks] == [(1, "one"), (2, "two")]


def test_long_text_is_split_with_an_overlap():
    lines = [f"Line {number} says something." for number in range(300)]

    chunks = split_text("\n".join(lines))

    assert len(chunks) > 1
    assert all(len(chunk) <= MAX_CHARACTERS for chunk in chunks)
    for before, after in zip(chunks, chunks[1:], strict=False):
        assert after.splitlines()[0] in before
    assert {line for chunk in chunks for line in chunk.splitlines()} == set(lines)


def test_a_heading_starts_a_new_chunk():
    start = "word " * 250

    chunks = split_text(f"{start}\n# Approval\nThe Data Lead.\n# Dates\nNone.")

    assert chunks[1] == "# Approval\nThe Data Lead.\n# Dates\nNone."


@pytest.mark.parametrize("text", ["word " * 2000, "x" * 9000])
def test_one_very_long_line_is_cut(text):
    chunks = split_text(text)

    assert all(0 < len(chunk) <= MAX_CHARACTERS for chunk in chunks)
    assert sum(map(len, chunks)) >= len(text.strip()) - len(chunks)
    assert sum(map(len, chunks)) <= len(text) + len(chunks) * OVERLAP * 2


# Uploading


def test_upload_list_and_delete(upload, client, db, team):
    response = upload("C:\\Users\\me\\design.txt")

    assert response.status_code == 202
    assert response.json()["status"] == "processing"
    [document] = client.get(team.url, headers=team.headers).json()
    assert (document["filename"], document["status"]) == ("design.txt", "ready")
    [chunk] = db.scalars(select(DocumentChunk))
    assert chunk.project_id == team.project.id
    assert "Data Lead" in chunk.text

    address = f"{team.url}/{document['id']}"
    assert client.delete(address, headers=team.headers).status_code == 204
    assert client.get(team.url, headers=team.headers).json() == []
    db.rollback()
    assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 0


def test_the_same_file_or_name_is_refused(upload):
    upload("design.txt")

    same_file = upload("copy.txt")
    same_name = upload("design.txt", b"Other text")

    assert same_file.status_code == same_name.status_code == 409
    assert "already here as design.txt" in same_file.json()["detail"]
    assert "Delete it first" in same_name.json()["detail"]


def test_the_same_file_is_fine_in_another_project(upload, make_project, team):
    other = make_project("Other", team.user)

    assert upload().status_code == 202
    assert upload(url=f"/projects/{other.id}/documents").status_code == 202


def test_a_scan_gets_a_clear_message(upload, client, team):
    response = upload("scan.pdf", make_pdf(""))

    assert response.status_code == 422
    assert "only a picture of text" in response.json()["detail"]
    assert client.get(team.url, headers=team.headers).json() == []


@pytest.mark.parametrize("name", ["a" * 150 + ".txt", "bad\x1bname.txt"])
def test_bad_names_are_refused(db, team, name):
    with pytest.raises(DocumentError, match="file name"):
        service.add_document(db, team.project.id, None, name, TEXT)


def test_a_project_has_a_limit(upload, monkeypatch):
    monkeypatch.setattr(service, "MAX_DOCUMENTS", 1)
    upload()

    response = upload("second.txt", b"Second")

    assert response.status_code == 422
    assert "can have 1 documents" in response.json()["detail"]


@pytest.mark.parametrize(
    "answer",
    [
        httpx.ConnectError("refused"),
        httpx.Response(500),
        httpx.Response(200, json={"data": []}),
        httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0]}]}),
        httpx.Response(200, json={"other": 1}),
    ],
)
def test_failed_upload_can_be_tried_again(upload, client, team, outside, answer):
    outside.answers[EMBEDDINGS_PATH] = answer
    upload()
    [document] = client.get(team.url, headers=team.headers).json()
    assert document["status"] == "failed"
    assert "upload the file again" in document["error"]

    outside.answers[EMBEDDINGS_PATH] = outside.embed
    assert upload().status_code == 202
    [document] = client.get(team.url, headers=team.headers).json()
    assert (document["status"], document["error"]) == ("ready", None)


def test_a_bug_does_not_leave_the_document_unfinished(
    upload, client, team, monkeypatch
):
    def broken(*_):
        raise RuntimeError("a bug")

    monkeypatch.setattr(service, "embed_chunks", broken)
    upload()

    [document] = client.get(team.url, headers=team.headers).json()
    assert document["status"] == "failed"
    assert "a bug" not in document["error"]


def test_restart_fails_unfinished_documents(db, team):
    for status in ("processing", "ready"):
        db.add(
            Document(
                project_id=team.project.id,
                filename=status,
                file_hash=status,
                about="",
                status=status,
            )
        )
    db.commit()

    fail_unfinished_documents()

    query = select(Document.status).order_by(Document.id)
    assert list(db.scalars(query)) == ["failed", "ready"]


def test_add_a_document_from_the_command_line(db, team, outside):
    assert add_file(db, team.project, "design.txt", TEXT) == "Added."
    assert "already here" in add_file(db, team.project, "design.txt", TEXT)
    with pytest.raises(SystemExit, match="PDF, DOCX"):
        add_file(db, team.project, "design.exe", TEXT)


# Who may do what


def test_a_viewer_can_only_look(upload, client, db, team):
    document_id = upload().json()["id"]
    db.get_one(ProjectMember, (team.project.id, team.user.id)).role = "viewer"
    db.commit()

    assert len(client.get(team.url, headers=team.headers).json()) == 1
    assert upload("b.txt", b"More").status_code == 403
    address = f"{team.url}/{document_id}"
    assert client.delete(address, headers=team.headers).status_code == 403


def test_strangers_cannot_touch_documents(
    upload, client, db, team, make_user, make_project, login
):
    document_id = upload().json()["id"]
    stranger = make_user("b@example.com")
    own_project = make_project("Project B", stranger)
    headers = login(stranger)

    assert client.get(team.url, headers=headers).status_code == 404
    assert upload("b.txt", b"More", headers=headers).status_code == 404
    for address in (
        f"{team.url}/{document_id}",
        # Their own project, with the number of a document of another project.
        f"/projects/{own_project.id}/documents/{document_id}",
    ):
        assert client.delete(address, headers=headers).status_code == 404
    assert db.scalar(select(func.count()).select_from(Document)) == 1


# Searching


def test_search_stays_inside_the_project(upload, db, team, make_project):
    other = make_project("Other", team.user)
    upload("mine.txt", b"The launch date is in May.")
    upload(
        "theirs.txt",
        b"The launch date is in June.",
        url=f"/projects/{other.id}/documents",
    )
    vector = fake_embedding("the launch date is in June")

    found = search(db, team.project.id, vector, 5)

    assert [passage.filename for passage in found] == ["mine.txt"]


def test_search_ignores_far_texts_and_other_models(upload, db, team):
    upload("near.txt", b"the rollback plan has no owner")
    upload("far.txt", b"bread needs flour and water")
    vector = fake_embedding("who is the owner of the rollback plan")

    assert [p.filename for p in search(db, team.project.id, vector, 5)] == ["near.txt"]

    for chunk in db.scalars(select(DocumentChunk)):
        chunk.embedding_model = "an-older-model"
    db.commit()
    assert search(db, team.project.id, vector, 5) == []
