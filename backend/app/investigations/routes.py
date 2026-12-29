from datetime import UTC, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, select

from app.auth.dependencies import CurrentUser
from app.config import settings
from app.db.models import Investigation, InvestigationEvidence
from app.db.session import DbSession
from app.investigations.evidence import Evidence
from app.investigations.jobs import list_earlier, run_investigation
from app.investigations.verify import Report
from app.projects.access import ProjectAccess

router = APIRouter(
    prefix="/projects/{project_id}/investigations", tags=["investigations"]
)
HISTORY_LENGTH = 50
EARLIER_SHOWN = 20

LocalTime = Annotated[
    datetime, AfterValidator(lambda time: time.astimezone(ZoneInfo(settings.time_zone)))
]


class NewInvestigation(BaseModel):
    question: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=3,
            max_length=500,
            pattern=r"^[^\x00]*$",  # PostgreSQL cannot save this character
        ),
    ]

    # The report that this question continues. Empty for a new conversation.
    follows_id: int | None = None


class InvestigationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    follows_id: int | None
    question: str
    status: str
    created_at: LocalTime


class EarlierOut(BaseModel):
    id: int
    question: str
    answer: str
    created_at: LocalTime


class InvestigationOut(InvestigationSummary):
    step: str | None
    error: str | None
    report: Report | None
    model: str | None
    ai_calls: int
    tokens_in: int
    tokens_out: int
    seconds: float | None
    evidence: list[Evidence] = []
    # The questions before this one in the same conversation, oldest first.
    earlier: list[EarlierOut] = []


def find_investigation(
    db: DbSession, project_id: int, investigation_id: int
) -> Investigation:
    investigation = db.scalar(
        select(Investigation).where(
            Investigation.id == investigation_id,
            # Without this line, a user could read reports of other projects.
            Investigation.project_id == project_id,
        )
    )
    if investigation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    return investigation


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def start_investigation(
    new: NewInvestigation,
    access: ProjectAccess,
    user: CurrentUser,
    db: DbSession,
    background: BackgroundTasks,
) -> InvestigationSummary:
    project, _ = access
    asked_today = db.scalar(
        select(func.count())
        .select_from(Investigation)
        .where(
            Investigation.user_id == user.id,
            Investigation.created_at > datetime.now(UTC) - timedelta(days=1),
        )
    )
    if asked_today >= settings.daily_questions:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"You can ask {settings.daily_questions} questions in 24 hours. "
            "Please try again later.",
        )
    if new.follows_id is not None:
        followed = find_investigation(db, project.id, new.follows_id)
        if followed.report is None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "That question has no answer yet, so nothing can follow it.",
            )
    investigation = Investigation(
        project_id=project.id,
        user_id=user.id,
        follows_id=new.follows_id,
        question=new.question,
    )
    db.add(investigation)
    db.commit()
    output = InvestigationSummary.model_validate(investigation)
    # The job runs after this answer is sent. Give the connection back first.
    db.close()
    background.add_task(run_investigation, output.id)
    return output


@router.get("")
def list_investigations(
    access: ProjectAccess, db: DbSession
) -> list[InvestigationSummary]:
    project, _ = access
    rows = db.scalars(
        select(Investigation)
        .where(Investigation.project_id == project.id)
        .order_by(Investigation.id.desc())
        .limit(HISTORY_LENGTH)
    )
    return [InvestigationSummary.model_validate(row) for row in rows]


@router.get("/{investigation_id}")
def get_investigation(
    investigation_id: int, access: ProjectAccess, db: DbSession
) -> InvestigationOut:
    project, _ = access
    investigation = find_investigation(db, project.id, investigation_id)
    output = InvestigationOut.model_validate(investigation)
    rows = db.scalars(
        select(InvestigationEvidence)
        .where(InvestigationEvidence.investigation_id == investigation.id)
        .order_by(InvestigationEvidence.id)
    )
    output.evidence = [
        Evidence.model_validate(row, from_attributes=True) for row in rows
    ]
    output.earlier = [
        EarlierOut(
            id=item.id,
            question=item.question,
            answer=item.report["answer"],
            created_at=item.created_at,
        )
        for item in list_earlier(db, investigation, EARLIER_SHOWN)
    ]
    return output
