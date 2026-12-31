"""Tests the MCP server with a real MCP client."""

import json
import os
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client
from sqlalchemy import func, select
from test_investigations import REPLY

from app.connectors.http import SourceError
from app.db.models import Investigation
from app.mcp_server import build_server


def talk(server, *calls):
    """List the tools, then call the tool once with each set of arguments."""

    async def run():
        async with Client(server) as client:
            tools = (await client.list_tools()).tools
            return tools, [
                await client.call_tool("get_project_report", call) for call in calls
            ]

    return anyio.run(run)


@pytest.fixture
def team(db, client, make_user, make_project, login, outside):
    user = make_user("a@example.com")
    project = make_project("Payments", user)
    project.jira_project_key, project.github_repo = "PAY", "acme/payments"
    make_project("Secret", make_user("b@example.com"))
    db.commit()

    def ask(question, follows_id=None):
        outside.ai_says(REPLY)
        response = client.post(
            f"/projects/{project.id}/investigations",
            json={"question": question, "follows_id": follows_id},
            headers=login(user),
        )
        return response.json()["id"]

    return ask


def test_there_is_one_tool_and_it_only_reads(team):
    [tool], _ = talk(build_server("a@example.com"))

    assert tool.name == "get_project_report"
    assert tool.annotations.read_only_hint is True


def test_the_report(team, outside, db):
    first = team("Why is Payments delayed?")
    team("Has that changed?", follows_id=first)
    asked = len(outside.ai_requests())

    _, [result] = talk(build_server("a@example.com"), {})

    assert not result.is_error
    report = result.structured_content
    assert report["project"] == "Payments"
    assert len(report["facts"]["tasks"]["blocked"]) == 5
    assert report["facts"]["stuck_lines"][0]["first_task"] == "PAY-13"
    assert len(report["unfinished_tasks"]) == 14
    assert [p["id"] for p in report["open_pull_requests"]] == ["#4", "#5", "#6", "#7"]
    last = report["last_ai_answer"]
    assert last["question"] == "Why is Payments delayed?"
    assert last["findings"][0]["check"] == "supported"
    [proof] = last["findings"][0]["proof"]
    assert proof["url"].startswith("https://example.atlassian.net/browse/PAY-")
    # It must not cost anything or save anything.
    assert len(outside.ai_requests()) == asked
    assert db.scalar(select(func.count()).select_from(Investigation)) == 2


def test_a_project_without_an_ai_answer(team):
    _, [result] = talk(build_server("a@example.com"), {"project": " payments "})

    assert result.structured_content["last_ai_answer"] is None


def test_other_projects_stay_hidden(team):
    _, results = talk(
        build_server("a@example.com"), {"project": "Secret"}, {"project": "Nothing"}
    )

    texts = [result.content[0].text for result in results]
    assert all(result.is_error for result in results)
    # Nobody can find out which other projects exist.
    assert texts[0] == texts[1]
    assert '"Payments"' in texts[0]


def test_jira_is_off(team, outside):
    outside.answers["/_edge/tenant_info"] = SourceError("Jira is too slow.")

    _, [result] = talk(build_server("a@example.com"), {})

    report = result.structured_content
    assert report["facts"]["tasks"] is None  # unknown, which is not zero
    assert "Jira task data is missing" in report["missing_data"][0]


def test_the_real_program(db, make_user, make_project):
    """Start it like another AI app does, and talk through standard input."""
    make_project("Empty", make_user("a@example.com"))
    program = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server", "--user", "A@example.com"],
        env=dict(os.environ),
    )

    _, [result] = talk(stdio_client(program), {})

    report = json.loads(result.content[0].text)
    assert report["project"] == "Empty"
    assert report["missing_data"][0] == "Jira is not connected to this project."
