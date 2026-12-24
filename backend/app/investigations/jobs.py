"""Runs an investigation in the background and saves the result."""

import logging

from sqlalchemy import update

from app.config import settings
from app.db.models import Investigation, InvestigationEvidence, Project
from app.db.session import SessionLocal
from app.investigations.workflow import Result, investigate

logger = logging.getLogger(__name__)


def run_investigation(investigation_id: int) -> None:
    with SessionLocal() as db:
        investigation = db.get_one(Investigation, investigation_id)
        question = investigation.question
        investigation.status = "running"
        db.commit()
        project = db.get_one(Project, investigation.project_id)
        db.expunge(project)  # so we can still use it after the session is closed

    # The slow part. It holds no database connection.
    try:
        result = investigate(
            project,
            question,
            settings,
            on_step=lambda step: save_step(investigation_id, step),
        )
        save_result(investigation_id, result)
    except Exception:
        # Whatever happens, never leave the page waiting for a job that has stopped.
        logger.exception("Investigation %d failed", investigation_id)
        error = "Something went wrong in the app. Look at its logs."
        save_result(investigation_id, Result(status="failed", error=error))


def save_step(investigation_id: int, step: str) -> None:
    """The page shows this while the user waits."""
    with SessionLocal() as db:
        db.get_one(Investigation, investigation_id).step = step
        db.commit()


def save_result(investigation_id: int, result: Result) -> None:
    with SessionLocal() as db:
        investigation = db.get_one(Investigation, investigation_id)
        investigation.report = result.report and result.report.model_dump()
        for name in (
            "status",
            "error",
            "model",
            "ai_calls",
            "tokens_in",
            "tokens_out",
            "seconds",
        ):
            setattr(investigation, name, getattr(result, name))
        for item in result.evidence:
            db.add(
                InvestigationEvidence(
                    investigation_id=investigation_id, **item.model_dump()
                )
            )
        db.commit()


def fail_unfinished_jobs() -> None:
    with SessionLocal() as db:
        db.execute(
            update(Investigation)
            .where(Investigation.status.in_(["queued", "running"]))
            .values(status="failed", error="The app was restarted. Ask again.")
        )
        db.commit()
