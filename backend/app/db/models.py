"""The database tables, written as Python classes.

If you change a table here, also create a migration (see the README).
"""

from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.documents.embed import DIMENSIONS


class Base(DeclarativeBase):
    # Fixed names for rules, so later migrations can find and change them.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    jira_project_key: Mapped[str | None] = mapped_column(String(50))
    # Written as "owner/name", for example "muskanbahlani/payment-platform-v2".
    github_repo: Mapped[str | None] = mapped_column(String(200))
    # The ID of one Slack channel, such as C0123456789. Its name can change.
    slack_channel_id: Mapped[str | None] = mapped_column(String(30))
    # How this team marks a blocked task. "status" means a Jira status named Blocked.
    blocked_rule: Mapped[str] = mapped_column(String(50), server_default="status")


class ProjectMember(Base):
    """Decides who can see what. No row here means no access."""

    __tablename__ = "project_members"
    __table_args__ = (
        CheckConstraint("role IN ('viewer', 'member', 'lead')", name="role_known"),
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[str] = mapped_column(String(20))


class Document(Base):
    """One uploaded file. We keep its text, in chunks, but not the file itself."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('processing', 'ready', 'failed')", name="status_known"
        ),
        # The same file, or the same name, only once in a project.
        UniqueConstraint("project_id", "file_hash"),
        UniqueConstraint(
            "project_id", "filename", name="uq_documents_project_id_filename"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE")
    )
    filename: Mapped[str] = mapped_column(String(200))
    # A fingerprint of the file. Two equal files have the same one.
    file_hash: Mapped[str] = mapped_column(String(64))
    # The first lines, which often hold the name, version and date.
    about: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), server_default="processing")
    error: Mapped[str | None] = mapped_column(Text)
    # The document stays when the user who added it is deleted.
    uploaded_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DocumentChunk(Base):
    """A small piece of a document, and the numbers that stand for its meaning."""

    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    # Also here, and not only in documents, so every search can filter by it.
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    page: Mapped[int | None]
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(DIMENSIONS))
    embedding_model: Mapped[str] = mapped_column(String(100))


class Investigation(Base):
    """One question and its answer."""

    __tablename__ = "investigations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'partial', 'failed')",
            name="status_known",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    # The report stays when the user who asked is deleted.
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    # The earlier question that this one continues. Following these links back gives
    # the whole conversation.
    follows_id: Mapped[int | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL")
    )
    question: Mapped[str] = mapped_column(Text)
    # "partial" means the report is ready, but a source could not be read.
    status: Mapped[str] = mapped_column(String(20), server_default="queued")
    # What the job is doing now, for example "analyst".
    step: Mapped[str | None] = mapped_column(String(20))
    error: Mapped[str | None] = mapped_column(Text)
    report: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))

    # What the run cost.
    model: Mapped[str | None] = mapped_column(String(100))
    ai_calls: Mapped[int] = mapped_column(server_default="0")
    tokens_in: Mapped[int] = mapped_column(server_default="0")
    tokens_out: Mapped[int] = mapped_column(server_default="0")
    seconds: Mapped[float | None]

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class InvestigationEvidence(Base):
    """A copy of each record that the AI could use, so an old report still makes
    sense after Jira or GitHub has changed."""

    __tablename__ = "investigation_evidence"
    __table_args__ = (UniqueConstraint("investigation_id", "evidence_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    investigation_id: Mapped[int] = mapped_column(
        ForeignKey("investigations.id", ondelete="CASCADE")
    )
    evidence_id: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(20))
    record_type: Mapped[str] = mapped_column(String(50))
    record_id: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    # A part of a document has no web page, and we do not know when it was written.
    url: Mapped[str | None] = mapped_column(Text)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Decision(Base):
    """Something the team decided. A row exists only after a lead approved it."""

    __tablename__ = "project_memory"
    __table_args__ = (UniqueConstraint("project_id", "text"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE")
    )
    text: Mapped[str] = mapped_column(Text)
    # Where it was decided, for example "notes.md, 4 December 2026".
    source: Mapped[str] = mapped_column(Text)
    # The decision stays when the user who approved it is deleted.
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ActionRequest(Base):
    """A Jira task drafted by the AI. It is in Jira only after a lead approved it."""

    __tablename__ = "action_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'created', 'unclear', 'cancelled')",
            name="status_known",
        ),
        # One suggestion of a report gives one task, whoever clicks on it.
        Index(
            "uq_action_requests_suggestion",
            "investigation_id",
            "step_number",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    # Which suggested next step of which report this came from.
    investigation_id: Mapped[int | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL")
    )
    step_number: Mapped[int]
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    # "unclear" means that Jira may have created the task, but its answer was lost.
    status: Mapped[str] = mapped_column(String(20), server_default="pending")
    # Goes up with every change. A click on an old version of the page is refused.
    version: Mapped[int] = mapped_column(server_default="1")
    # Also written on the Jira task, so that we can find it if the answer is lost.
    label: Mapped[str] = mapped_column(String(40), unique=True)
    # True once we have tried to create it. Then we search Jira before trying again.
    tried: Mapped[bool] = mapped_column(server_default="false")
    error: Mapped[str | None] = mapped_column(Text)
    jira_key: Mapped[str | None] = mapped_column(String(50))
    requested_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AuditLog(Base):
    """Who did what, and when. The database refuses to change or delete a row.

    The IDs are plain numbers and the email is a copy, so the history stays complete
    when a user or a project is deleted."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(index=True)
    action_request_id: Mapped[int] = mapped_column(index=True)
    # Empty if the app did it by itself, for example after a restart.
    user_id: Mapped[int | None]
    user_email: Mapped[str | None] = mapped_column(String(254))
    event: Mapped[str] = mapped_column(String(20))
    # The text at that moment.
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    jira_key: Mapped[str | None] = mapped_column(String(50))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
