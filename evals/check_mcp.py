"""Talks to the MCP server in the running app, the way another AI app does.

Start the app first, then run:  pytest evals/check_mcp.py

It uses the plain messages of the standard, so it needs no extra package.
"""

import json
import subprocess

SERVER = ["docker", "compose", "exec", "-T", "backend", "python", "-m"]
SERVER += ["app.mcp_server", "--user", "other@example.com"]
HELLO = {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {"name": "check", "version": "1"},
}


def test_the_server_in_the_container():
    with subprocess.Popen(
        SERVER, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as server:

        def send(message):
            server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            server.stdin.flush()

        def ask(number, method, params):
            send({"id": number, "method": method, "params": params})
            return json.loads(server.stdout.readline())["result"]

        ask(1, "initialize", HELLO)
        send({"method": "notifications/initialized"})
        [tool] = ask(2, "tools/list", {})["tools"]
        call = {"name": tool["name"], "arguments": {}}
        result = ask(3, "tools/call", call)
        server.stdin.close()

    assert tool["name"] == "get_project_report"
    report = json.loads(result["content"][0]["text"])
    assert report["project"] == "Another Team's Project"
