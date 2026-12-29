"""Creates a Jira task, once, after a lead has approved it.

The status of a request moves like this:

    pending --approve--> running --> created
       ^                    |------> pending   (Jira said no, so nothing was created)
       |                    '------> unclear   (the answer of Jira was lost)
       '---- a lead looked in Jira and it is not there ----'
"""

import logging
import time
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.connectors.http import SourceError, UnclearError
from app.connectors.jira import create_issue, find_issue_by_label
from app.db.models import ActionRequest, AuditLog, User
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)

# A new task may take a moment to appear in the search of Jira.
SEARCH_WAITS = (1, 3, 5)  # seconds before each look


def change(
    db: Session,
    action_id: int,
    user: User | None,
    event: str,
    *,
    expect: str,
    version: int | None = None,
    note: str | None = None,
    **values: Any,
) -> ActionRequest | None:
    """Change a request and write it in the audit log, both or neither.

    It is one database step that works only from the expected status. If two people
    click at once, PostgreSQL lets one of them through, and the other one gets None."""
    query = update(ActionRequest).where(
        ActionRequest.id == action_id, ActionRequest.status == expect
    )
    if version is not None:
        query = query.where(ActionRequest.version == version)
    action = db.scalar(
        query.values(version=ActionRequest.version + 1, **values)
        .returning(ActionRequest)
        .execution_options(populate_existing=True)
    )
    if action is not None:
        write_log(db, action, user, event, note)
    db.commit()
    return action


def write_log(
    db: Session,
    action: ActionRequest,
    user: User | None,
    event: str,
    note: str | None = None,
) -> None:
    db.add(
        AuditLog(
            project_id=action.project_id,
            action_request_id=action.id,
            user_id=user and user.id,
            user_email=user and user.email,
            event=event,
            title=action.title,
            description=action.description,
            jira_key=action.jira_key,
            note=note,
        )
    )


def create_approved_task(
    action: ActionRequest, tried_before: bool, project_key: str, settings: Settings
) -> dict[str, Any]:
    """Talk to Jira, and return how the request must change. This is slow, so it
    holds no database connection."""
    try:
        # An earlier try may have worked after all.
        key = tried_before and find_issue_by_label(project_key, action.label, settings)
    except SourceError as error:
        # Nothing was sent now, but we cannot tell what happened the last time.
        return {
            "event": "unclear",
            "status": "unclear",
            "error": f"We could not look in Jira for an earlier try. {error}",
        }
    if key:
        return found(key)
    try:
        key = create_issue(
            project_key, action.title, action.description, action.label, settings
        )
    except UnclearError as error:
        logger.warning("The answer of Jira was lost for %s: %s", action.label, error)
        if key := look_for_task(project_key, action.label, settings):
            return found(key)
        # "Try again later" is wrong advice here: a new try could make a second task.
        reason = str(error).removesuffix(" Try again later.")
        return {"event": "unclear", "status": "unclear", "error": reason}
    except SourceError as error:
        return {"event": "not_created", "status": "pending", "error": str(error)}
    return {"event": "created", "status": "created", "jira_key": key, "error": None}


def found(key: str) -> dict[str, Any]:
    note = "The answer of Jira was lost, but the task was found by its label."
    return {
        "event": "created",
        "status": "created",
        "jira_key": key,
        "error": None,
        "note": note,
    }


def look_for_task(project_key: str, label: str, settings: Settings) -> str | None:
    for wait in SEARCH_WAITS:
        time.sleep(wait)
        try:
            if key := find_issue_by_label(project_key, label, settings):
                return key
        except SourceError as error:
            logger.warning("Could not look for %s in Jira: %s", label, error)
    return None


def mark_unfinished_as_unclear() -> None:
    """The app stopped while it was creating a task, so nobody knows if it exists."""
    error = "The app was restarted while it was creating the task."
    with SessionLocal() as db:
        ids = db.scalars(
            select(ActionRequest.id).where(ActionRequest.status == "running")
        ).all()
        for action_id in ids:
            change(
                db,
                action_id,
                None,
                "unclear",
                expect="running",
                note=error,
                status="unclear",
                error=error,
            )
