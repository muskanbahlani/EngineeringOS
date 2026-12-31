"""Runs inside the backend container. Start it with check_slack.py.

Slack is pretend here: it answers with the made-up messages in DATA. Jira, GitHub, the
documents and the AI are real. Nothing is saved.
"""

import sys
import time

import httpx
from app.config import settings
from app.db.models import Project
from app.db.session import SessionLocal
from app.investigations.workflow import investigate
from sqlalchemy import select

SECONDS_FOR_EACH_AI_CALL = 8

send_for_real = httpx.HTTPTransport.handle_request


def pretend_slack(request: httpx.Request) -> httpx.Response:
    method = request.url.path.removeprefix("/api/")
    if method == "auth.test":
        answer = {"url": "https://pretend.slack.com/"}
    elif method == "conversations.history":
        answer = {"messages": [thread[0] for thread in DATA["threads"]][::-1]}  # noqa: F821
    else:
        first = request.url.params["ts"]
        [thread] = [t for t in DATA["threads"] if t[0]["ts"] == first]  # noqa: F821
        answer = {"messages": thread}
    return httpx.Response(200, json={"ok": True, **answer})


def send(transport: httpx.HTTPTransport, request: httpx.Request) -> httpx.Response:
    if request.url.host == "slack.com":
        return pretend_slack(request)
    return send_for_real(transport, request)


def main() -> None:
    httpx.HTTPTransport.handle_request = send
    chosen = settings.model_copy(
        update={"slack_bot_token": type(settings.slack_bot_token)("pretend")}
    )
    with SessionLocal() as db:
        project = db.scalars(
            select(Project)
            .where(Project.name == DATA["project"])  # noqa: F821
            .order_by(Project.id)
        ).first()
        if project is None:
            sys.exit("There is no project with that name.")
        db.expunge(project)  # so the next line is never saved
    project.slack_channel_id = "C0123456789"
    for question in DATA["questions"]:  # noqa: F821
        result = investigate(project, question, chosen)
        if result.error and "AI limit" in result.error:
            message = "The AI limit is used up. Waiting 70 seconds, then one more try."
            print(message, file=sys.stderr, flush=True)
            time.sleep(70)
            result = investigate(project, question, chosen)
        print("RESULT " + result.model_dump_json(), flush=True)
        # The free AI limit also counts requests per minute.
        time.sleep(SECONDS_FOR_EACH_AI_CALL * result.ai_calls)


main()
