"""Reads one GitHub repository. It never changes anything in GitHub."""

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from app.config import Settings
from app.connectors.http import ApiClient, SourceError
from app.connectors.models import (
    Commit,
    CommitDetails,
    PullRequest,
    PullRequestDetails,
)

API = "https://api.github.com"
RECENT_COMMITS = 10


def open_api(repo: str, settings: Settings) -> ApiClient:
    token = settings.github_token.get_secret_value().strip()
    if not token:
        raise SourceError("The GitHub key is missing in the .env file.")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
        raise SourceError("The GitHub repository of this project is not valid.")
    return ApiClient(
        "GitHub",
        base_url=f"{API}/repos/{repo}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )


def fetch_open_pull_requests(
    repo: str, jira_project_key: str | None, settings: Settings
) -> list[PullRequest]:
    with open_api(repo, settings) as api:
        pulls = get_all_pages(api, "/pulls", {"state": "open", "sort": "created"})

        def get_reviews(raw: dict[str, Any]) -> list[dict[str, Any]]:
            # A draft is not ready for review, so its reviews do not matter.
            if raw["draft"]:
                return []
            return get_all_pages(api, f"/pulls/{raw['number']}/reviews")

        with ThreadPoolExecutor(max_workers=8) as pool:
            reviews = list(pool.map(get_reviews, pulls))
    return [
        to_pull_request(raw, raw_reviews, jira_project_key)
        for raw, raw_reviews in zip(pulls, reviews, strict=True)
    ]


def fetch_recent_commits(repo: str, settings: Settings) -> list[Commit]:
    with open_api(repo, settings) as api:
        commits = api.get_json("/commits", {"per_page": RECENT_COMMITS})
    return [to_commit(raw) for raw in commits]


def get_all_pages(
    api: ApiClient, path: str, params: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    response = api.get(path, {**(params or {}), "per_page": 100})
    items = api.read_json(response)
    # GitHub sends the address of the next page in a header named Link.
    while next_page := response.links.get("next"):
        response = api.get(next_page["url"])
        items += api.read_json(response)
    return items


def to_pull_request(
    raw: dict[str, Any], reviews: list[dict[str, Any]], jira_project_key: str | None
) -> PullRequest:
    return PullRequest(
        record_id=f"#{raw['number']}",
        title=raw["title"],
        status=review_status(raw, reviews),
        url=raw["html_url"],
        source_updated_at=raw["updated_at"],
        details=PullRequestDetails(
            number=raw["number"],
            author=(raw["user"] or {}).get("login"),
            created_at=raw["created_at"],
            linked_tasks=find_task_keys(
                f"{raw['title']} {raw['head']['ref']}", jira_project_key
            ),
            reviewers_asked=len(raw.get("requested_reviewers") or [])
            + len(raw.get("requested_teams") or []),
        ),
    )


def review_status(raw: dict[str, Any], reviews: list[dict[str, Any]]) -> str:
    if raw["draft"]:
        return "draft"
    # GitHub sends the oldest review first, so the last decision of each person
    # wins. A plain comment is not a decision.
    decisions = {}
    for review in reviews:
        if review["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            decisions[(review["user"] or {}).get("login")] = review["state"]
    # Someone who was asked to look again has not decided about the new version.
    asked_again = [user["login"] for user in raw.get("requested_reviewers") or []]
    for login in asked_again:
        decisions.pop(login, None)

    if "CHANGES_REQUESTED" in decisions.values():
        return "changes_requested"
    if asked_again or raw.get("requested_teams"):
        return "waiting_for_review"
    return "approved" if "APPROVED" in decisions.values() else "waiting_for_review"


def find_task_keys(text: str, jira_project_key: str | None) -> list[str]:
    """Find keys such as PAY-12. It never guesses from the words in a title."""
    if not jira_project_key:
        return []
    pattern = rf"(?<![A-Za-z0-9]){re.escape(jira_project_key)}-(\d+)(?!\d)"
    numbers = re.findall(pattern, text, re.IGNORECASE)
    keys = [f"{jira_project_key.upper()}-{int(number)}" for number in numbers]
    return list(dict.fromkeys(keys))  # removes repeats, keeps the order


def to_commit(raw: dict[str, Any]) -> Commit:
    commit = raw["commit"]
    return Commit(
        record_id=raw["sha"][:7],
        title=commit["message"].partition("\n")[0],
        url=raw["html_url"],
        source_updated_at=commit["committer"]["date"],
        details=CommitDetails(author=commit["author"]["name"]),
    )
