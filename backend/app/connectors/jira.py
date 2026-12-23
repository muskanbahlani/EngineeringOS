"""Reads the tasks of one Jira project. It never changes anything in Jira."""

import re
from datetime import datetime
from typing import Any

from app.config import Settings
from app.connectors.http import ApiClient, SourceError
from app.connectors.models import Issue, IssueDetails, LinkedTask

FIELDS = "summary,status,duedate,assignee,labels,issuelinks,updated,description"
STATUS_GROUPS = {"new": "to_do", "indeterminate": "in_progress", "done": "done"}
OWNER_LABEL = "owner-"


def fetch_issues(project_key: str, settings: Settings) -> list[Issue]:
    site = settings.jira_site.strip().removeprefix("https://").split("/")[0]
    email = settings.jira_email.strip()
    token = settings.jira_api_token.get_secret_value().strip()
    if not (site and email and token):
        raise SourceError("The Jira settings are missing in the .env file.")
    # The key becomes part of a Jira search, so allow only letters and numbers.
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", project_key):
        raise SourceError("The Jira project key of this project is not valid.")

    issues: dict[str, Issue] = {}
    with ApiClient("Jira") as api:
        # Keys with scopes need an address that contains the ID of the site.
        # This first request is public, so it does not send the key.
        cloud_id = api.get_json(f"https://{site}/_edge/tenant_info")["cloudId"]
        api.log_in(email, token)
        url = f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3/search/jql"
        params = {
            "jql": f'project = "{project_key}" ORDER BY key ASC',
            "fields": FIELDS,
            "maxResults": 100,
        }
        while True:
            page = api.get_json(url, params)
            for raw in page["issues"]:
                issue = to_issue(raw, site)
                issues[issue.record_id] = issue
            if not page.get("nextPageToken"):
                return list(issues.values())
            params["nextPageToken"] = page["nextPageToken"]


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
