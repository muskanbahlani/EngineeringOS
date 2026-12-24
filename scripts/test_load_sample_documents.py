import subprocess
from types import SimpleNamespace

import load_sample_documents


def test_only_the_sample_documents_are_sent(monkeypatch, capsys):
    sent = {}

    def run(command, **options):
        sent[command[-1]] = options["input"]
        return SimpleNamespace(returncode=0, stdout=b"Added.", stderr=b"")

    monkeypatch.setattr(subprocess, "run", run)

    assert load_sample_documents.main() == 0

    assert len(sent) == 11
    assert "answer-sheet.md" not in sent
    assert sent["03-ledger-schema-design.pdf"].startswith(b"%PDF")
    assert "11 of 11" in capsys.readouterr().out


def test_a_failed_document_is_reported(monkeypatch, capsys):
    answer = SimpleNamespace(returncode=1, stdout=b"", stderr=b"No project.")
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: answer)

    assert load_sample_documents.main() == 1
    assert "No project." in capsys.readouterr().out
