"""Checks the AI's report with plain code. No AI is used here.

A claim stays only if all its evidence IDs are real, and every task or pull request
that it names is real. This does not prove that the evidence supports the claim, so
a person should still open the links.
"""

import re

from pydantic import BaseModel

from app.investigations.evidence import Evidence
from app.investigations.prompts import AiReport, Finding, NextStep

ANSWER_REMOVED = (
    "The short answer was removed, because it named something that does not exist. "
    "Please read the findings, or try again."
)


class Report(BaseModel):
    answer: str
    findings: list[Finding]
    next_steps: list[NextStep]
    not_confirmed: list[str]
    # Data that we could not read, or did not give to the AI.
    missing: list[str]
    # Sentences of the AI that failed a check. The page shows only how many.
    removed: list[str]


def find_ids(text: str, project_key: str | None) -> set[str]:
    """Find task keys such as PAY-12 and pull requests such as #4."""
    ids = {f"#{int(number)}" for number in re.findall(r"(?<![\w&])#(\d+)\b", text)}
    if project_key:
        pattern = rf"(?<![A-Za-z0-9]){re.escape(project_key)}-(\d+)(?!\d)"
        numbers = re.findall(pattern, text, re.IGNORECASE)
        ids |= {f"{project_key.upper()}-{int(number)}" for number in numbers}
    return ids


def check_report(
    draft: AiReport,
    evidence: list[Evidence],
    known_ids: set[str],
    question: str,
    project_key: str | None,
    missing: list[str],
) -> Report:
    evidence_ids = {item.evidence_id for item in evidence}
    removed = []

    def is_real(text: str, proof: list[str]) -> bool:
        ok = (
            bool(proof)
            and set(proof) <= evidence_ids
            and find_ids(text, project_key) <= known_ids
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

    return Report(
        answer=answer,
        findings=[f for f in draft.findings if is_real(f.claim, f.evidence_ids)],
        next_steps=[s for s in draft.next_steps if is_real(s.action, s.evidence_ids)],
        not_confirmed=draft.not_confirmed,
        missing=missing,
        removed=removed,
    )
