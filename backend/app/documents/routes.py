from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, status
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.config import settings
from app.db.models import Document, ProjectMember
from app.db.session import DbSession
from app.documents.extract import MAX_FILE_BYTES, DocumentError
from app.documents.service import DuplicateError, add_document, index_document
from app.projects.access import ProjectAccess

router = APIRouter(prefix="/projects/{project_id}/documents", tags=["documents"])

LocalTime = Annotated[
    datetime, AfterValidator(lambda time: time.astimezone(ZoneInfo(settings.time_zone)))
]


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    status: str
    error: str | None
    created_at: LocalTime


def stop_viewers(membership: ProjectMember) -> None:
    if membership.role not in ("member", "lead"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "A viewer cannot change the documents."
        )


@router.get("")
def list_documents(access: ProjectAccess, db: DbSession) -> list[DocumentOut]:
    project, _ = access
    rows = db.scalars(
        select(Document)
        .where(Document.project_id == project.id)
        .order_by(Document.filename)
    )
    return [DocumentOut.model_validate(row) for row in rows]


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def upload_document(
    file: UploadFile,
    access: ProjectAccess,
    user: CurrentUser,
    db: DbSession,
    background: BackgroundTasks,
) -> DocumentOut:
    project, membership = access
    stop_viewers(membership)
    # One byte more than allowed is enough to see that a file is too large.
    data = file.file.read(MAX_FILE_BYTES + 1)
    try:
        document, chunks = add_document(
            db, project.id, user.id, file.filename or "", data
        )
    except DuplicateError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    except DocumentError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error
    output = DocumentOut.model_validate(document)
    about = document.about
    # The job runs after this answer is sent. Give the connection back first.
    db.close()
    background.add_task(index_document, output.id, about, chunks)
    return output


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, access: ProjectAccess, db: DbSession) -> None:
    """Old reports keep a copy of the parts they used."""
    project, membership = access
    stop_viewers(membership)
    document = db.scalar(
        select(Document).where(
            Document.id == document_id, Document.project_id == project.id
        )
    )
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    db.delete(document)
    db.commit()
