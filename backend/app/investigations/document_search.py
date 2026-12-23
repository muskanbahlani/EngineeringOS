"""Chooses what to look for in the documents, and gets the best parts.

A question such as "Why is PAY-12 blocked?" is a bad search text, because a document
rarely uses the task number. So we also search for the names of the tasks that hold
the work up. Plain code finds those with the Jira links. No AI is used here.
"""

from pydantic import BaseModel

from app.connectors.http import SourceError
from app.connectors.models import Issue
from app.dashboard.service import Dashboard
from app.db.models import Project
from app.db.session import SessionLocal
from app.documents.embed import embed_question
from app.documents.search import Passage, has_documents, search
from app.investigations.verify import find_ids

FOR_THE_QUESTION = 5
MAX_BLOCKERS = 3
FOR_EACH_BLOCKER = 2


class Found(BaseModel):
    passages: list[Passage] = []
    note: str | None = None  # why there are none, for the reader of the report
    failed: bool = False


def find_passages(project: Project, question: str, dashboard: Dashboard) -> Found:
    with SessionLocal() as db:
        if not has_documents(db, project.id):
            return Found(note="This project has no documents.")
    texts = search_texts(question, dashboard.tasks.records, project.jira_project_key)
    try:
        vectors = [embed_question(text) for text in texts]
    except SourceError as error:
        note = f"The documents could not be searched. {error}"
        return Found(note=note, failed=True)

    passages: dict[int, Passage] = {}
    with SessionLocal() as db:
        for number, vector in enumerate(vectors):
            limit = FOR_EACH_BLOCKER if number else FOR_THE_QUESTION
            for passage in search(db, project.id, vector, limit):
                passages.setdefault(passage.chunk_id, passage)
    if not passages:
        return Found(note="No document is about this question.")
    return Found(passages=list(passages.values()))


def search_texts(
    question: str, issues: list[Issue], project_key: str | None
) -> list[str]:
    """The question comes first, then the names of the tasks that hold work up."""
    tasks = {issue.record_id: issue for issue in issues}
    named = find_ids(question, project_key)
    asked = [tasks[key] for key in sorted(named) if key in tasks]
    blockers = unfinished_blockers(asked, tasks) if named else first_in_line(tasks)
    first = " ".join([question, *(issue.title for issue in asked)])
    return [first, *(issue.title for issue in blockers[:MAX_BLOCKERS])]


def unfinished_blockers(start: list[Issue], tasks: dict[str, Issue]) -> list[Issue]:
    """Follow the "is blocked by" links, nearest task first."""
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


def first_in_line(tasks: dict[str, Issue]) -> list[Issue]:
    """The unfinished tasks that wait for nothing, but that other tasks wait for.
    The one that holds up the most tasks comes first."""
    held_up: dict[str, int] = {}
    for issue in tasks.values():
        if issue.details.status_group == "done":
            continue
        for blocker in unfinished_blockers([issue], tasks):
            if not unfinished_blockers([blocker], tasks):
                key = blocker.record_id
                held_up[key] = held_up.get(key, 0) + 1
    # Sorting keeps the order of equal ones, so the result is always the same.
    return [tasks[key] for key in sorted(held_up, key=lambda key: -held_up[key])]
