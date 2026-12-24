"""Takes the text out of an uploaded file, and keeps the page numbers."""

import io
import re
import zipfile
from pathlib import PurePath

import docx
import pypdf
from docx.table import Table
from pydantic import BaseModel

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 300
MAX_CHARACTERS = 600_000
# A Word file is a zip file. A small zip can hide a huge file that fills the memory.
MAX_UNZIPPED_BYTES = 100 * 1024 * 1024

PAGE_LINE = re.compile(r"^\s*page \d+( of \d+)?\s*$", re.IGNORECASE)


class DocumentError(Exception):
    """This file cannot be used. The message is shown to the user."""


class Page(BaseModel):
    number: int | None  # only a PDF has fixed pages
    text: str


def read_pages(filename: str, data: bytes) -> list[Page]:
    """Return the pages that have text."""
    if len(data) > MAX_FILE_BYTES:
        raise DocumentError("The file is too large. The limit is 10 MB.")
    reader = READERS.get(PurePath(filename).suffix.lower())
    if reader is None:
        raise DocumentError("Please use a PDF, DOCX, TXT or MD file.")
    pages = [Page(number=page.number, text=clean(page.text)) for page in reader(data)]
    pages = [page for page in pages if page.text]
    if not pages:
        raise DocumentError(
            "This file has no text. It may be a scan, which is only a picture of text."
        )
    if sum(len(page.text) for page in pages) > MAX_CHARACTERS:
        raise DocumentError("The text is too long. Please split it into smaller files.")
    return pages


def clean(text: str) -> str:
    # PostgreSQL cannot save the character \x00.
    lines = (" ".join(line.split()) for line in text.replace("\x00", "").splitlines())
    # We save the page number separately, so a "Page 1 of 3" line is only noise.
    return "\n".join(line for line in lines if line and not PAGE_LINE.match(line))


def read_pdf(data: bytes) -> list[Page]:
    try:
        reader = pypdf.PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError("This PDF is locked with a password.")
        if len(reader.pages) > MAX_PAGES:
            raise DocumentError(f"This PDF has more than {MAX_PAGES} pages.")
        return [
            Page(number=number, text=page.extract_text())
            for number, page in enumerate(reader.pages, start=1)
        ]
    except DocumentError:
        raise
    except Exception as error:  # a damaged file can break pypdf in many ways
        raise DocumentError("This PDF is damaged and cannot be read.") from error


def read_docx(data: bytes) -> list[Page]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(f.file_size for f in archive.infolist()) > MAX_UNZIPPED_BYTES:
                raise DocumentError("This Word file is too large.")
        lines = []
        for part in docx.Document(io.BytesIO(data)).iter_inner_content():
            if isinstance(part, Table):
                lines += [
                    " | ".join(" ".join(cell.text.split()) for cell in row.cells)
                    for row in part.rows
                ]
            elif part.style and part.style.name.startswith("Heading"):
                lines.append(f"# {part.text}" if part.text.strip() else "")
            else:
                lines.append(part.text)
    except DocumentError:
        raise
    except Exception as error:
        raise DocumentError("This Word file is damaged and cannot be read.") from error
    return [Page(number=None, text="\n".join(lines))]


def read_text(data: bytes) -> list[Page]:
    try:
        return [Page(number=None, text=data.decode("utf-8-sig"))]
    except UnicodeDecodeError as error:
        raise DocumentError(
            "This text file cannot be read. Save it again as UTF-8."
        ) from error


READERS = {
    ".pdf": read_pdf,
    ".docx": read_docx,
    ".txt": read_text,
    ".md": read_text,
}
