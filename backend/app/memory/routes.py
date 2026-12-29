from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, status
from pydantic import AfterValidator, BaseModel, StringConstraints
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.config import settings
from app.db.models import Decision, Investigation, ProjectMember, User
from app.db.session import DbSession
from app.investigations.verify import Report
from app.memory.service import MemoryRefused, list_decisions, save_decision
from app.projects.access import ProjectAccess

router = APIRouter(prefix="/projects/{project_id}/decisions", tags=["memory"])

LocalTime = Annotated[
    datetime, AfterValidator(lambda time: time.astimezone(ZoneInfo(settings.time_zone)))
]


def text_between(shortest: int, longest: int) -> StringConstraints:
    return StringConstraints(
        strip_whitespace=True,
        min_length=shortest,
        max_length=longest,
        pattern=r"^[^\x00]*$",  # PostgreSQL cannot save this character
    )


class NewDecision(BaseModel):
    text: Annotated[str, text_between(3, 500)]
    # Where it was decided, for example "Call with the Data Lead, 20 December 2026".
    source: Annotated[str, text_between(3, 200)]


class Suggestion(BaseModel):
    """Names a suggestion of the AI. We read its words from the saved report, so
    nobody can pass off other words as checked by the AI."""

    investigation_id: int
    number: int  # its place in the report, from 0


class DecisionOut(BaseModel):
    id: int
    text: str
    source: str
    approved_by: str | None
    created_at: LocalTime


def leads_only(membership: ProjectMember) -> None:
    if membership.role != "lead":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only a lead can change the saved decisions."
        )


def save(
    db: DbSession, project_id: int, user: User, text: str, source: str
) -> DecisionOut:
    try:
        decision = save_decision(db, project_id, user.id, text, source)
    except MemoryRefused as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    return to_output(decision, user.email)


def to_output(decision: Decision, email: str | None) -> DecisionOut:
    return DecisionOut(
        id=decision.id,
        text=decision.text,
        source=decision.source,
        approved_by=email,
        created_at=decision.created_at,
    )


@router.get("")
def show_decisions(access: ProjectAccess, db: DbSession) -> list[DecisionOut]:
    project, _ = access
    decisions = list_decisions(db, project.id)
    ids = {decision.approved_by for decision in decisions}
    users = db.execute(select(User.id, User.email).where(User.id.in_(ids)))
    emails = {user_id: email for user_id, email in users}
    return [to_output(item, emails.get(item.approved_by)) for item in decisions]


@router.post("", status_code=status.HTTP_201_CREATED)
def add_decision(
    new: NewDecision, access: ProjectAccess, user: CurrentUser, db: DbSession
) -> DecisionOut:
    """A person writes a decision."""
    project, membership = access
    leads_only(membership)
    return save(db, project.id, user, new.text, new.source)


@router.post("/approve", status_code=status.HTTP_201_CREATED)
def approve_suggestion(
    chosen: Suggestion, access: ProjectAccess, user: CurrentUser, db: DbSession
) -> DecisionOut:
    """A person approves a decision that the AI found."""
    project, membership = access
    leads_only(membership)
    saved = db.scalar(
        select(Investigation.report).where(
            Investigation.id == chosen.investigation_id,
            Investigation.project_id == project.id,
        )
    )
    suggestions = Report.model_validate(saved).decisions if saved else []
    if not 0 <= chosen.number < len(suggestions):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Suggestion not found")
    suggestion = suggestions[chosen.number]
    return save(db, project.id, user, suggestion.text, suggestion.source)


@router.delete("/{decision_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_decision(decision_id: int, access: ProjectAccess, db: DbSession) -> None:
    """Old reports keep a copy of the decisions they used."""
    project, membership = access
    leads_only(membership)
    decision = db.scalar(
        select(Decision).where(
            Decision.id == decision_id, Decision.project_id == project.id
        )
    )
    if decision is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Decision not found")
    db.delete(decision)
    db.commit()
