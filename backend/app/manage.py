"""Small commands for you, the owner of the app. There is no public sign-up.

python -m app.manage demo                   make two demo users and two projects
python -m app.manage set-password EMAIL     add a user, or change their password
python -m app.manage facts "PROJECT NAME"   print the live numbers of a project
python -m app.manage ask "PROJECT NAME" "QUESTION"   print an AI report, not saved
python -m app.manage search "PROJECT NAME" "TEXT"    print the closest document parts
python -m app.manage check-claims "PROJECT NAME" < FILE   let the Verifier judge claims
python -m app.manage add-document "PROJECT NAME" FILE_NAME < FILE   add a document
python -m app.manage connect-slack "PROJECT NAME" CHANNEL   let the AI read a channel
"""

import argparse
import getpass
import json
import secrets
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.config import settings
from app.connectors.http import SourceError
from app.connectors.slack import check_channel_id, fetch_threads
from app.dashboard.service import build_dashboard
from app.db.models import Document, Project, ProjectMember, User
from app.db.session import SessionLocal
from app.documents.embed import embed_question
from app.documents.extract import DocumentError
from app.documents.search import search
from app.documents.service import DuplicateError, add_document, index_document
from app.investigations.document_search import FOR_THE_QUESTION
from app.investigations.followup import Turn
from app.investigations.judge import judge
from app.investigations.workflow import OPTIONAL_STEPS, investigate

MIN_PASSWORD_LENGTH = 12

DEMO = [
    {
        "email": "lead@example.com",
        "project": {
            "name": "Payment Platform V2",
            "jira_project_key": "PAY",
            "github_repo": "muskanbahlani/payment-platform-v2",
        },
    },
    {
        "email": "other@example.com",
        "project": {"name": "Another Team's Project"},
    },
]


def set_password(db: Session, email: str, password: str) -> User:
    email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email)
        db.add(user)
    user.password_hash = hash_password(password)
    db.flush()  # sends the row to the database, which gives the user an ID
    return user


def create_demo(db: Session) -> dict[str, str]:
    """Create the demo data. Running it again only changes the two passwords."""
    passwords = {}
    for item in DEMO:
        password = secrets.token_urlsafe(12)
        user = set_password(db, item["email"], password)
        passwords[user.email] = password

        already_there = db.scalar(
            select(Project.id)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .where(
                ProjectMember.user_id == user.id,
                Project.name == item["project"]["name"],
            )
        )
        if already_there is None:
            project = Project(**item["project"])
            db.add(project)
            db.flush()
            db.add(ProjectMember(project_id=project.id, user_id=user.id, role="lead"))
    if settings.demo_email:
        add_visitor(db, settings.demo_email, DEMO[0]["project"]["name"])
    db.commit()
    return passwords


def add_visitor(db: Session, email: str, project_name: str) -> None:
    """The account behind "Try the demo". Nobody knows its password."""
    if email.strip().lower() in {item["email"] for item in DEMO}:
        sys.exit("DEMO_EMAIL must be a new address, not one of the demo leads.")
    user = set_password(db, email, secrets.token_urlsafe(32))
    project_id = db.scalars(
        select(Project.id).where(Project.name == project_name).order_by(Project.id)
    ).first()
    if db.get(ProjectMember, (project_id, user.id)) is None:
        db.add(ProjectMember(project_id=project_id, user_id=user.id, role="viewer"))


def add_file(db: Session, project: Project, filename: str, data: bytes) -> str:
    """Add one document and wait until it can be searched."""
    try:
        document, chunks = add_document(db, project.id, None, filename, data)
    except DuplicateError as error:
        return f"Nothing to do. {error}"
    except DocumentError as error:
        sys.exit(str(error))
    document_id = document.id
    index_document(document_id, document.about, chunks)
    db.expire_all()  # read the row again, because index_document changed it
    document = db.get_one(Document, document_id)
    if document.status == "failed":
        sys.exit(document.error)
    return "Added."


def connect_slack(db: Session, project: Project, channel: str) -> str:
    """Save the channel only if the app can really read it."""
    # "Copy link" in Slack gives https://name.slack.com/archives/C0123456789
    channel_id = channel.strip().rstrip("/").rpartition("/")[2]
    try:
        check_channel_id(channel_id)
        threads, _ = fetch_threads(channel_id, settings)
    except SourceError as error:
        sys.exit(str(error))
    project.slack_channel_id = channel_id
    db.commit()
    return f"Connected. The app can read {len(threads)} conversations in this channel."


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.manage")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="make two demo users and two projects")
    password_command = commands.add_parser(
        "set-password", help="add a user, or change their password"
    )
    password_command.add_argument("email")
    facts_command = commands.add_parser(
        "facts", help="print the live numbers of a project"
    )
    facts_command.add_argument("project_name")
    ask_command = commands.add_parser(
        "ask", help="print an AI report about a project, without saving it"
    )
    ask_command.add_argument("project_name")
    ask_command.add_argument("question")
    # These two are for tests that compare versions of the workflow.
    ask_command.add_argument(
        "--without", action="append", choices=OPTIONAL_STEPS, default=[]
    )
    ask_command.add_argument("--model", help="use another Gemini model")
    ask_command.add_argument(
        "--follow-up",
        action="store_true",
        help="read the earlier questions as JSON, sent with <",
    )
    search_command = commands.add_parser(
        "search", help="print the document parts that are closest to a text"
    )
    search_command.add_argument("project_name")
    search_command.add_argument("text")
    claims_command = commands.add_parser(
        "check-claims", help="let the Verifier judge claims from evals/, sent with <"
    )
    claims_command.add_argument("project_name")
    claims_command.add_argument("--model", help="use another Gemini model")
    document_command = commands.add_parser(
        "add-document", help="add a document. Send the file itself with <"
    )
    document_command.add_argument("project_name")
    document_command.add_argument("filename")
    slack_command = commands.add_parser(
        "connect-slack", help="let the AI read one Slack channel for a project"
    )
    slack_command.add_argument("project_name")
    slack_command.add_argument(
        "channel", help='its ID or its link, or "none" to disconnect it'
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.command == "demo":
            print("Demo users are ready. Copy these passwords now:")
            for email, password in create_demo(db).items():
                print(f"  {email}   {password}")
            return

        if "project_name" in args:
            query = select(Project).where(Project.name == args.project_name)
            project = db.scalars(query.order_by(Project.id)).first()
            if project is None:
                sys.exit("There is no project with that name.")
            if args.command == "add-document":
                print(add_file(db, project, args.filename, sys.stdin.buffer.read()))
                return
            if args.command == "connect-slack":
                if args.channel == "none":
                    project.slack_channel_id = None
                    db.commit()
                    print("Disconnected.")
                    return
                print(connect_slack(db, project, args.channel))
                return
            if args.command == "check-claims":
                chosen = settings.model_copy(
                    update={"gemini_model": args.model or settings.gemini_model}
                )
                try:
                    verdicts = judge(project, json.load(sys.stdin), chosen)
                except SourceError as error:
                    sys.exit(str(error))
                print(json.dumps(verdicts))
                return
            if args.command == "search":
                try:
                    vector = embed_question(args.text)
                except SourceError as error:
                    sys.exit(str(error))
                found = search(db, project.id, vector, FOR_THE_QUESTION)
                print(json.dumps([p.model_dump(mode="json") for p in found], indent=2))
                return
            if args.command == "facts":
                result = build_dashboard(project, settings)
            else:
                chosen = settings.model_copy(
                    update={"gemini_model": args.model or settings.gemini_model}
                )
                steps = [step for step in OPTIONAL_STEPS if step not in args.without]
                result = investigate(
                    project,
                    args.question,
                    chosen,
                    steps,
                    earlier=[Turn(**t) for t in json.load(sys.stdin)]
                    if args.follow_up
                    else [],
                )
            print(result.model_dump_json(indent=2, ensure_ascii=True))
            return

        if "@" not in args.email:
            sys.exit("That does not look like an email address.")
        password = getpass.getpass("New password (it stays hidden as you type): ")
        if len(password) < MIN_PASSWORD_LENGTH:
            sys.exit(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
        user = set_password(db, args.email, password)
        db.commit()
        print(f"Saved the password for {user.email}.")


if __name__ == "__main__":
    main()
