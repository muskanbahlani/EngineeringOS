"""Reads one Slack channel. It never changes anything in Slack.

It needs only the scope channels:history. The names of people are never read, so the
AI gets "Person 1" and not a real name.
"""

import re
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from html import unescape
from typing import Any

from app.config import Settings
from app.connectors.http import ApiClient, SourceError
from app.connectors.models import SlackMessage, SlackThread, SlackThreadDetails

API = "https://slack.com/api/"
DAYS = 90  # a free Slack workspace shows no older messages
MAX_MESSAGES = 100
MAX_THREADS = 20  # how many threads we open. Each one costs one request.
MAX_REPLIES = 50  # in one thread

# Other kinds are notes such as "someone joined the channel".
WRITTEN_BY_SOMEONE = {None, "bot_message", "file_share", "me_message"}

ERRORS = {
    "not_in_channel": "The Slack app is not in the channel. In Slack, open the "
    "channel and type /invite, then the name of the app.",
    "channel_not_found": "Slack could not find the channel. Its ID is wrong, or the "
    "app may not see it.",
    "missing_scope": "The Slack key does not have the right permission. It needs the "
    "scope channels:history.",
    "ratelimited": "Slack got too many requests. Wait a while, then try again.",
}
KEY_ERRORS = {
    "account_inactive",
    "invalid_auth",
    "not_authed",
    "token_expired",
    "token_revoked",
}


class SlackClient(ApiClient):
    def ask(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Slack also answers "200, all is well" when something is wrong. The real
        result is in the field "ok"."""
        answer = self.get_json(method, params)
        if answer["ok"]:
            return answer
        code = str(answer.get("error"))
        if code in KEY_ERRORS:
            raise SourceError("Slack refused the key. It is wrong or has expired.")
        raise SourceError(ERRORS.get(code, "Slack has a problem. Try again later."))


def fetch_threads(channel_id: str, settings: Settings) -> tuple[list[SlackThread], str]:
    """Return the newest messages with their replies, newest first, and a note if
    some were left out."""
    token = settings.slack_bot_token.get_secret_value().strip()
    if not token:
        raise SourceError("The Slack key is missing in the .env file.")
    check_channel_id(channel_id)
    headers = {"Authorization": f"Bearer {token}"}
    oldest = (datetime.now(UTC) - timedelta(days=DAYS)).timestamp()
    with SlackClient("Slack", base_url=API, headers=headers) as api:
        site = api.ask("auth.test")["url"]
        history = api.ask(
            "conversations.history",
            {"channel": channel_id, "limit": MAX_MESSAGES, "oldest": f"{oldest:.0f}"},
        )
        first_messages = [m for m in history["messages"] if is_written(m)]
        with_replies = [m for m in first_messages if m.get("reply_count")]
        # The threads where someone wrote last are the most useful ones.
        with_replies.sort(key=lambda m: float(m.get("latest_reply", 0)), reverse=True)
        opened = with_replies[:MAX_THREADS]

        def read_replies(message: dict[str, Any]) -> dict[str, Any]:
            return api.ask(
                "conversations.replies",
                {"channel": channel_id, "ts": message["ts"], "limit": MAX_REPLIES + 1},
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            answers = list(pool.map(read_replies, opened))

    replies = {
        message["ts"]: [
            # The first message is in this answer too.
            m
            for m in answer["messages"]
            if m["ts"] != message["ts"] and is_written(m, in_thread=True)
        ]
        for message, answer in zip(opened, answers, strict=True)
    }
    people = name_people(
        m for first in first_messages for m in [first, *replies.get(first["ts"], [])]
    )
    is_cut = (
        history.get("has_more")
        or len(with_replies) > MAX_THREADS
        or any(answer.get("has_more") for answer in answers)
    )
    note = "Only the newest Slack messages and threads were read." if is_cut else ""
    threads = [
        to_thread(first, replies.get(first["ts"], []), people, channel_id, site)
        for first in first_messages
    ]
    return threads, note


def check_channel_id(channel_id: str) -> None:
    if not re.fullmatch(r"[CG][A-Z0-9]{5,20}", channel_id):
        raise SourceError(
            "The Slack channel of this project is not valid. Use its ID, such as "
            "C0123456789, and not its name."
        )


def is_written(message: dict[str, Any], in_thread: bool = False) -> bool:
    kind = message.get("subtype")
    # A reply that was "also sent to the channel" is already in its thread.
    is_known = kind in WRITTEN_BY_SOMEONE or (in_thread and kind == "thread_broadcast")
    return is_known and bool((message.get("text") or "").strip())


def name_people(messages: Iterable[dict[str, Any]]) -> dict[str, str]:
    """Give every person a number, the same one in all threads."""
    people: dict[str, str] = {}
    in_order = sorted(messages, key=lambda m: float(m["ts"]))
    for message in in_order:
        mentioned = re.findall(r"<@(\w+)", message["text"])
        for user in [message.get("user"), *mentioned]:
            if user and user not in people:
                people[user] = f"Person {len(people) + 1}"
    return people


def to_thread(
    first: dict[str, Any],
    replies: list[dict[str, Any]],
    people: dict[str, str],
    channel_id: str,
    site: str,
) -> SlackThread:
    messages = [
        SlackMessage(
            author=people.get(raw.get("user") or "", "An app"),
            sent_at=read_time(raw["ts"]),
            text=to_plain_text(raw["text"], people),
        )
        for raw in [first, *replies]
    ]
    return SlackThread(
        record_id=first["ts"],
        title=messages[0].text.partition("\n")[0],
        url=f"{site.rstrip('/')}/archives/{channel_id}/p{first['ts'].replace('.', '')}",
        source_updated_at=messages[-1].sent_at,
        details=SlackThreadDetails(messages=messages),
    )


def read_time(ts: str) -> datetime:
    return datetime.fromtimestamp(float(ts), UTC)


def to_plain_text(text: str, people: dict[str, str]) -> str:
    """Slack writes a link as <address|words> and a person as <@U123>."""

    def replace(match: re.Match[str]) -> str:
        target, _, words = match[1].partition("|")
        if target.startswith("@"):
            return "@" + people.get(target[1:], "someone")
        if target.startswith("#"):
            return "#" + (words or "channel")
        if target.startswith("!"):
            return words or "@" + target[1:].partition("^")[0]
        return words or target

    return unescape(re.sub(r"<([^<>]+)>", replace, text)).strip()
