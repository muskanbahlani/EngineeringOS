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
