"""Cuts the text of a document into small pieces, called chunks.

A chunk never crosses a page, so its page number is always right.
"""

from pydantic import BaseModel

from app.documents.extract import Page

# About 300 words. The model can read 2048 tokens, so this fits in any language.
MAX_CHARACTERS = 2000
# The end of a chunk is repeated in the next one, so a cut does not lose the meaning.
OVERLAP = 200
# How much of the start of a document is kept next to each chunk.
ABOUT_CHARACTERS = 200


class Chunk(BaseModel):
    page: int | None
    text: str


def split_pages(pages: list[Page]) -> list[Chunk]:
    return [
        Chunk(page=page.number, text=text)
        for page in pages
        for text in split_text(page.text)
    ]


def split_text(text: str) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []
    for line in short_lines(text):
        is_heading = line.startswith("#")
        if current and size([*current, line]) > MAX_CHARACTERS:
            chunks.append("\n".join(current))
            current = [] if is_heading else last_lines(current)
            if size([*current, line]) > MAX_CHARACTERS:
                current = []
        elif is_heading and size(current) > MAX_CHARACTERS // 2:
            # A heading starts a new subject, so it is a good place to cut.
            chunks.append("\n".join(current))
            current = []
        current.append(line)
    if current:
        chunks.append("\n".join(current))
    return chunks


def short_lines(text: str) -> list[str]:
    """Some files have a whole page in one line. Cut such a line at a space."""
    lines = []
    for line in text.splitlines():
        while len(line) > MAX_CHARACTERS:
            cut = line.rfind(" ", 1, MAX_CHARACTERS)
            cut = cut if cut > 0 else MAX_CHARACTERS
            lines.append(line[:cut])
            line = line[max(0, cut - OVERLAP) if cut > OVERLAP else cut :].lstrip()
        lines.append(line)
    return lines


def last_lines(lines: list[str]) -> list[str]:
    kept: list[str] = []
    for line in reversed(lines):
        if size([line, *kept]) > OVERLAP:
            break
        kept.insert(0, line)
    return kept


def size(lines: list[str]) -> int:
    return len("\n".join(lines))


def describe(pages: list[Page]) -> str:
    """The first two lines of a document. They often hold its name, version and date,
    which a later page does not repeat."""
    return " | ".join(pages[0].text.splitlines()[:2])[:ABOUT_CHARACTERS]
