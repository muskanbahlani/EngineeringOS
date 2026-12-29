"""Follow-up questions: what was said before, and what changed since then.

Plain code compares the evidence of an earlier report with the live data, so the AI
does not have to find the differences, and cannot make one up.
"""

import re
from datetime import datetime

from pydantic import BaseModel

from app.dashboard.service import Dashboard
from app.investigations.evidence import (
    MAX_PULL_REQUESTS,
    MAX_TASKS,
    Evidence,
    describe_records,
)

MAX_EARLIER = 3  # how many earlier questions the AI gets
MAX_CHANGES = 40

DAYS_LATE = re.compile(r" \(\d+ days late\)")
# A task without these lines has none, so a new or lost line is a change.
MAY_BE_ABSENT = {"Is blocked by", "Blocks"}
KINDS = {
    "issue": "Jira tasks",
    "pull_request": "open pull requests",
    "commit": "code changes",
}


class Turn(BaseModel):
    """One earlier question of the conversation, with its answer."""

    question: str
    asked_at: datetime
    answer: str
    claims: list[str]
    evidence: list[Evidence]


def describe_turns(turns: list[Turn]) -> list[dict]:
    return [
        {
            "asked_on": show_date(turn.asked_at),
            "question": turn.question,
            "answer": turn.answer,
            "findings": turn.claims,
        }
        for turn in turns
    ]


def show_date(time: datetime) -> str:
    return f"{time.day} {time:%B %Y}"


def compare(turn: Turn, dashboard: Dashboard, number: int) -> Evidence:
    """Make one piece of evidence that lists what changed since an earlier answer."""
    old = {
        kind: {e.record_id: e for e in turn.evidence if e.record_type == kind}
        for kind in KINDS
    }
    new: dict[str, dict[str, tuple[str, str]]] = {kind: {} for kind in KINDS}
    for record, title, content in describe_records(dashboard):
        new[record.record_type][record.record_id] = (title, content)
    states = {
        "issue": dashboard.tasks.state,
        "pull_request": dashboard.pull_requests.state,
        "commit": dashboard.commits.state,
    }
    # Nothing in the earlier report can mean "there was none" or "we did not look".
    # We cannot tell them apart, so do not call everything new.
    can_compare = [kind for kind in KINDS if old[kind] and states[kind] == "ok"]

    changes: list[str] = []
    for kind in can_compare:
        changes += list_changes(kind, old[kind], new[kind])
    lines = changes[:MAX_CHANGES]
    if len(changes) > MAX_CHANGES:
        lines.append(f"There are {len(changes) - MAX_CHANGES} more changes.")
    if can_compare and not changes:
        names = ", ".join(KINDS[kind] for kind in can_compare)
        lines.append(f"Nothing changed in: {names}.")
    not_compared = [name for kind, name in KINDS.items() if kind not in can_compare]
    if not_compared:
        lines.append(f"Could not compare: {', '.join(not_compared)}.")

    # The time when the old data was read, in the time zone of the project.
    read_at = min((e.fetched_at for e in turn.evidence), default=turn.asked_at)
    read_at = read_at.astimezone(dashboard.fetched_at.tzinfo)
    since = f"{show_date(read_at)}, {read_at:%H:%M}"
    return Evidence(
        evidence_id=f"E{number}",
        source="comparison",
        record_type="comparison",
        record_id=f"Changes since {since}",
        title=f"What is different now, compared with {since}. Made by code.",
        content="\n".join(lines),
        url=None,
        source_updated_at=None,
        fetched_at=dashboard.fetched_at,
    )


def list_changes(
    kind: str, old: dict[str, Evidence], new: dict[str, tuple[str, str]]
) -> list[str]:
    limits = {"issue": MAX_TASKS, "pull_request": MAX_PULL_REQUESTS}
    old_is_complete = len(old) < limits.get(kind, len(old) + 1)
    changes = []
    for name, (title, content) in new.items():
        if name in old:
            changes += compare_record(name, old[name], title, content)
        elif kind == "commit":
            changes.append(f"New code change {name}: {title}")
        elif old_is_complete:
            what = "New task" if kind == "issue" else "New open pull request"
            changes.append(f"{what} {name}: {title}")
    for name, item in old.items():
        if name in new:
            continue
        if kind == "issue":
            changes.append(f"{name} {item.title}: is not in Jira any more")
        elif kind == "pull_request":
            changes.append(f"{name} {item.title}: is not open any more")
        # We read only the newest commits, so an old one is not lost.
    return changes


def compare_record(name: str, old: Evidence, title: str, content: str) -> list[str]:
    if old.record_type == "commit":
        return []  # a commit never changes
    before, now = read_fields(old.content), read_fields(content)
    changes = []
    if old.title != title:
        changes.append(f'{name}: the name was "{old.title}" and is now "{title}"')
    for field in dict.fromkeys([*before, *now]):
        if field == "Description":
            if before.get(field) != now.get(field):
                changes.append(f"{name} {title}: the description was changed")
            continue
        if field not in MAY_BE_ABSENT and not (field in before and field in now):
            continue  # this field is not shown for every status
        was, is_now = before.get(field, "none"), now.get(field, "none")
        if sorted(was.split(", ")) != sorted(is_now.split(", ")):
            changes.append(f'{name} {title}: {field} was "{was}" and is now "{is_now}"')
    return changes


def read_fields(content: str) -> dict[str, str]:
    """Read the lines that describe_issue and describe_pull have written."""
    lines, _, description = content.partition("\nDescription: ")
    fields = dict(line.split(": ", 1) for line in lines.split("\n") if ": " in line)
    if "Due date" in fields:
        # It grows by itself every day, so it is not a change.
        fields["Due date"] = DAYS_LATE.sub("", fields["Due date"])
    if description:
        fields["Description"] = description
    return fields
