"""Checks the AI's report with plain code. No AI is used here.

A claim stays only if all its evidence IDs are real, every task or pull request that
it names is real, and it holds no link. This does not prove that the evidence supports
the claim, so the Verifier (another AI step) looks at that next, in verifier.py.
"""

import re
from typing import Literal

from pydantic import BaseModel

from app.investigations.evidence import Evidence, find_date
from app.investigations.guard import has_link, hide_private, remove_links
from app.investigations.planner import Plan
from app.investigations.prompts import (
    AiReport,
    Finding,
    NextStep,
    SuggestedDecision,
)

MAX_SUGGESTIONS = 2
MAX_DECISION = 500  # characters

ANSWER_REMOVED = (
    "The short answer was removed, because it named something that does not exist. "
    "Please read the findings, or try again."
)


CODES_IN_BRACKETS = re.compile(r"\s*[(\[]E\d+(?:(?:,| and|, and)\s*E\d+)*[)\]]")


class CheckedFinding(Finding):
    # What the Verifier said about the proof of this claim.
    check: Literal["supported", "weak", "not_checked"] = "not_checked"
    why_weak: str | None = None


class Rejected(BaseModel):
    claim: str
    reason: str


class CheckedDecision(SuggestedDecision):
    source: str  # the documents that prove it, with their dates


class Report(BaseModel):
    answer: str
    findings: list[CheckedFinding]
    next_steps: list[NextStep]
    not_confirmed: list[str]
    # Data that we could not read, or did not give to the AI.
    missing: list[str]
    # Sentences of the AI that failed a check. The page shows only how many.
    removed: list[str]

    # The fields below have a default, because reports from before Phase 5 lack them.
    plan: Plan | None = None
    # "off" means that nobody asked for a second check.
    second_check: Literal["done", "failed", "off"] = "off"
    # Set if the short answer goes further than its proof.
    answer_why_weak: str | None = None
    # Sentences that the Verifier did not accept. They are not in the report.
    not_supported: list[Rejected] = []
    # The same for suggested next steps. The checker reads them since Phase 8.
    steps_removed: list[Rejected] = []
    rewritten: bool = False

    # The two below came with Phase 6.
    # For a follow-up question: the full question that the AI worked with.
    understood_as: str | None = None
    # Decisions that a lead may save. They count for nothing until then.
    decisions: list[CheckedDecision] = []


def find_ids(text: str, project_key: str | None) -> set[str]:
    """Find task keys such as PAY-12 and pull requests such as #4."""
    ids = {f"#{int(number)}" for number in re.findall(r"(?<![\w&])#(\d+)\b", text)}
    if project_key:
        pattern = rf"(?<![A-Za-z0-9]){re.escape(project_key)}-(\d+)(?!\d)"
        numbers = re.findall(pattern, text, re.IGNORECASE)
        ids |= {f"{project_key.upper()}-{int(number)}" for number in numbers}
    return ids


def hide_codes(text: str, evidence: list[Evidence]) -> str:
    """The reader does not know codes such as E34. Remove "(E34)", and write the name
    of the record where a code is part of a sentence."""
    names = {item.evidence_id: item.record_id for item in evidence}
    text = CODES_IN_BRACKETS.sub("", hide_private(text))
    return re.sub(r"\bE\d+\b", lambda code: names.get(code[0], code[0]), text)


def check_report(
    draft: AiReport,
    evidence: list[Evidence],
    known_ids: set[str],
    question: str,
    project_key: str | None,
    missing: list[str],
) -> Report:
    draft = draft.model_copy(deep=True)
    draft.answer = remove_links(hide_codes(draft.answer, evidence))
    for finding in draft.findings:
        finding.claim = hide_codes(finding.claim, evidence)
    for step in draft.next_steps:
        step.action = hide_codes(step.action, evidence)
    for decision in draft.decisions:
        decision.text = hide_codes(decision.text, evidence)
    draft.not_confirmed = [
        remove_links(hide_codes(text, evidence)) for text in draft.not_confirmed
    ]

    evidence_ids = {item.evidence_id for item in evidence}
    removed = []

    def is_real(text: str, proof: list[str]) -> bool:
        ok = (
            bool(proof)
            and set(proof) <= evidence_ids
            and find_ids(text, project_key) <= known_ids
            and not has_link(text)
        )
        if not ok:
            removed.append(text)
        return ok

    # The answer may repeat an ID from the question: "PAY-999 was not found".
    allowed = known_ids | find_ids(question, project_key)
    answer = draft.answer
    if not find_ids(answer, project_key) <= allowed:
        removed.append(answer)
        answer = ANSWER_REMOVED

    documents = {e.evidence_id: e for e in evidence if e.source == "document"}
    decisions = [
        CheckedDecision(
            text=decision.text,
            evidence_ids=decision.evidence_ids,
            source=name_documents(
                [documents[i] for i in decision.evidence_ids if i in documents]
            ),
        )
        for decision in draft.decisions[:MAX_SUGGESTIONS]
        # Only a document can prove a decision. So a task status, or a decision that
        # is already saved, never comes back as a new one.
        if documents.keys() & set(decision.evidence_ids)
        and len(decision.text) <= MAX_DECISION
        and is_real(decision.text, decision.evidence_ids)
    ]
    return Report(
        answer=answer,
        findings=[
            CheckedFinding(**finding.model_dump())
            for finding in draft.findings
            if is_real(finding.claim, finding.evidence_ids)
        ],
        next_steps=[s for s in draft.next_steps if is_real(s.action, s.evidence_ids)],
        not_confirmed=draft.not_confirmed,
        missing=missing,
        removed=removed,
        decisions=decisions,
    )


def name_documents(passages: list[Evidence]) -> str:
    names = []
    for item in passages:
        date = find_date(item.title)
        names.append(f"{item.record_id} ({date})" if date else item.record_id)
    return "; ".join(dict.fromkeys(names))
