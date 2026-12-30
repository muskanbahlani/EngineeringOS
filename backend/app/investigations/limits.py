"""Limits on the use of the AI, so that nobody can cause a surprise bill or use up the
free limit for everyone."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import case, func, select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import ActionRequest, Investigation, User
from app.investigations.workflow import MAX_AI_CALLS

UNFINISHED = ("queued", "running")
MAX_UNFINISHED = 3  # questions of one user at the same time
LOCK_NUMBER = 8001  # any number that nothing else in this app uses


def refuse(message: str) -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)


def check_question_limits(db: Session, user: User) -> None:
    """Call this just before a new question is saved, in the same transaction."""
    # One new question at a time, so that many clicks at once cannot all pass the check
    # before the first one is counted. PostgreSQL opens the lock after the commit.
    db.execute(text("SELECT pg_advisory_xact_lock(:number)"), {"number": LOCK_NUMBER})
    mine = Investigation.user_id == user.id
    asked = db.scalar(select(func.count()).where(mine, since_yesterday(Investigation)))
    if asked >= settings.daily_questions:
        raise refuse(
            f"You can ask {settings.daily_questions} questions in 24 hours. "
            "Please try again later."
        )
    waiting = db.scalar(
        select(func.count()).where(mine, Investigation.status.in_(UNFINISHED))
    )
    if waiting >= MAX_UNFINISHED:
        raise refuse(
            f"{waiting} of your questions are not answered yet. Please wait for one of "
            "them."
        )
    check_app_limit(db)


def check_app_limit(db: Session) -> None:
    """The AI calls of all users together."""
    # We do not know yet how many calls an unfinished question needs, so count the most.
    calls = case(
        (Investigation.status.in_(UNFINISHED), MAX_AI_CALLS),
        else_=Investigation.ai_calls,
    )
    for_questions = db.scalar(
        select(func.coalesce(func.sum(calls), 0)).where(since_yesterday(Investigation))
    )
    # Each draft of a Jira task is one call.
    for_drafts = db.scalar(select(func.count()).where(since_yesterday(ActionRequest)))
    if for_questions + for_drafts >= settings.daily_ai_calls:
        raise refuse(
            "This app has used all its AI calls for the last 24 hours. "
            "Please try again later."
        )


def since_yesterday(table: type[Investigation] | type[ActionRequest]):
    return table.created_at > datetime.now(UTC) - timedelta(days=1)
