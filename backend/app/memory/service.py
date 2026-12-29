"""Project memory: decisions that a person has approved.

The AI can only suggest a decision. Nothing gets in here until a lead approves it,
because a wrong "fact" would spoil every later answer.
"""

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Decision, Project

# The AI reads all of them with every question, so keep the list short.
MAX_DECISIONS = 30


class MemoryRefused(Exception):
    """The message says why, for the user."""


def list_decisions(db: Session, project_id: int) -> list[Decision]:
    """The newest one comes first."""
    query = select(Decision).where(Decision.project_id == project_id)
    return list(db.scalars(query.order_by(Decision.id.desc())))


def save_decision(
    db: Session, project_id: int, user_id: int, text: str, source: str
) -> Decision:
    # Lock the project, so that two clicks at once cannot pass the limit together.
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    count = select(func.count()).where(Decision.project_id == project_id)
    if db.scalar(count) >= MAX_DECISIONS:
        raise MemoryRefused(
            f"A project can have {MAX_DECISIONS} saved decisions. Delete an old one "
            "first."
        )
    decision = db.scalar(
        insert(Decision)
        .values(project_id=project_id, text=text, source=source, approved_by=user_id)
        .on_conflict_do_nothing()
        .returning(Decision)
    )
    if decision is None:
        raise MemoryRefused("This decision is already saved.")
    db.commit()
    return decision
