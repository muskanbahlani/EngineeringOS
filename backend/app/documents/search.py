"""Finds the parts of the documents that are closest in meaning to a text."""

from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.db.models import Document, DocumentChunk
from app.documents.embed import EMBEDDING_MODEL

# How close a chunk must be, from 0 (nothing in common) to 1 (the same). Questions
# about bread or cricket stay below 0.35 with our sample documents. This number
# belongs to this model, so test it again if you change the model.
MIN_SIMILARITY = 0.4


class Passage(BaseModel):
    chunk_id: int
    filename: str
    about: str
    page: int | None
    text: str
    uploaded_at: datetime
    similarity: float


def has_documents(db: Session, project_id: int) -> bool:
    return db.scalar(
        select(
            exists().where(
                Document.project_id == project_id, Document.status == "ready"
            )
        )
    )


def search(
    db: Session, project_id: int, vector: list[float], limit: int
) -> list[Passage]:
    """Return the closest chunks of this project only, best first."""
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = db.execute(
        select(DocumentChunk, Document, distance)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            # Without this line, one project could read the documents of another.
            DocumentChunk.project_id == project_id,
            DocumentChunk.embedding_model == EMBEDDING_MODEL,
            distance <= 1 - MIN_SIMILARITY,
        )
        .order_by(distance, DocumentChunk.id)
        .limit(limit)
    )
    return [
        Passage(
            chunk_id=chunk.id,
            filename=document.filename,
            about=document.about,
            page=chunk.page,
            text=chunk.text,
            uploaded_at=document.created_at,
            similarity=round(1 - far, 3),
        )
        for chunk, document, far in rows
    ]
