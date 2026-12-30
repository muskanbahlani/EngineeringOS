"""Turns Jira, GitHub, Slack and document texts into numbered evidence for the AI.

Each piece gets an ID such as E1. The AI must use these IDs as proof, and our own
code can check them.
"""

import re
from collections import Counter
from datetime import UTC, date, datetime, tzinfo

from pydantic import BaseModel

from app.connectors.models import Commit, Issue, PullRequest, Record, SlackThread
from app.dashboard.service import Dashboard
from app.db.models import Decision
from app.documents.search import Passage

# Limits, so that a very large project cannot make a very large bill.
MAX_TASKS = 200
MAX_PULL_REQUESTS = 50
MAX_DESCRIPTION = 1500
MAX_CONVERSATION = 3000  # one Slack thread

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
    limits = {"issue": MAX_TASKS, "pull_request": MAX_PULL_REQUESTS}
    for name, records, limit in (
        ("tasks", dashboard.tasks.records, MAX_TASKS),
        ("open pull requests", dashboard.pull_requests.records, MAX_PULL_REQUESTS),
    ):
        if len(records) > limit:
            notes.append(f"The AI read only {limit} of the {len(records)} {name}.")

    chosen, counts = [], Counter()
    for item in describe_records(dashboard):
        kind = item[0].record_type
        counts[kind] += 1
        if counts[kind] <= limits.get(kind, counts[kind]):
            chosen.append(item)
    evidence = [
        Evidence(
            evidence_id=f"E{number}",
            source=record.source,
            record_type=record.record_type,
            record_id=record.record_id,
            title=title,
            content=content,
            url=record.url,
            source_updated_at=record.source_updated_at,
            fetched_at=record.fetched_at,
        )
        for number, (record, title, content) in enumerate(chosen, start=1)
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


def describe_records(dashboard: Dashboard) -> list[tuple[Record, str, str]]:
    """Every record with its title and its content, as text that is safe to send."""
    # Unfinished tasks explain a delay better, so they come first.
    issues = sorted(
        dashboard.tasks.records, key=lambda issue: issue.details.status_group == "done"
    )
    blocks: dict[str, list[str]] = {}
    for issue in issues:
        for blocker in issue.details.blocked_by:
            blocks.setdefault(blocker.key, []).append(issue.record_id)
    described: list[tuple[Record, str]] = [
        *((issue, describe_issue(issue, blocks, dashboard.today)) for issue in issues),
        *((pull, describe_pull(pull)) for pull in dashboard.pull_requests.records),
        *((commit, describe_commit(commit)) for commit in dashboard.commits.records),
    ]
    return [
        (record, hide_private(record.title), hide_private(content))
        for record, content in described
    ]


def decisions_as_evidence(decisions: list[Decision], first: int) -> list[Evidence]:
    """Saved decisions, which a person has approved. "first" is the first number."""
    return [
        Evidence(
            evidence_id=f"E{number}",
            source="memory",
            record_type="decision",
            record_id=f"Saved decision {decision.id}",
            title=hide_private(f"Decided in: {decision.source}"),
            content=hide_private(decision.text),
            url=None,
            source_updated_at=decision.created_at,
            fetched_at=datetime.now(UTC),
        )
        for number, decision in enumerate(decisions, start=first)
    ]


def threads_as_evidence(
    threads: list[SlackThread], first: int, time_zone: tzinfo | None
) -> list[Evidence]:
    """Slack conversations. "first" is the first number."""
    evidence = []
    for number, thread in enumerate(threads, start=first):
        started_at = thread.details.messages[0].sent_at.astimezone(time_zone)
        evidence.append(
            Evidence(
                evidence_id=f"E{number}",
                source=thread.source,
                record_type=thread.record_type,
                record_id=f"Slack message of {show_time(started_at)}",
                title=hide_private(thread.title)[:200],
                content=describe_thread(thread, time_zone),
                url=thread.url,
                source_updated_at=thread.source_updated_at,
                fetched_at=thread.fetched_at,
            )
        )
    return evidence


def describe_thread(thread: SlackThread, time_zone: tzinfo | None) -> str:
    lines = [
        f"{show_time(message.sent_at.astimezone(time_zone))}, {message.author}: "
        + message.text
        for message in thread.details.messages
    ]
    text = hide_private("\n".join(lines))
    if len(text) <= MAX_CONVERSATION:
        return text
    # The question is at the start and the result is at the end, so cut the middle.
    half = MAX_CONVERSATION // 2
    return f"{text[:half]}\n[some text was left out here]\n{text[-half:]}"


def show_time(time: datetime) -> str:
    return f"{time.day} {time:%B %Y, %H:%M}"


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
