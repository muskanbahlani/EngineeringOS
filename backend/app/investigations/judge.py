"""Tests the Verifier alone, with claims that we wrote ourselves. Some are false on
purpose, so evals/check_verifier.py can count how many the Verifier catches."""

from typing import Any

from sqlalchemy import select

from app.config import Settings
from app.connectors.http import SourceError
from app.dashboard.service import build_dashboard
from app.db.models import Document, DocumentChunk, Project
from app.db.session import SessionLocal
from app.documents.search import Passage
from app.investigations import verifier
from app.investigations.ai import ask_ai
from app.investigations.evidence import collect_evidence
from app.investigations.prompts import build_data, build_facts
from app.investigations.verify import CheckedFinding, Report


def judge(
    project: Project, report: dict[str, Any], settings: Settings
) -> dict[int, dict[str, str]]:
    """Return the verdict and the reason for each claim number."""
    dashboard = build_dashboard(project, settings)
    for section in (dashboard.tasks, dashboard.pull_requests, dashboard.commits):
        if section.state == "failed":
            raise SourceError(section.message)  # the proof would not be complete
    evidence, _ = collect_evidence(dashboard, read_all_passages(project.id))
    ids = {item.record_id: item.evidence_id for item in evidence}
    findings = []
    for claim in report["findings"]:
        unknown = [name for name in claim["proof"] if name not in ids]
        if unknown:
            raise SourceError(f"This proof was not found: {', '.join(unknown)}")
        findings.append(
            CheckedFinding(
                claim=claim["claim"],
                kind="fact",
                evidence_ids=[ids[name] for name in claim["proof"]],
            )
        )
    draft = Report(
        answer=report["answer"]["claim"],
        findings=findings,
        next_steps=[],
        not_confirmed=[],
        missing=[],
        removed=[],
    )
    parts = verifier.build_parts(draft, evidence, build_facts(dashboard), [])
    schema = verifier.Checks.model_json_schema()
    reply = ask_ai(verifier.INSTRUCTIONS, build_data(parts), schema, settings)
    checks = verifier.Checks.model_validate_json(reply.text).checks
    return {c.claim_number: {"verdict": c.verdict, "reason": c.reason} for c in checks}


def read_all_passages(project_id: int) -> list[Passage]:
    with SessionLocal() as db:
        rows = db.execute(
            select(DocumentChunk, Document)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(DocumentChunk.project_id == project_id)
            .order_by(DocumentChunk.id)
        )
        return [
            Passage(
                chunk_id=chunk.id,
                filename=document.filename,
                about=document.about,
                page=chunk.page,
                text=chunk.text,
                uploaded_at=document.created_at,
                similarity=1,
            )
            for chunk, document in rows
        ]
