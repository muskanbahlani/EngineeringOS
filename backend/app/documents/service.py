"""Saves an uploaded document so that it can be searched."""

import hashlib
import logging

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.connectors.http import SourceError
from app.db.models import Document, DocumentChunk
from app.db.session import SessionLocal
from app.documents.embed import EMBEDDING_MODEL, embed_chunks
from app.documents.extract import DocumentError, read_pages
from app.documents.split import Chunk, describe, split_pages

logger = logging.getLogger(__name__)

MAX_DOCUMENTS = 200  # in one project
MAX_FILENAME = 150


class DuplicateError(DocumentError):
    pass


def add_document(
    db: Session, project_id: int, user_id: int | None, filename: str, data: bytes
) -> tuple[Document, list[Chunk]]:
    """Read the file and save its name. Call index_document next, which is slower."""
    # Some browsers send a whole path. Keep only the name, on one line.
    name = " ".join(filename.replace("\\", "/").rpartition("/")[2].split())
    if not name.isprintable() or not 0 < len(name) <= MAX_FILENAME:
        raise DocumentError(f"Use a file name with 1 to {MAX_FILENAME} characters.")
    pages = read_pages(name, data)
    file_hash = hashlib.sha256(data).hexdigest()

    same = db.scalars(
        select(Document).where(
            Document.project_id == project_id,
            or_(Document.file_hash == file_hash, Document.filename == name),
        )
    ).all()
    for old in same:
        if old.status != "failed":
            if old.file_hash == file_hash:
                raise DuplicateError(f"This file is already here as {old.filename}.")
            raise DuplicateError(
                f"Another file named {name} is already here. Delete it first, "
                "or give the new file another name."
            )
        db.delete(old)  # the last try failed, so this one replaces it
    count = db.scalar(
        select(func.count())
        .select_from(Document)
        .where(Document.project_id == project_id)
    )
    if count - len(same) >= MAX_DOCUMENTS:
        raise DocumentError(f"A project can have {MAX_DOCUMENTS} documents.")

    document = Document(
        project_id=project_id,
        uploaded_by=user_id,
        filename=name,
        file_hash=file_hash,
        about=describe(pages),
    )
    db.flush()  # delete the old rows before the new one is added
    db.add(document)
    try:
        db.commit()
    except IntegrityError as error:
        # Two uploads of the same file at the same moment. The database stops one.
        db.rollback()
        raise DuplicateError("This file is already here.") from error
    return document, split_pages(pages)


def index_document(document_id: int, about: str, chunks: list[Chunk]) -> None:
    """Make the embeddings and save them. This runs in the background."""
    try:
        vectors = embed_chunks(about, [chunk.text for chunk in chunks])
    except SourceError as error:
        finish(document_id, error=f"{error} Then upload the file again.")
        return
    except Exception:
        logger.exception("Document %d failed", document_id)
        finish(document_id, error="Something went wrong in the app. Look at its logs.")
        return
    finish(document_id, chunks=chunks, vectors=vectors)


def finish(
    document_id: int,
    chunks: list[Chunk] | None = None,
    vectors: list[list[float]] | None = None,
    error: str | None = None,
) -> None:
    with SessionLocal() as db:
        # The lock makes a delete at this moment wait until the chunks are saved.
        document = db.get(Document, document_id, with_for_update=True)
        if document is None:
            return  # someone deleted it while we were working
        document.status = "failed" if error else "ready"
        document.error = error
        for chunk, vector in zip(chunks or [], vectors or [], strict=True):
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    project_id=document.project_id,
                    page=chunk.page,
                    text=chunk.text,
                    embedding=vector,
                    embedding_model=EMBEDDING_MODEL,
                )
            )
        db.commit()


def fail_unfinished_documents() -> None:
    with SessionLocal() as db:
        db.execute(
            update(Document)
            .where(Document.status == "processing")
            .values(
                status="failed", error="The app was restarted. Upload the file again."
            )
        )
        db.commit()
