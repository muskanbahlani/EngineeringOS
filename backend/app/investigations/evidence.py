"""Turns Jira, GitHub and document texts into numbered evidence for the AI.

Each piece gets an ID such as E1. The AI must use these IDs as proof, and our own
code can check them.
"""

import re
from datetime import date, datetime

from pydantic import BaseModel

from app.connectors.models import Commit, Issue, PullRequest, Record
from app.dashboard.service import Dashboard
from app.documents.search import Passage

# Limits, so that a very large project cannot make a very large bill.
MAX_TASKS = 200
MAX_PULL_REQUESTS = 50
MAX_DESCRIPTION = 1500

MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
DATE = re.compile(
    rf"\b(?:\d{{1,2}} {MONTH} \d{{4}}|{MONTH} \d{{1,2}}, \d{{4}}|\d{{4}}-\d\d-\d\d)\b"
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# Keys that people paste into tasks and documents by mistake. This finds only the
# common kinds.
SECRET = re.compile(
    r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"  # Amazon
    r"|\bgh[pousr]_\w{30,}|\bgithub_pat_\w{30,}"  # GitHub
    r"|\bAIza[\w-]{30,}"  # Google
    r"|\bATATT[\w=-]{30,}"  # Jira
    r"|\bsk[-_][\w-]{20,}|\bxox[abprs]-[\w-]{10,}"  # OpenAI, Stripe, Slack
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----[^-]*(?:-----END [A-Z ]*PRIVATE KEY-----)?"
)


class Evidence(BaseModel):
    evidence_id: str
    source: str
    record_type: str
    record_id: str
    title: str
    content: str
    url: str | None
    source_updated_at: datetime | None
    fetched_at: datetime


def collect_evidence(
    dashboard: Dashboard, passages: list[Passage]
) -> tuple[list[Evidence], list[str]]:
    """Return the evidence, and a note for everything that was left out."""
    notes = []
    # Unfinished tasks explain a delay better, so they come first.
    issues = sorted(
        dashboard.tasks.records, key=lambda issue: issue.details.status_group == "done"
    )
    pulls = dashboard.pull_requests.records
    for name, records, limit in (
        ("tasks", issues, MAX_TASKS),
        ("open pull requests", pulls, MAX_PULL_REQUESTS),
    ):
        if len(records) > limit:
            notes.append(f"The AI read only {limit} of the {len(records)} {name}.")

    blocks: dict[str, list[str]] = {}
    for issue in issues:
        for blocker in issue.details.blocked_by:
            blocks.setdefault(blocker.key, []).append(issue.record_id)

    described: list[tuple[Record, str]] = [
        *(
            (issue, describe_issue(issue, blocks, dashboard.today))
            for issue in issues[:MAX_TASKS]
        ),
        *((pull, describe_pull(pull)) for pull in pulls[:MAX_PULL_REQUESTS]),
        *((commit, describe_commit(commit)) for commit in dashboard.commits.records),
    ]
    evidence = [
        Evidence(
            evidence_id=f"E{number}",
            source=record.source,
            record_type=record.record_type,
            record_id=record.record_id,
            title=hide_private(record.title),
            content=hide_private(content),
            url=record.url,
            source_updated_at=record.source_updated_at,
            fetched_at=record.fetched_at,
        )
        for number, (record, content) in enumerate(described, start=1)
    ]
    evidence += [
        Evidence(
            evidence_id=f"E{number}",
            source="document",
            record_type="passage",
            record_id=name_passage(passage),
            title=hide_private(passage.about),
            content=hide_private(passage.text),
            url=None,
            source_updated_at=None,
            fetched_at=dashboard.fetched_at,
        )
        for number, passage in enumerate(passages, start=len(evidence) + 1)
    ]
    return evidence, notes


def describe_issue(issue: Issue, blocks: dict[str, list[str]], today: date) -> str:
    details = issue.details
    lines = [f"Status: {issue.status}", f"Owner: {details.owner or 'nobody'}"]
    if details.due_date:
        days_late = (today - details.due_date).days
        is_late = days_late > 0 and details.status_group != "done"
        late = f" ({days_late} days late)" if is_late else ""
        lines.append(f"Due date: {details.due_date}{late}")
    else:
        lines.append("Due date: none")
    if details.blocked_by:
        blockers = [f"{t.key} {t.title} [{t.status}]" for t in details.blocked_by]
        lines.append(f"Is blocked by: {', '.join(blockers)}")
    if issue.record_id in blocks:
        lines.append(f"Blocks: {', '.join(blocks[issue.record_id])}")
    if details.description:
        lines.append(f"Description: {details.description[:MAX_DESCRIPTION]}")
    return "\n".join(lines)


def describe_pull(pull: PullRequest) -> str:
    details = pull.details
    lines = [
        f"Status: open, {pull.status.replace('_', ' ')}",
        f"Opened on: {details.created_at.date()}",
        f"Linked tasks: {', '.join(details.linked_tasks) or 'no linked task found'}",
    ]
    if pull.status == "waiting_for_review":
        lines.append(f"People asked to review: {details.reviewers_asked or 'nobody'}")
    return "\n".join(lines)


def describe_commit(commit: Commit) -> str:
    return f"Merged code change from {commit.source_updated_at.date()}"


def name_passage(passage: Passage) -> str:
    page = f", page {passage.page}" if passage.page else ""
    return f"{passage.filename}{page}"


def find_date(text: str) -> str | None:
    """The first date in a text, for example "4 December 2026" or "2026-12-04"."""
    found = DATE.search(text)
    return found.group() if found else None


def hide_private(text: str) -> str:
    return EMAIL.sub("[email hidden]", SECRET.sub("[key hidden]", text))
