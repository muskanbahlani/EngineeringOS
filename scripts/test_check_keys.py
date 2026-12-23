import io
import urllib.error

import check_keys

ENV_TEXT = """\ufeff# my keys
JIRA_SITE=https://example.atlassian.net/
JIRA_EMAIL = me@example.com
JIRA_API_TOKEN="secret-jira=="
GITHUB_TOKEN=secret-github
GEMINI_API_KEY=secret-gemini
"""


def write_env(tmp_path, monkeypatch, text):
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(check_keys, "ENV_FILE", path)


def issue(number):
    fields = {"summary": f"Task {number}", "status": {"name": "To Do"}}
    return {"key": f"PAY-{number}", "fields": fields}


def fake_get_json(url, headers=None):
    if url == "https://example.atlassian.net/_edge/tenant_info":
        return {"cloudId": "cloud-1"}
    if url.startswith("https://api.atlassian.com/ex/jira/cloud-1/"):
        if "nextPageToken=page-2" in url:
            return {"issues": [issue(2)]}
        return {"issues": [issue(1)], "nextPageToken": "page-2"}
    if url.startswith("https://api.github.com/"):
        assert headers == {"Authorization": "Bearer secret-github"}
        return [{"number": 4, "state": "open", "title": "A change"}]
    assert headers == {"x-goog-api-key": "secret-gemini"}
    return {"models": [{}, {}]}


def test_all_keys_work(tmp_path, monkeypatch, capsys):
    write_env(tmp_path, monkeypatch, ENV_TEXT)
    monkeypatch.setattr(check_keys, "get_json", fake_get_json)

    assert check_keys.main() == 0

    output = capsys.readouterr().out
    assert "PAY-1 " in output and "PAY-2 " in output  # it reads both pages
    assert "#4" in output
    assert "3 of 3 keys work" in output
    assert "secret" not in output


def test_one_bad_key_does_not_stop_the_others(tmp_path, monkeypatch, capsys):
    write_env(tmp_path, monkeypatch, ENV_TEXT.replace("secret-gemini", ""))

    def github_refuses(url, headers=None):
        if "github" in url:
            raise urllib.error.HTTPError(url, 401, "no", {}, io.BytesIO())
        return fake_get_json(url, headers)

    monkeypatch.setattr(check_keys, "get_json", github_refuses)

    assert check_keys.main() == 1

    output = capsys.readouterr().out
    assert "Jira: OK" in output
    assert "GitHub: NOT WORKING - error 401" in output
    assert "GEMINI_API_KEY is empty" in output


def test_missing_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(check_keys, "ENV_FILE", tmp_path / ".env")

    assert check_keys.main() == 1
    assert ".env.txt" in capsys.readouterr().out
