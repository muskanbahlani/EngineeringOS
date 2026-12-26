"""Reads Jira and GitHub live and puts the results together.

If one source fails, the others are still shown.
"""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from app.config import Settings
from app.connectors.github import fetch_open_pull_requests, fetch_recent_commits
from app.connectors.http import SourceError
from app.connectors.jira import fetch_issues
from app.connectors.models import Commit, Issue, PullRequest, Record
from app.dashboard.facts import (
    PullRequestFacts,
    TaskFacts,
    count_pull_requests,
    count_tasks,
)
from app.db.models import Project

logger = logging.getLogger(__name__)


class Section[R: Record](BaseModel):
    # "skipped" is used only by the AI report, for a source that it does not need.
    state: Literal["ok", "failed", "not_connected", "skipped"]
    message: str | None = None  # why it failed
    records: list[R] = []


class Dashboard(BaseModel):
    today: date  # "overdue" was worked out for this day
    fetched_at: datetime
    tasks: Section[Issue]
    pull_requests: Section[PullRequest]
    commits: Section[Commit]
    # None when the source could not be read. That is not the same as zero.
    task_facts: TaskFacts | None
    pull_request_facts: PullRequestFacts | None


def read_section[R: Record](
    name: str, connected: bool, fetch: Callable[[], list[R]]
) -> Section[R]:
    if not connected:
        return Section(state="not_connected")
    try:
        return Section(state="ok", records=fetch())
    except SourceError as error:
        message = str(error)
    except (AttributeError, LookupError, TypeError, ValueError):
        # The answer did not have the shape we expect. The log has the details.
        logger.exception("Could not understand the answer from %s", name)
        message = f"{name} sent an answer that this app does not understand."
    return Section(state="failed", message=message)


def build_dashboard(project: Project, settings: Settings) -> Dashboard:
    jira_key, repo = project.jira_project_key, project.github_repo
    # Read all three at the same time, so the page is only as slow as the slowest.
    with ThreadPoolExecutor(max_workers=3) as pool:
        reading_tasks = pool.submit(
            read_section,
            "Jira",
            bool(jira_key),
            lambda: fetch_issues(jira_key, settings),
        )
        reading_pulls = pool.submit(
            read_section,
            "GitHub",
            bool(repo),
            lambda: fetch_open_pull_requests(repo, jira_key, settings),
        )
        reading_commits = pool.submit(
            read_section,
            "GitHub",
            bool(repo),
            lambda: fetch_recent_commits(repo, settings),
        )
    tasks, pulls = reading_tasks.result(), reading_pulls.result()

    now = datetime.now(ZoneInfo(settings.time_zone))
    return Dashboard(
        today=now.date(),
        fetched_at=now,
        tasks=tasks,
        pull_requests=pulls,
        commits=reading_commits.result(),
        task_facts=(
            count_tasks(tasks.records, now.date()) if tasks.state == "ok" else None
        ),
        pull_request_facts=(
            count_pull_requests(pulls.records) if pulls.state == "ok" else None
        ),
    )
