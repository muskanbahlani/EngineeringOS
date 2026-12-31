"""The common format. Jira, GitHub and Slack data is turned into these shapes.

Every record has the same main fields. What differs goes into "details".
"""

from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class Record(BaseModel):
    source: Literal["jira", "github", "slack"]
    record_type: str
    record_id: str
    title: str
    status: str
    # The page where a person can check this record.
    url: str
    source_updated_at: datetime
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LinkedTask(BaseModel):
    key: str
    title: str
    status: str
    done: bool


class IssueDetails(BaseModel):
    # Jira puts every status into one of three groups, whatever its name is.
    status_group: Literal["to_do", "in_progress", "done"]
    owner: str | None
    due_date: date | None
    blocked_by: list[LinkedTask]
    description: str = ""


class Issue(Record):
    source: Literal["jira"] = "jira"
    record_type: Literal["issue"] = "issue"
    details: IssueDetails


class PullRequestDetails(BaseModel):
    number: int
    author: str | None
    created_at: datetime
    # Task keys found in the title or the branch name. Empty means none was found.
    linked_tasks: list[str]
    # How many people and teams were asked to review and have not answered yet.
    reviewers_asked: int = 0


class PullRequest(Record):
    source: Literal["github"] = "github"
    record_type: Literal["pull_request"] = "pull_request"
    status: Literal["draft", "waiting_for_review", "changes_requested", "approved"]
    details: PullRequestDetails


class CommitDetails(BaseModel):
    author: str | None


class Commit(Record):
    source: Literal["github"] = "github"
    record_type: Literal["commit"] = "commit"
    status: Literal["merged"] = "merged"
    details: CommitDetails


class SlackMessage(BaseModel):
    author: str  # "Person 1", never a real name
    sent_at: datetime
    text: str


class SlackThreadDetails(BaseModel):
    messages: list[SlackMessage]  # oldest first


class SlackThread(Record):
    """One message in a channel, with its replies."""

    source: Literal["slack"] = "slack"
    record_type: Literal["thread"] = "thread"
    status: Literal["sent"] = "sent"
    details: SlackThreadDetails
