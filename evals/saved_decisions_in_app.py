"""Runs inside the backend container. Start it with check_saved_decisions.py.

It makes a temporary user and a temporary project with the same Jira, GitHub and
documents, uses the real web addresses of the app, and deletes both at the end. Your
own projects, reports and decisions are never changed.
"""

import json
import secrets
import sys
import time

import httpx
from app.auth.security import hash_password
from app.db.models import Document, DocumentChunk, Project, ProjectMember, User
from app.db.session import SessionLocal
from sqlalchemy import delete, select

EMAIL = "phase-6-test@example.com"
NAME = "Phase 6 test (temporary)"
SECONDS_FOR_EACH_AI_CALL = 5


def clean_up() -> None:
    with SessionLocal() as db:
        db.execute(delete(Project).where(Project.name == NAME))
        db.execute(delete(User).where(User.email == EMAIL))
        db.commit()


def make_project(original_name: str, password: str) -> int:
    with SessionLocal() as db:
        original = db.scalars(
            select(Project).where(Project.name == original_name).order_by(Project.id)
        ).first()
        if original is None:
            sys.exit("There is no project with that name.")
        user = User(email=EMAIL, password_hash=hash_password(password))
        project = Project(
            name=NAME,
            jira_project_key=original.jira_project_key,
            github_repo=original.github_repo,
        )
        db.add_all([user, project])
        db.flush()
        db.add(ProjectMember(project_id=project.id, user_id=user.id, role="lead"))
        documents = db.scalars(
            select(Document).where(Document.project_id == original.id)
        ).all()
        for old in documents:
            new = Document(
                project_id=project.id,
                filename=old.filename,
                file_hash=old.file_hash,
                about=old.about,
                status=old.status,
            )
            db.add(new)
            db.flush()
            for chunk in db.scalars(
                select(DocumentChunk).where(DocumentChunk.document_id == old.id)
            ).all():
                db.add(
                    DocumentChunk(
                        document_id=new.id,
                        project_id=project.id,
                        page=chunk.page,
                        text=chunk.text,
                        embedding=chunk.embedding,
                        embedding_model=chunk.embedding_model,
                    )
                )
        db.commit()
        return project.id


def set_role(project_id: int, role: str) -> None:
    with SessionLocal() as db:
        member = db.scalars(
            select(ProjectMember).where(ProjectMember.project_id == project_id)
        ).one()
        member.role = role
        db.commit()


def expect(name: str, got: object, wanted: object) -> bool:
    print(f"{'OK   ' if got == wanted else 'WRONG'}  {name}: {got}", flush=True)
    return got == wanted


class App:
    def __init__(self, project_id: int, password: str) -> None:
        self.api = httpx.Client(base_url="http://127.0.0.1:8000", timeout=30)
        login = {"username": EMAIL, "password": password}
        token = self.api.post("/auth/login", data=login).json()["access_token"]
        self.api.headers["Authorization"] = f"Bearer {token}"
        self.reports = f"/projects/{project_id}/investigations"
        self.decisions = f"/projects/{project_id}/decisions"

    def ask(self, question: str, follows: int | None) -> dict:
        started = time.monotonic()
        new = {"question": question, "follows_id": follows}
        response = self.api.post(self.reports, json=new)
        response.raise_for_status()
        address = f"{self.reports}/{response.json()['id']}"
        while True:
            result = self.api.get(address).json()
            if result["status"] not in ("queued", "running"):
                break
            time.sleep(1)
        wait = SECONDS_FOR_EACH_AI_CALL * max(1, result["ai_calls"])
        time.sleep(max(0, wait - (time.monotonic() - started)))
        return result

    def save(self, decision: dict) -> int:
        return self.api.post(self.decisions, json=decision).status_code

    def delete_all(self) -> None:
        for item in self.api.get(self.decisions).json():
            self.api.delete(f"{self.decisions}/{item['id']}").raise_for_status()


def check_approval(app: App, project_id: int, reports: list[dict]) -> bool:
    """Approve a real suggestion of the AI, with every role. No AI is used here."""
    app.delete_all()
    report = next((r for r in reports if (r["report"] or {}).get("decisions")), None)
    if report is None:
        print("WRONG  The AI suggested no decision, so nothing could be approved")
        return False
    url = f"{app.decisions}/approve"
    chosen = {"investigation_id": report["id"], "number": 0}
    results = []
    for role in ("viewer", "member"):
        set_role(project_id, role)
        got = app.api.post(url, json=chosen).status_code
        results.append(expect(f"A {role} cannot approve", got, 403))
    set_role(project_id, "lead")
    results.append(
        expect("Nothing is saved yet", app.api.get(app.decisions).json(), [])
    )
    got = app.api.post(url, json=chosen).status_code
    results.append(expect("A lead can approve", got, 201))
    got = app.api.post(url, json=chosen).status_code
    results.append(expect("A second click saves nothing", got, 409))
    [saved] = app.api.get(app.decisions).json()
    suggestion = report["report"]["decisions"][0]
    same = [saved[k] == suggestion[k] for k in ("text", "source")]
    results.append(expect("The words and the source are kept", same, [True, True]))
    app.delete_all()
    results.append(expect("It can be deleted", app.api.get(app.decisions).json(), []))
    return all(results)


def main(data: dict) -> None:
    password = secrets.token_urlsafe(24)
    clean_up()  # from an earlier run that was stopped
    try:
        project_id = make_project(data["project"], password)
        app = App(project_id, password)
        ok, answers = True, []
        for step in data["steps"]:
            app.delete_all()
            for decision in step["decisions"]:
                ok &= expect(f"Step {step['id']}: saved", app.save(decision), 201)
            results, follows = [], None
            for question in step["questions"]:
                result = app.ask(question, follows)
                memory = [e for e in result["evidence"] if e["source"] == "memory"]
                wanted = len(step["decisions"])
                name = f"Step {step['id']}: decisions that the AI got"
                ok &= expect(name, len(memory), wanted)
                ok &= expect(f"Step {step['id']}: answer", result["status"], "done")
                results.append(result)
                if step.get("conversation"):
                    follows = result["id"] if result["report"] else follows
            answers.append(results)
        everything = [result for results in answers for result in results]
        ok &= check_approval(app, project_id, everything)
        print("RESULT " + json.dumps({"ok": ok, "answers": answers}))
    finally:
        clean_up()
        print("The temporary user and project are deleted.")


main(DATA)  # noqa: F821 - check_saved_decisions.py puts DATA in front of this file
