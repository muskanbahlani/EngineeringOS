"""Reads the tasks of one Jira project, and creates a task that a person approved.

Reading uses the read-only key. Only create_issue uses the key that can write.
"""

import re
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import httpx
from pydantic import SecretStr

from app.config import Settings
from app.connectors.http import ApiClient, SourceError, UnclearError
from app.connectors.models import Issue, IssueDetails, LinkedTask

FIELDS = "summary,status,duedate,assignee,labels,issuelinks,updated,description"
STATUS_GROUPS = {"new": "to_do", "indeterminate": "in_progress", "done": "done"}
OWNER_LABEL = "owner-"


def fetch_issues(project_key: str, settings: Settings) -> list[Issue]:
    check_project_key(project_key)
    site = site_name(settings)
    jql = f'project = "{project_key}" ORDER BY key ASC'
    # A task can be on two pages if Jira changes while we read.
    issues = {raw["key"]: to_issue(raw, site) for raw in search(jql, FIELDS, settings)}
    return list(issues.values())


def find_issue_by_label(project_key: str, label: str, settings: Settings) -> str | None:
    """The key of the task with this label. A new task can take a moment to appear in
    the search, so "None" does not prove that it does not exist."""
    check_project_key(project_key)
    jql = f'project = "{project_key}" AND labels = "{label}" ORDER BY key ASC'
    return next((raw["key"] for raw in search(jql, "labels", settings)), None)


class JiraWriter(ApiClient):
    # Never send it again by itself: a request without an answer may have worked.
    max_tries = 1
    request_seconds = 20

    def _explain(self, response: httpx.Response) -> str | None:
        code = response.status_code
        if code in (401, 403):
            return (
                "Jira refused the key for creating tasks (JIRA_WRITE_TOKEN in the .env "
                "file). It is wrong, has expired, or does not have the scope "
                "write:jira-work."
            )
        if code in (400, 404):
            return f"Jira did not accept the task. {read_refusal(response)}".strip()
        return super()._explain(response)


def create_issue(
    project_key: str, title: str, description: str, label: str, settings: Settings
) -> str:
    """Create one task and return its key. An UnclearError means that the task may
    exist. After any other SourceError it was surely not created."""
    check_project_key(project_key)
    login = read_login(settings, settings.jira_write_token)
    if login is None:
        raise SourceError(
            "The key for creating Jira tasks is missing. Add JIRA_WRITE_TOKEN to the "
            ".env file, then start the app again."
        )
    with ApiClient("Jira") as api:
        base = find_base(api, settings)
    fields = {
        "project": {"key": project_key},
        "issuetype": {"name": "Task"},
        "summary": title,
        "description": to_jira_text(description),
        "labels": [label],
    }
    with JiraWriter("Jira") as api:
        api.log_in(*login)
        answer = api.post_json(f"{base}/issue", {"fields": fields})
    key = answer.get("key") if isinstance(answer, dict) else None
    if not key:
        raise UnclearError("Jira did not say which task it created.")
    return key


def search(jql: str, fields: str, settings: Settings) -> Iterator[dict[str, Any]]:
    login = read_login(settings, settings.jira_api_token)
    if login is None:
        raise SourceError("The Jira settings are missing in the .env file.")
    with ApiClient("Jira") as api:
        base = find_base(api, settings)
        api.log_in(*login)
        params = {"jql": jql, "fields": fields, "maxResults": 100}
        while True:
            page = api.get_json(f"{base}/search/jql", params)
            yield from page["issues"]
            if not page.get("nextPageToken"):
                return
            params["nextPageToken"] = page["nextPageToken"]


def check_project_key(project_key: str) -> None:
    # The key becomes part of a Jira search, so allow only letters and numbers.
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", project_key):
        raise SourceError("The Jira project key of this project is not valid.")


def site_name(settings: Settings) -> str:
    return settings.jira_site.strip().removeprefix("https://").split("/")[0]


def issue_url(key: str, settings: Settings) -> str:
    return f"https://{site_name(settings)}/browse/{key}"


def read_login(settings: Settings, token: SecretStr) -> tuple[str, str] | None:
    email, key = settings.jira_email.strip(), token.get_secret_value().strip()
    return (email, key) if site_name(settings) and email and key else None


def find_base(api: ApiClient, settings: Settings) -> str:
    """Keys with scopes need an address that contains the ID of the site.
    This request is public, so make it before the key is set."""
    site = site_name(settings)
    cloud_id = api.get_json(f"https://{site}/_edge/tenant_info")["cloudId"]
    return f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3"


def read_refusal(response: httpx.Response) -> str:
    """The reasons that Jira gives, for example "summary: is too long"."""
    try:
        answer = response.json()
        reasons = list(answer.get("errorMessages") or [])
        reasons += [f"{k}: {v}" for k, v in (answer.get("errors") or {}).items()]
    except (ValueError, AttributeError):
        return ""
    return "Jira says: " + "; ".join(map(str, reasons)) if reasons else ""


def to_issue(raw: dict[str, Any], site: str) -> Issue:
    fields = raw["fields"]
    return Issue(
        record_id=raw["key"],
        title=fields["summary"],
        status=fields["status"]["name"],
        url=f"https://{site}/browse/{raw['key']}",
        source_updated_at=datetime.fromisoformat(fields["updated"]),
        details=IssueDetails(
            status_group=status_group(fields["status"]),
            owner=find_owner(fields),
            due_date=fields.get("duedate"),
            description=to_plain_text(fields.get("description")).strip(),
            blocked_by=[
                to_linked_task(link["inwardIssue"])
                for link in fields.get("issuelinks") or []
                # "inwardIssue" is the task that blocks this one.
                if link["type"]["name"] == "Blocks" and "inwardIssue" in link
            ],
        ),
    )


def to_linked_task(raw: dict[str, Any]) -> LinkedTask:
    status = raw["fields"]["status"]
    return LinkedTask(
        key=raw["key"],
        title=raw["fields"]["summary"],
        status=status["name"],
        done=status_group(status) == "done",
    )


def to_jira_text(text: str) -> dict[str, Any]:
    """The opposite of to_plain_text. The words stay exactly as they are, so they
    cannot become links, pictures or mentions."""
    paragraphs = []
    for block in re.split(r"\n[ \t]*\n\s*", text.replace("\r\n", "\n").strip()):
        parts: list[dict[str, Any]] = []
        for line in block.split("\n"):
            if parts:
                parts.append({"type": "hardBreak"})
            if line:
                parts.append({"type": "text", "text": line})
        paragraphs.append({"type": "paragraph", "content": parts})
    return {"type": "doc", "version": 1, "content": paragraphs}


def to_plain_text(node: dict[str, Any] | None) -> str:
    """Jira sends a description as a tree of small parts. Keep only the words."""
    if not node:
        return ""
    kind, attributes = node.get("type"), node.get("attrs") or {}
    if kind == "text":
        return node["text"]
    if kind == "hardBreak":
        return "\n"
    if kind in ("mention", "emoji", "status"):
        return attributes.get("text") or ""
    words = "".join(to_plain_text(child) for child in node.get("content") or [])
    is_block = kind in ("paragraph", "heading", "codeBlock")
    return words + "\n" if is_block else words


def status_group(status: dict[str, Any]) -> str:
    return STATUS_GROUPS.get(status["statusCategory"]["key"], "to_do")


def find_owner(fields: dict[str, Any]) -> str | None:
    """Use the assignee. If there is none, use a label such as owner-developer-b."""
    if fields.get("assignee"):
        return fields["assignee"].get("displayName")
    for label in fields.get("labels") or []:
        if label.startswith(OWNER_LABEL):
            return label.removeprefix(OWNER_LABEL).replace("-", " ").title()
    return None
