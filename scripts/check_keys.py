"""Check that the keys in your .env file work.

Run it from the main project folder:  python scripts/check_keys.py

It only reads data, and it never prints a key. It needs no extra packages.
"""

import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
GITHUB_REPO = "muskanbahlani/payment-platform-v2"
JIRA_PROJECT = "PAY"


class CheckFailed(Exception):
    """The message is a simple explanation for the person running the script."""


def read_env(path: Path) -> dict[str, str]:
    values = {}
    # "utf-8-sig" also accepts files saved by older Windows editors.
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            values[name.strip()] = value.strip().strip("\"'")
    return values


def need(env: dict[str, str], name: str) -> str:
    if not env.get(name):
        raise CheckFailed(f"{name} is empty or missing in .env")
    return env[name]


def get_json(url: str, headers: dict[str, str] | None = None):
    request = urllib.request.Request(
        url, headers={"User-Agent": "EngineeringOS", **(headers or {})}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def check_jira(env: dict[str, str]) -> list[str]:
    site = need(env, "JIRA_SITE").removeprefix("https://").split("/")[0]
    login = f"{need(env, 'JIRA_EMAIL')}:{need(env, 'JIRA_API_TOKEN')}"
    headers = {"Authorization": "Basic " + base64.b64encode(login.encode()).decode()}

    # Keys with scopes do not work on the normal site address. They need this
    # other address, which contains the ID of the site.
    cloud_id = get_json(f"https://{site}/_edge/tenant_info")["cloudId"]
    base = f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3/search/jql"

    lines = []
    query = {
        "jql": f"project = {JIRA_PROJECT} ORDER BY key",
        "fields": "summary,status",
        "maxResults": "100",
    }
    while True:
        page = get_json(f"{base}?{urllib.parse.urlencode(query)}", headers)
        for issue in page["issues"]:
            fields = issue["fields"]
            status = fields["status"]["name"]
            lines.append(f"{issue['key']}  [{status}]  {fields['summary']}")
        if not page.get("nextPageToken"):
            break
        query["nextPageToken"] = page["nextPageToken"]
    if not lines:
        raise CheckFailed(f"The key works, but it sees no tasks in {JIRA_PROJECT}")
    return lines


def check_github(env: dict[str, str]) -> list[str]:
    headers = {"Authorization": f"Bearer {need(env, 'GITHUB_TOKEN')}"}
    pulls = get_json(
        f"https://api.github.com/repos/{GITHUB_REPO}/pulls?state=all&per_page=100",
        headers,
    )
    return [f"#{pull['number']}  [{pull['state']}]  {pull['title']}" for pull in pulls]


def check_gemini(env: dict[str, str]) -> list[str]:
    # Asking for the list of models does not use up any free AI requests.
    headers = {"x-goog-api-key": need(env, "GEMINI_API_KEY")}
    models = get_json(
        "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000", headers
    )
    return [f"The key can see {len(models['models'])} AI models"]


def check_slack(env: dict[str, str]) -> list[str]:
    headers = {"Authorization": f"Bearer {need(env, 'SLACK_BOT_TOKEN')}"}
    answer = get_json("https://slack.com/api/auth.test", headers)
    if not answer["ok"]:  # Slack sends errors with the code 200
        raise CheckFailed(f"Slack refused the key: {answer.get('error')}")
    return [f"The key belongs to the workspace {answer['team']}"]


CHECKS = [("Jira", check_jira), ("GitHub", check_github), ("Gemini", check_gemini)]


def explain(error: Exception) -> str:
    if isinstance(error, CheckFailed):
        return str(error)
    if isinstance(error, urllib.error.HTTPError):
        hints = {
            400: "the key looks wrong",
            401: "the key is wrong or has expired",
            403: "the key does not have the right permission",
            404: "the address is wrong, or the key may not see this",
            429: "too many requests, so wait a minute and try again",
        }
        hint = hints.get(error.code, "the service had a problem, so try again later")
        return f"error {error.code}: {hint}"
    if isinstance(error, OSError):
        return "could not connect. Check your internet and the site address"
    return "the service sent an answer this script does not understand"


def main() -> int:
    if not ENV_FILE.exists():
        print(f"I cannot find {ENV_FILE}")
        print("Check that it is not named .env.txt by mistake.")
        return 1
    env = read_env(ENV_FILE)

    checks = list(CHECKS)
    if env.get("SLACK_BOT_TOKEN"):  # Slack is optional
        checks.append(("Slack", check_slack))
    failed = 0
    for name, check in checks:
        try:
            lines = check(env)
        except (CheckFailed, OSError, KeyError, ValueError) as error:
            failed += 1
            print(f"\n{name}: NOT WORKING - {explain(error)}")
        else:
            print(f"\n{name}: OK")
            for line in lines:
                # Windows terminals may not know every character.
                print("  " + line.encode("ascii", "replace").decode())
    print(f"\n{len(checks) - failed} of {len(checks)} keys work.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
