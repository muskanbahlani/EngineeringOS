import logging
import uuid
from datetime import datetime
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.actions.service import change, create_approved_task, found, write_log
from app.actions.writer import MAX_DESCRIPTION, MAX_TITLE, write_draft
from app.auth.dependencies import CurrentUser
from app.config import settings
from app.connectors.http import SourceError
from app.connectors.jira import find_issue_by_label, issue_url
from app.db.models import (
    ActionRequest,
    AuditLog,
    Investigation,
    InvestigationEvidence,
    Project,
    ProjectMember,
    User,
)
from app.db.session import DbSession
from app.investigations.evidence import Evidence
from app.investigations.limits import check_app_limit, since_yesterday
from app.investigations.verify import Report
from app.projects.access import ProjectAccess

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects/{project_id}/actions", tags=["actions"])
LIST_LENGTH = 50

LocalTime = Annotated[
    datetime, AfterValidator(lambda time: time.astimezone(ZoneInfo(settings.time_zone)))
]


class ChosenStep(BaseModel):
    """Names a suggested next step. We read its words from the saved report."""

    investigation_id: int
    number: int  # its place in the report, from 0


class Text(BaseModel):
    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=3,
            max_length=MAX_TITLE,
            pattern=r"^[^\x00-\x1f\x7f]*$",  # Jira wants one line
        ),
    ]
    description: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=3,
            max_length=MAX_DESCRIPTION,
            pattern=r"^[^\x00]*$",  # PostgreSQL cannot save this character
        ),
    ]
    # The version that the user saw. If it is old, nothing happens.
    version: int


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event: str
    user_email: str | None
    title: str
    description: str
    jira_key: str | None
    note: str | None
    created_at: LocalTime


class ActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: str
    version: int
    label: str
    error: str | None
    jira_key: str | None
    jira_url: str | None = None
    created_at: LocalTime
    history: list[EventOut] = []


def need_role(membership: ProjectMember, *roles: str) -> None:
    if membership.role not in roles:
        who = "a lead" if roles == ("lead",) else "a member or a lead"
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Only {who} can do this.")


def find_action(db: DbSession, project: Project, action_id: int) -> ActionRequest:
    action = db.scalar(
        select(ActionRequest).where(
            ActionRequest.id == action_id, ActionRequest.project_id == project.id
        )
    )
    if action is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Draft not found")
    return action


def to_output(db: DbSession, actions: list[ActionRequest]) -> list[ActionOut]:
    events: dict[int, list[EventOut]] = {action.id: [] for action in actions}
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.action_request_id.in_(events))
        .order_by(AuditLog.id)
    )
    for row in rows:
        events[row.action_request_id].append(EventOut.model_validate(row))
    output = []
    for action in actions:
        item = ActionOut.model_validate(action)
        item.history = events[action.id]
        item.jira_url = action.jira_key and issue_url(action.jira_key, settings)
        output.append(item)
    return output


def changed(db: DbSession, action: ActionRequest | None) -> ActionOut:
    if action is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Nothing was done, because someone changed or approved this draft a moment "
            "ago. Look at it again.",
        )
    return to_output(db, [action])[0]


@router.get("")
def list_actions(access: ProjectAccess, db: DbSession) -> list[ActionOut]:
    project, _ = access
    actions = db.scalars(
        select(ActionRequest)
        .where(ActionRequest.project_id == project.id)
        .order_by(ActionRequest.id.desc())
        .limit(LIST_LENGTH)
    )
    return to_output(db, list(actions))


@router.post("", status_code=status.HTTP_201_CREATED)
def draft_action(
    chosen: ChosenStep,
    access: ProjectAccess,
    user: CurrentUser,
    db: DbSession,
    response: Response,
) -> ActionOut:
    """Let the AI write a draft. Nothing goes to Jira here."""
    project, membership = access
    need_role(membership, "member", "lead")
    if not project.jira_project_key:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This project is not connected to Jira."
        )
    saved = db.scalar(
        select(Investigation.report).where(
            Investigation.id == chosen.investigation_id,
            Investigation.project_id == project.id,
        )
    )
    steps = Report.model_validate(saved).next_steps if saved else []
    if not 0 <= chosen.number < len(steps):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Suggestion not found")
    step = steps[chosen.number]

    same_step = select(ActionRequest).where(
        ActionRequest.investigation_id == chosen.investigation_id,
        ActionRequest.step_number == chosen.number,
        ActionRequest.status != "cancelled",
    )
    if existing := db.scalar(same_step):
        response.status_code = status.HTTP_200_OK
        return to_output(db, [existing])[0]

    check_daily_limit(db, user)
    rows = db.scalars(
        select(InvestigationEvidence)
        .where(
            InvestigationEvidence.investigation_id == chosen.investigation_id,
            InvestigationEvidence.evidence_id.in_(step.evidence_ids),
        )
        .order_by(InvestigationEvidence.id)
    )
    evidence = [Evidence.model_validate(row, from_attributes=True) for row in rows]
    project_id, project_key = project.id, project.jira_project_key
    # The AI is slow, so give the connection back while we wait.
    db.expunge(user)
    db.close()
    draft = write_draft(step, evidence, project_key, settings)

    action = ActionRequest(
        project_id=project_id,
        investigation_id=chosen.investigation_id,
        step_number=chosen.number,
        title=draft.title,
        description=draft.description,
        label=f"eos-{uuid.uuid4().hex[:16]}",
        requested_by=user.id,
    )
    db.add(action)
    try:
        db.flush()
    except IntegrityError:
        # Someone else drafted the same step while the AI was writing.
        db.rollback()
        existing = db.scalar(same_step)
        if existing is None:
            raise
        response.status_code = status.HTTP_200_OK
        return to_output(db, [existing])[0]
    write_log(db, action, user, "drafted")
    db.commit()
    return to_output(db, [action])[0]


def check_daily_limit(db: DbSession, user: User) -> None:
    """Each draft costs one AI call, so it has the same limit as questions."""
    today = db.scalar(
        select(func.count()).where(
            ActionRequest.requested_by == user.id, since_yesterday(ActionRequest)
        )
    )
    if today >= settings.daily_questions:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"You can make {settings.daily_questions} drafts in 24 hours. "
            "Please try again later.",
        )
    check_app_limit(db)


@router.put("/{action_id}")
def edit_action(
    action_id: int, new: Text, access: ProjectAccess, user: CurrentUser, db: DbSession
) -> ActionOut:
    project, membership = access
    need_role(membership, "member", "lead")
    action = find_action(db, project, action_id)
    values = {"title": new.title, "description": new.description}
    return changed(
        db,
        change(
            db,
            action.id,
            user,
            "edited",
            expect="pending",
            version=new.version,
            **values,
        ),
    )


@router.post("/{action_id}/approve")
def approve_action(
    action_id: int, new: Text, access: ProjectAccess, user: CurrentUser, db: DbSession
) -> ActionOut:
    """Create the task with exactly the text that the lead saw and sent."""
    project, membership = access
    need_role(membership, "lead")
    action = find_action(db, project, action_id)
    tried_before = action.tried
    # Only one click can move it from "pending" to "running".
    action = change(
        db,
        action.id,
        user,
        "approved",
        expect="pending",
        version=new.version,
        title=new.title,
        description=new.description,
        status="running",
        tried=True,
        error=None,
    )
    if action is None:
        return changed(db, None)
    project_key = project.jira_project_key or ""
    # Load the rows, then give the connection back while we wait for Jira.
    db.refresh(action)
    db.refresh(user)
    db.expunge_all()
    db.close()
    try:
        result = create_approved_task(action, tried_before, project_key, settings)
    except Exception:
        # Whatever happens, do not claim to know what Jira did.
        logger.exception("Creating the task of request %d failed", action_id)
        error = "Something went wrong in the app. Look at its logs."
        result = {"event": "unclear", "status": "unclear", "error": error}
    return save_result(db, action_id, user, "running", result)


def save_result(
    db: DbSession, action_id: int, user: User, expect: str, result: dict[str, Any]
) -> ActionOut:
    values = {"note": result.get("error"), **result}
    return changed(
        db, change(db, action_id, user, values.pop("event"), expect=expect, **values)
    )


@router.post("/{action_id}/check")
def check_action(
    action_id: int, access: ProjectAccess, user: CurrentUser, db: DbSession
) -> ActionOut:
    """The answer of Jira was lost. Look for the task by its label."""
    project, membership = access
    need_role(membership, "lead")
    action = find_action(db, project, action_id)
    key = look_once(project, action)
    if key is None:
        return to_output(db, [action])[0]
    return save_found(db, action, user, key)


@router.post("/{action_id}/reopen")
def reopen_action(
    action_id: int, access: ProjectAccess, user: CurrentUser, db: DbSession
) -> ActionOut:
    """A lead looked in Jira, and says that the task is not there."""
    project, membership = access
    need_role(membership, "lead")
    action = find_action(db, project, action_id)
    if key := look_once(project, action):
        return save_found(db, action, user, key)
    return changed(
        db,
        change(
            db,
            action.id,
            user,
            "reopened",
            expect="unclear",
            status="pending",
            error=None,
        ),
    )


def look_once(project: Project, action: ActionRequest) -> str | None:
    if action.status != "unclear":
        return None
    try:
        return find_issue_by_label(
            project.jira_project_key or "", action.label, settings
        )
    except SourceError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


def save_found(db: DbSession, action: ActionRequest, user: User, key: str) -> ActionOut:
    return save_result(db, action.id, user, "unclear", found(key))


@router.post("/{action_id}/cancel")
def cancel_action(
    action_id: int, access: ProjectAccess, user: CurrentUser, db: DbSession
) -> ActionOut:
    """Throw a draft away. The history stays."""
    project, membership = access
    need_role(membership, "member", "lead")
    action = find_action(db, project, action_id)
    return changed(
        db,
        change(db, action.id, user, "cancelled", expect="pending", status="cancelled"),
    )
