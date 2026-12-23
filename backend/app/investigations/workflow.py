"""Answers one question: read, count, search the documents, ask the AI once, then
check its answer."""

import logging
import time
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.connectors.http import SourceError
from app.dashboard.service import Dashboard, build_dashboard
from app.db.models import Project
from app.investigations.ai import AiReply, ask_ai
from app.investigations.document_search import find_passages
from app.investigations.evidence import Evidence, collect_evidence
from app.investigations.prompts import INSTRUCTIONS, AiReport, build_data
from app.investigations.verify import Report, check_report, find_ids

logger = logging.getLogger(__name__)

MAX_AI_CALLS = 2  # one call, and one more if the answer has the wrong shape


class Result(BaseModel):
    status: Literal["done", "partial", "failed"]
    error: str | None = None
    report: Report | None = None
    evidence: list[Evidence] = []
    model: str | None = None
    ai_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0


def investigate(project: Project, question: str, settings: Settings) -> Result:
    started = time.monotonic()
    result = Result(status="failed")
    try:
        answer_question(project, question, settings, result)
    except SourceError as error:
        result.error = str(error)
    result.seconds = round(time.monotonic() - started, 1)
    return result


def answer_question(
    project: Project, question: str, settings: Settings, result: Result
) -> None:
    dashboard = build_dashboard(project, settings)
    found = find_passages(project, question, dashboard)
    result.evidence, notes = collect_evidence(dashboard, found.passages)
    missing = find_missing_data(dashboard) + notes
    if found.note:
        missing.append(found.note)
    if not result.evidence:
        # Without evidence the AI could only guess, so do not ask it.
        raise SourceError(" ".join(["There is no data to read.", *missing]))

    key = project.jira_project_key
    # All records we read, also those that were too many for the AI.
    known_ids = {
        record.record_id
        for section in (dashboard.tasks, dashboard.pull_requests)
        for record in section.records
    }
    if dashboard.tasks.state == "ok":
        # Only tasks: we read open pull requests, so a closed one can still exist.
        asked = {i for i in find_ids(question, key) if not i.startswith("#")}
        missing += [f"{i} was not found in Jira." for i in sorted(asked - known_ids)]

    # The evidence can also name other records, such as a merged pull request in a
    # commit message, or the task of a pull request while Jira is off.
    for item in result.evidence:
        known_ids |= find_ids(f"{item.title}\n{item.content}", key)

    result.model = settings.gemini_model
    data = build_data(question, dashboard, result.evidence, missing)
    draft = get_draft(data, settings, result)
    result.report = check_report(
        draft, result.evidence, known_ids, question, key, missing
    )
    if result.report.removed:
        logger.warning("Removed %d AI sentences", len(result.report.removed))
    sections = (dashboard.tasks, dashboard.pull_requests, dashboard.commits)
    is_partial = found.failed or any(s.state == "failed" for s in sections)
    result.status = "partial" if is_partial else "done"


def find_missing_data(dashboard: Dashboard) -> list[str]:
    missing = []
    for name, source, section in (
        ("Jira task", "Jira", dashboard.tasks),
        ("GitHub pull request", "GitHub", dashboard.pull_requests),
        ("GitHub commit", None, dashboard.commits),
    ):
        if section.state == "failed":
            missing.append(f"{name} data is missing. {section.message}")
        elif section.state == "not_connected" and source:
            missing.append(f"{source} is not connected to this project.")
    return missing


def get_draft(data: str, settings: Settings, result: Result) -> AiReport:
    schema = AiReport.model_json_schema()
    while result.ai_calls < MAX_AI_CALLS:
        result.ai_calls += 1
        reply: AiReply = ask_ai(INSTRUCTIONS, data, schema, settings)
        result.tokens_in += reply.tokens_in
        result.tokens_out += reply.tokens_out
        try:
            return AiReport.model_validate_json(reply.text)
        except ValidationError as error:
            logger.warning("The AI answer has the wrong shape: %s", error)
    raise SourceError("The AI did not give a usable answer. Try again.")
