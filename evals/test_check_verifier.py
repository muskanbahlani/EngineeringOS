from subprocess import CompletedProcess

import check_verifier


def test_verdicts_are_counted(monkeypatch, capsys):
    def judge(_, report, options):
        assert options == ["--model=other"]
        verdict = {"verdict": "not_supported", "reason": "Not there."}
        # The last claim is forgotten.
        return {str(number): verdict for number in range(len(report["findings"]))}

    monkeypatch.setattr(check_verifier, "judge", judge)
    monkeypatch.setattr(check_verifier.time, "sleep", lambda _: None)
    monkeypatch.setattr("sys.argv", ["check", "--times=1", "--model=other"])

    assert check_verifier.main() == 0

    shown = capsys.readouterr().out
    assert "False claims: 14. Removed: 10." in shown
    assert "Not judged: 4." in shown
    assert "true claim was not_supported: PAY-14 is blocked by PAY-13." in shown


def test_a_short_problem_is_tried_again(monkeypatch, capsys):
    answers = [
        CompletedProcess([], 1, "", "Could not connect to Jira."),
        CompletedProcess([], 0, '{"0": {}}', ""),
    ]
    monkeypatch.setattr(
        check_verifier.subprocess, "run", lambda *_, **__: answers.pop(0)
    )
    monkeypatch.setattr(check_verifier.time, "sleep", lambda _: None)

    assert check_verifier.judge("P", {}, []) == {"0": {}}
    assert "Could not connect to Jira." in capsys.readouterr().out
