"""Tests the steps of the workflow: the Planner, the Verifier and the second round."""

import httpx
import pytest
from conftest import checks, read_part
from langchain_core.tracers.run_collector import RunCollectorCallbackHandler

from app.connectors.http import SourceError
from app.db.models import Project
from app.investigations import workflow
from app.investigations.ai import hide_settings
from app.investigations.judge import judge
from app.investigations.verifier import ANSWER_NOT_SUPPORTED
from app.investigations.workflow import MAX_AI_CALLS, investigate

QUESTION = "Why is Payments delayed?"
GOOD = {"claim": "PAY-14 is blocked.", "kind": "fact", "evidence_ids": ["E1"]}
BAD = {"claim": "PAY-14 is late.", "kind": "fact", "evidence_ids": ["E2"]}
REPLY = {
    "answer": "PAY-14 waits.",
    "findings": [GOOD, BAD],
    "next_steps": [],
    "not_confirmed": [],
    "decisions": [],
}
FIXED = {**REPLY, "answer": "PAY-14 waits for approval.", "findings": [GOOD]}
BUSY = httpx.Response(429)  # fails at once, without trying again


@pytest.fixture
def run(db, outside, settings):
    """Ask one question without the web server. The project has no documents."""
    project = Project(name="P", jira_project_key="PAY", github_repo="acme/payments")
    db.add(project)
    db.commit()

    def _run(question=QUESTION, replies=(REPLY,), **options):
        outside.ai_says(*replies)
        return investigate(project, question, settings, **options)

    return _run


def claims(report):
    return [(item.claim, item.check) for item in report.findings]


# The Planner


def test_plan_without_github(run, outside):
    plan = {"sources": ["documents"], "search_phrases": ["go live"], "points": ["Who?"]}
    outside.ai_says(plan, step="planner")

    result = run()

    assert {item.source for item in result.evidence} == {"jira"}
    assert result.report.plan.model_dump() == plan
    [request] = outside.ai_requests()
    assert read_part(request, "points_to_cover") == ["Who?"]
    assert read_part(request, "counted_facts")["pull_requests"] is None
    assert "GitHub was not read" in str(read_part(request, "missing_data"))
    # The reader did not lose anything, so the page does not call it missing.
    assert result.status == "done"
    assert not any("GitHub" in text for text in result.report.missing)


@pytest.mark.parametrize("why", ["question names a pull request", "Jira is off"])
def test_our_code_reads_github_anyway(run, outside, why):
    nothing = {"sources": [], "search_phrases": [], "points": []}
    outside.ai_says(nothing, step="planner")
    question = "Is #4 merged?"
    if why == "Jira is off":
        outside.answers["/_edge/tenant_info"] = httpx.ConnectError("refused")
        question = QUESTION

    assert "github" in {item.source for item in run(question).evidence}


@pytest.mark.parametrize("reply", [BUSY, "not JSON", {"sources": ["slack"]}])
def test_without_a_plan_everything_is_read(run, outside, reply):
    outside.ai_says(reply, step="planner")

    result = run()

    assert result.status == "done"
    assert {item.source for item in result.evidence} == {"jira", "github"}
    assert len(outside.ai_requests("planner")) == 1  # no time is lost on more tries


# The Verifier


def test_the_verifier_reads_only_the_proof_that_was_used(run, outside):
    run()

    [request] = outside.ai_requests("verifier")
    assert [e["evidence_id"] for e in read_part(request, "evidence")] == ["E1", "E2"]
    assert [c["claim"] for c in read_part(request, "claims")] == [
        REPLY["answer"],
        GOOD["claim"],
        BAD["claim"],
    ]


def test_weak_and_forgotten_claims_stay_and_are_marked(run, outside):
    outside.ai_says(checks({0: "supported", 1: "weak"}), step="verifier")

    result = run()

    assert claims(result.report) == [
        (GOOD["claim"], "weak"),
        (BAD["claim"], "not_checked"),
    ]
    assert result.report.findings[0].why_weak == "The proof says so."
    assert not result.report.rewritten


def test_weak_short_answer_stays_with_the_reason(run, outside):
    outside.ai_says(checks({0: "weak"}), step="verifier")

    report = run().report

    assert report.answer == REPLY["answer"]
    assert report.answer_why_weak == "The proof says so."


def test_a_bad_claim_is_written_again(run, outside):
    outside.ai_says(
        checks({0: "supported", 1: "supported", 2: "not_supported"}),
        checks({0: "supported", 1: "supported"}),
        step="verifier",
    )

    result = run(replies=[REPLY, FIXED])

    assert result.report.answer == FIXED["answer"]
    assert result.report.rewritten
    assert result.report.not_supported == []
    [_, second] = outside.ai_requests()
    assert read_part(second, "rejected_claims") == [
        {"claim": BAD["claim"], "reason": "The proof says so."}
    ]


def test_only_one_more_round(run, outside):
    bad = checks({0: "not_supported", 1: "supported", 2: "not_supported"})
    outside.ai_says(bad, bad, step="verifier")

    result = run(replies=[REPLY, REPLY])

    assert result.ai_calls == 5 <= MAX_AI_CALLS
    assert result.report.answer == ANSWER_NOT_SUPPORTED
    assert claims(result.report) == [(GOOD["claim"], "supported")]
    assert [item.claim for item in result.report.not_supported] == [
        REPLY["answer"],
        BAD["claim"],
    ]


@pytest.mark.parametrize("problem", ["analyst", "verifier", "worse"])
def test_the_first_report_stays_if_the_second_is_not_better(run, outside, problem):
    first = checks({0: "supported", 1: "supported", 2: "not_supported"})
    second = checks({0: "not_supported", 1: "supported"})
    outside.ai_says(first, BUSY if problem == "verifier" else second, step="verifier")

    result = run(replies=[REPLY, BUSY if problem == "analyst" else FIXED])

    assert result.status == "done"
    assert result.report.answer == REPLY["answer"]
    assert claims(result.report) == [(GOOD["claim"], "supported")]
    assert not result.report.rewritten


def test_the_report_is_shown_if_the_verifier_is_busy(run, outside):
    outside.ai_says(BUSY, step="verifier")

    result = run()

    assert result.status == "done"
    assert result.report.second_check == "failed"
    assert {check for _, check in claims(result.report)} == {"not_checked"}


# Limits, versions and traces


def test_no_second_round_without_time(run, outside, monkeypatch):
    monkeypatch.setattr(workflow, "MAX_SECONDS", 50)
    outside.ai_says(checks({2: "not_supported"}), step="verifier")

    assert run().ai_calls == 3


def test_the_old_version_can_still_run(run, outside):
    seen = []

    result = run(steps=[], on_step=seen.append)

    assert (result.ai_calls, seen) == (1, ["collect", "analyst"])
    assert result.report.second_check == "off"
    [request] = outside.ai_requests()
    assert "points_to_cover" not in str(request)


def test_steps_are_reported(run, outside):
    seen = []
    outside.ai_says(
        checks({2: "not_supported"}), checks({0: "supported"}), step="verifier"
    )

    run(replies=[REPLY, FIXED], on_step=seen.append)

    assert seen == ["planner", "collect", "analyst", "verifier", "rewrite", "verifier"]


def test_a_trace_holds_no_secrets(run, monkeypatch):
    """LangSmith records what each step gets and gives back."""
    collector = RunCollectorCallbackHandler()
    invoke = workflow.WORKFLOW.invoke
    monkeypatch.setattr(
        workflow.WORKFLOW,
        "invoke",
        lambda *args, **kwargs: invoke(
            *args, config={"callbacks": [collector]}, **kwargs
        ),
    )
    run()

    text = str([run.model_dump() for run in collector.traced_runs])
    assert "PAY-14" in text  # the trace is not empty
    for secret in ("secret-", "local-only", "me@example.com"):
        assert secret not in text
    assert hide_settings({"data": "x", "settings": "secret-"}) == {"data": "x"}


def test_the_verifier_can_be_tested_alone(db, outside, settings):
    project = Project(name="P", jira_project_key="PAY", github_repo="acme/payments")
    db.add(project)
    db.commit()
    outside.ai_says(checks({0: "supported", 1: "weak"}), step="verifier")
    claim = {"claim": "It is blocked.", "proof": ["PAY-14"]}

    verdicts = judge(
        project, {"answer": {"claim": "It waits."}, "findings": [claim]}, settings
    )

    assert [verdicts[number]["verdict"] for number in (0, 1)] == ["supported", "weak"]
    [request] = outside.ai_requests("verifier")
    assert [e["record"] for e in read_part(request, "evidence")] == ["PAY-14"]
    unknown = {"claim": "x", "proof": ["PAY-999"]}
    with pytest.raises(SourceError, match="PAY-999"):
        judge(project, {"answer": claim, "findings": [unknown]}, settings)
    outside.answers["/_edge/tenant_info"] = httpx.ConnectError("refused")
    with pytest.raises(SourceError, match="Could not connect to Jira"):
        judge(project, {"answer": claim, "findings": [claim]}, settings)


def test_the_reader_never_sees_evidence_codes(run, outside):
    weak = checks({0: "weak"})
    weak["checks"][0]["reason"] = "E1 does not say it."
    outside.ai_says(weak, step="verifier")
    claim = {**GOOD, "claim": "It is blocked [E1, E2] and the E2E test waits."}
    answer = "It waits (E1). E2 says so (E1 and E2)."

    report = run(replies=[{**REPLY, "answer": answer, "findings": [claim]}]).report

    assert report.answer == "It waits. PAY-13 says so."
    assert report.findings[0].claim == "It is blocked and the E2E test waits."
    assert report.answer_why_weak == "PAY-12 does not say it."
