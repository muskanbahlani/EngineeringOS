"""Follows the "is blocked by" links between Jira tasks. No AI is used here."""

from app.connectors.models import Issue, PullRequest
from app.investigations.guard import hide_private


def unfinished_blockers(start: list[Issue], tasks: dict[str, Issue]) -> list[Issue]:
    """Everything unfinished that these tasks wait for, nearest task first."""
    seen = {issue.record_id for issue in start}
    found: list[Issue] = []
    waiting = list(start)
    while waiting:
        for link in waiting.pop(0).details.blocked_by:
            if link.done or link.key in seen or link.key not in tasks:
                continue
            seen.add(link.key)
            found.append(tasks[link.key])
            waiting.append(tasks[link.key])
    return found


def first_in_line(tasks: dict[str, Issue]) -> dict[str, list[str]]:
    """The unfinished tasks that wait for no other task, each with the tasks that it
    holds up. The one that holds up the most comes first."""
    held_up: dict[str, list[str]] = {}
    for key, issue in tasks.items():
        if issue.details.status_group == "done":
            continue
        for blocker in unfinished_blockers([issue], tasks):
            if not unfinished_blockers([blocker], tasks):
                held_up.setdefault(blocker.record_id, []).append(key)
    # Sorting keeps the order of equal ones, so the result is always the same.
    return dict(sorted(held_up.items(), key=lambda item: -len(item[1])))


def nearest_first(start: str, held_up: list[str], tasks: dict[str, Issue]) -> list[str]:
    """Put what waits directly for a task first, then what waits for that, and so on."""
    steps = {start: 0}
    waiting = [start]
    while waiting:
        current = waiting.pop(0)
        for key in held_up:
            blockers = {link.key for link in tasks[key].details.blocked_by}
            if key not in steps and current in blockers:
                steps[key] = steps[current] + 1
                waiting.append(key)
    return sorted(held_up, key=lambda key: steps.get(key, len(held_up)))


def describe_lines(issues: list[Issue], pulls: list[PullRequest]) -> list[dict]:
    """Each line of stuck work, in a shape that the AI can read."""
    tasks = {issue.record_id: issue for issue in issues}
    return [
        {
            "first_task": key,
            "title": hide_private(tasks[key].title),
            "status": tasks[key].status,
            "owner": tasks[key].details.owner or "nobody",
            "pull_requests": [
                {
                    "id": pull.record_id,
                    "status": pull.status,
                    "people_asked_to_review": pull.details.reviewers_asked or "nobody",
                }
                for pull in pulls
                if key in pull.details.linked_tasks
            ],
            "holds_up": [
                f"{held} {hide_private(tasks[held].title)}"
                for held in nearest_first(key, holds_up, tasks)
            ],
        }
        for key, holds_up in first_in_line(tasks).items()
    ]
