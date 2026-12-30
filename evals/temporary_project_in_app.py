"""Runs inside the backend container, in front of another test program.

It copies a project with its documents, so a test never touches the real one.
"""

import sys

from app.auth.security import hash_password
from app.db.models import Document, DocumentChunk, Project, ProjectMember, User
from app.db.session import SessionLocal
from sqlalchemy import delete, select

EMAIL = "evaluation-test@example.com"
NAME = "Evaluation test (temporary)"


def clean_up() -> None:
    with SessionLocal() as db:
        db.execute(delete(Project).where(Project.name == NAME))
        db.execute(delete(User).where(User.email == EMAIL))
        db.commit()


def make_project(original_name: str, password: str) -> int:
    with SessionLocal() as db:
        original = db.scalars(
            select(Project).where(Project.name == original_name).order_by(Project.id)
        ).first()
        if original is None:
            sys.exit("There is no project with that name.")
        user = User(email=EMAIL, password_hash=hash_password(password))
        project = Project(
            name=NAME,
            jira_project_key=original.jira_project_key,
            github_repo=original.github_repo,
        )
        db.add_all([user, project])
        db.flush()
        db.add(ProjectMember(project_id=project.id, user_id=user.id, role="lead"))
        documents = db.scalars(
            select(Document).where(Document.project_id == original.id)
        ).all()
        for old in documents:
            new = Document(
                project_id=project.id,
                filename=old.filename,
                file_hash=old.file_hash,
                about=old.about,
                status=old.status,
            )
            db.add(new)
            db.flush()
            for chunk in db.scalars(
                select(DocumentChunk).where(DocumentChunk.document_id == old.id)
            ).all():
                db.add(
                    DocumentChunk(
                        document_id=new.id,
                        project_id=project.id,
                        page=chunk.page,
                        text=chunk.text,
                        embedding=chunk.embedding,
                        embedding_model=chunk.embedding_model,
                    )
                )
        db.commit()
        return project.id
