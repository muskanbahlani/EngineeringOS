"""Counts the facts of a project. This is plain Python, with no AI, so the same
data always gives the same numbers."""

from datetime import date

from pydantic import BaseModel

from app.connectors.models import Issue, PullRequest


class TaskFacts(BaseModel):
    """Each list holds task keys. The first four never overlap, and together
    they hold every task."""

    done: list[str]
    in_progress: list[str]
    blocked: list[str]
    to_do: list[str]
    # Not marked as blocked, but linked to an unfinished task that blocks it.
    waiting: list[str]
    overdue: list[str]


class PullRequestFacts(BaseModel):
    """Each list holds pull request IDs, such as #4."""

    waiting_for_review: list[str]
    changes_requested: list[str]
    approved: list[str]
    draft: list[str]
    no_linked_task: list[str]


def is_blocked(issue: Issue) -> bool:
    # This is the "status" rule from projects.blocked_rule, the only one so far.
    return issue.status.strip().lower() == "blocked"


def count_tasks(issues: list[Issue], today: date) -> TaskFacts:
    groups = {"done": [], "in_progress": [], "blocked": [], "to_do": []}
    waiting, overdue = [], []
    for issue in issues:
        key, details = issue.record_id, issue.details
        group = "blocked" if is_blocked(issue) else details.status_group
        groups[group].append(key)
        if group == "done":
            continue
        if group != "blocked" and any(not task.done for task in details.blocked_by):
            waiting.append(key)
        # A task that is due today still has time.
        if details.due_date and details.due_date < today:
            overdue.append(key)
    return TaskFacts(**groups, waiting=waiting, overdue=overdue)


def count_pull_requests(pulls: list[PullRequest]) -> PullRequestFacts:
    groups = {
        "waiting_for_review": [],
        "changes_requested": [],
        "approved": [],
        "draft": [],
    }
    for pull in pulls:
        groups[pull.status].append(pull.record_id)
    no_linked_task = [p.record_id for p in pulls if not p.details.linked_tasks]
    return PullRequestFacts(**groups, no_linked_task=no_linked_task)
