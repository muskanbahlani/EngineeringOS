"""The screens. This part only talks to the backend, never to the database."""

import os
from collections.abc import Callable
from datetime import datetime

import httpx
import streamlit as st
from actions import render_actions
from dashboard import render_dashboard
from documents import render_documents, render_upload
from memory import render_add, render_decisions, render_suggestions
from report import render_report

# The pages of one project, and the names of their buttons.
PAGES = {
    "dashboard": "Dashboard",
    "ask": "Ask the AI",
    "documents": "Documents",
    "memory": "Saved decisions",
    "actions": "Jira drafts",
}
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
HAS_DEMO = bool(os.environ.get("DEMO_EMAIL"))


def call_backend(
    method: str,
    path: str,
    timeout: int = 10,
    headers: dict[str, str] | None = None,
    **kwargs,
) -> httpx.Response:
    headers = dict(headers or {})
    if "token" in st.session_state:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        response = httpx.request(
            method, BACKEND_URL + path, headers=headers, timeout=timeout, **kwargs
        )
    except httpx.HTTPError:
        st.error("The backend is not answering. Is it running? Try again soon.")
        st.stop()
    if response.status_code >= 500:
        st.error("Something went wrong in the backend. Look at its logs.")
        st.stop()
    return response


def log_out() -> None:
    st.session_state.clear()


def visitor_headers() -> dict[str, str]:
    """Tell the backend who is logging in, so that it can stop password guessing.

    Online, Caddy writes the visitor's address in this header. Without Caddy, on your
    own computer, it is not there.
    """
    address = st.context.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
    return {"X-Visitor-Address": address} if address else {}


def show_demo() -> None:
    with st.container(border=True):
        st.write("Just looking? The demo shows a made-up project that is late.")
        st.caption(
            "You can look around and ask the AI. Everyone who tries the demo sees all "
            "questions, so do not type anything private."
        )
        if st.button("Try the demo", type="primary"):
            response = call_backend("POST", "/auth/demo")
            if response.status_code == 200:
                st.session_state.token = response.json()["access_token"]
                st.session_state.email = "Demo visitor"
                st.rerun()
            st.error("The demo is not available right now.")


def show_login() -> None:
    st.title("EngineeringOS")
    if st.session_state.pop("login_expired", False):
        st.info("Your login has ended. Please log in again.")
    if HAS_DEMO:
        show_demo()
    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")
    if submitted:
        response = call_backend(
            "POST",
            "/auth/login",
            data={"username": email, "password": password},
            headers=visitor_headers(),
        )
        if response.status_code == 200:
            st.session_state.token = response.json()["access_token"]
            st.session_state.email = email.strip().lower()
            st.rerun()
        if response.status_code == 429:
            st.error(response.json()["detail"])
        else:
            st.error("Wrong email or password.")


def get_with_login(path: str, **kwargs) -> httpx.Response:
    return call_with_login("GET", path, **kwargs)


def call_with_login(method: str, path: str, **kwargs) -> httpx.Response:
    """Ask the backend, and go to the login page if the login has ended."""
    response = call_backend(method, path, **kwargs)
    if response.status_code == 401:
        log_out()
        st.session_state.login_expired = True
        st.rerun()
    return response


def show_sidebar() -> None:
    with st.sidebar:
        st.write("Logged in as")
        st.text(st.session_state.email)
        st.button("Log out", on_click=log_out)


def open_project(project: dict, page: str) -> None:
    st.session_state.project = project
    st.session_state.page = page


def close_project() -> None:
    del st.session_state.project
    st.session_state.pop("action_id", None)
    forget_dashboard()
    open_report(None)


def open_page(page: str) -> None:
    st.session_state.page = page
    st.session_state.pop("action_id", None)


def open_report(report_id: int | None) -> None:
    st.session_state.report_id = report_id


def forget_dashboard() -> None:
    st.session_state.pop("dashboard", None)


def show_page_buttons(current: str) -> None:
    """The buttons at the top, to go to the other pages of this project."""
    others = {page: name for page, name in PAGES.items() if page != current}
    columns = st.columns(len(PAGES))
    columns[0].button("All projects", on_click=close_project, width="stretch")
    for column, (page, name) in zip(columns[1:], others.items(), strict=True):
        column.button(name, on_click=open_page, args=[page], width="stretch")


def show_dashboard() -> None:
    project = st.session_state.project
    show_page_buttons("dashboard")
    st.button("Refresh", on_click=forget_dashboard)

    # Streamlit runs this file again after every click. Keep the data, so that
    # only "Refresh" asks Jira and GitHub again.
    if "dashboard" not in st.session_state:
        with st.spinner("Reading Jira and GitHub..."):
            response = get_with_login(
                f"/projects/{project['id']}/dashboard", timeout=45
            )
        if response.status_code == 404:
            st.error("You cannot open this project any more.")
            return
        response.raise_for_status()
        st.session_state.dashboard = response.json()
    render_dashboard(project, st.session_state.dashboard)


def show_ask_page() -> None:
    project = st.session_state.project
    path = f"/projects/{project['id']}/investigations"
    show_page_buttons("ask")

    st.title("Ask the AI")
    st.text(project["name"])
    with st.form("ask"):
        question = st.text_input(
            "Your question", value="Why is this project delayed?", max_chars=500
        )
        if st.form_submit_button("Ask", type="primary"):
            start_report(path, question)

    response = get_with_login(path)
    if response.status_code == 404:
        st.error("You cannot open this project any more.")
        return
    response.raise_for_status()
    show_history(response.json())
    if st.session_state.get("report_id"):
        show_report(path)


def show_documents_page() -> None:
    project = st.session_state.project
    path = f"/projects/{project['id']}/documents"
    show_page_buttons("documents")

    st.title("Documents")
    st.text(project["name"])
    st.caption(
        "The AI can use the text of these files in its reports. Pictures are not read."
    )

    def upload(name: str, data: bytes) -> str | None:
        response = call_with_login(
            "POST", path, files={"file": (name, data)}, timeout=60
        )
        if response.status_code in (403, 404, 409, 422):
            detail = response.json()["detail"]
            return detail if isinstance(detail, str) else "This file cannot be used."
        response.raise_for_status()
        return None

    def delete(document_id: int) -> None:
        # 404 means that it is already gone, which is what the user wanted.
        call_backend("DELETE", f"{path}/{document_id}")

    can_change = project["role"] in ("member", "lead")
    if can_change:
        render_upload(upload)
    response = get_with_login(path)
    if response.status_code == 404:
        st.error("You cannot open this project any more.")
        return
    response.raise_for_status()
    documents = response.json()
    render_documents(documents, can_change, delete)

    if any(document["status"] == "processing" for document in documents):
        # Look every 2 seconds if a file is ready, and then draw the page again.
        @st.fragment(run_every=2)
        def wait() -> None:
            response = get_with_login(path)
            if response.status_code != 200 or response.json() != documents:
                st.rerun()

        wait()


def refusal(response: httpx.Response) -> str | None:
    """Why the backend did not save a decision, or nothing if it did."""
    if response.status_code == 422:
        return "Please fill in both fields, with at least 3 characters."
    if response.status_code in (403, 404, 409):
        return response.json()["detail"]
    response.raise_for_status()
    return None


def show_memory_page() -> None:
    project = st.session_state.project
    path = f"/projects/{project['id']}/decisions"
    show_page_buttons("memory")

    st.title("Saved decisions")
    st.text(project["name"])
    st.caption(
        "The AI reads these with every new question. For the status today, it still "
        "reads Jira and GitHub."
    )

    def add(text: str, source: str) -> str | None:
        new = {"text": text, "source": source}
        return refusal(call_with_login("POST", path, json=new))

    def delete(decision_id: int) -> None:
        # 404 means that it is already gone, which is what the user wanted.
        call_backend("DELETE", f"{path}/{decision_id}")

    can_change = project["role"] == "lead"
    if can_change:
        render_add(add)
    response = get_with_login(path)
    if response.status_code == 404:
        st.error("You cannot open this project any more.")
        return
    response.raise_for_status()
    render_decisions(response.json(), can_change, delete)


def show_suggestions(data: dict) -> None:
    suggestions = data["report"]["decisions"]
    if not suggestions:
        return
    project = st.session_state.project
    path = f"/projects/{project['id']}/decisions"

    def approve(number: int) -> str | None:
        chosen = {"investigation_id": data["id"], "number": number}
        return refusal(call_with_login("POST", f"{path}/approve", json=chosen))

    response = get_with_login(path)
    response.raise_for_status()
    saved = [decision["text"] for decision in response.json()]
    render_suggestions(suggestions, saved, project["role"] == "lead", approve)


def draft_task(report_id: int) -> Callable[[int], None]:
    path = f"/projects/{st.session_state.project['id']}/actions"

    def draft(number: int) -> None:
        chosen = {"investigation_id": report_id, "number": number}
        with st.spinner("The AI is writing a draft. Nothing goes to Jira yet..."):
            response = call_with_login("POST", path, json=chosen, timeout=60)
        if response.status_code in (403, 404, 409, 429):
            st.error(response.json()["detail"])
            return
        response.raise_for_status()
        open_page("actions")
        st.session_state.action_id = response.json()["id"]
        st.rerun()

    return draft


def show_actions_page() -> None:
    project = st.session_state.project
    path = f"/projects/{project['id']}/actions"
    show_page_buttons("actions")

    st.title("Jira drafts")
    st.text(project["name"])
    st.caption(
        "Tasks that the AI drafted from its suggested next steps. A task goes to Jira "
        "only after a lead approves it."
    )

    def send(action_id: int, what: str, text: dict | None = None) -> None:
        """Do it, keep the message for the next run, and draw the page again."""
        method, address = "POST", f"{path}/{action_id}/{what}"
        if what == "edit":
            method, address = "PUT", f"{path}/{action_id}"
        response = call_with_login(method, address, json=text, timeout=120)
        problem = None
        if response.status_code == 422:
            problem = (
                "Please write a title (3 to 255 characters) and a description (3 to "
                "5,000 characters)."
            )
        elif response.status_code in (403, 404, 409):
            problem = response.json()["detail"]
        else:
            response.raise_for_status()
        if problem:
            st.session_state.action_problem = (action_id, problem)
        st.session_state.action_id = action_id
        forget_dashboard()  # a new task changes its numbers
        st.rerun()

    response = get_with_login(path)
    if response.status_code == 404:
        st.error("You cannot open this project any more.")
        return
    response.raise_for_status()
    actions = response.json()
    # Show only the draft that the user works on, so nobody approves another one.
    chosen = [a for a in actions if a["id"] == st.session_state.get("action_id")]
    if chosen and len(actions) > 1:
        st.button("Show all drafts", on_click=open_page, args=["actions"])
        actions = chosen
    problem = st.session_state.pop("action_problem", None)
    status = {action["id"]: action["status"] for action in actions}
    if problem and status.get(problem[0]) in ("running", "created"):
        # The second click of a double click was refused, but the first one worked.
        problem = None
    render_actions(actions, project["role"], project["jira_project_key"], send, problem)

    if "running" in status.values():
        # Look every 2 seconds if Jira has answered, and then draw the page again.
        @st.fragment(run_every=2)
        def wait() -> None:
            response = get_with_login(path)
            newest = response.json() if response.status_code == 200 else []
            if status != {action["id"]: action["status"] for action in newest}:
                forget_dashboard()
                st.rerun()

        wait()


def start_report(path: str, question: str, follows_id: int | None = None) -> bool:
    new = {"question": question, "follows_id": follows_id}
    response = call_with_login("POST", path, json=new)
    if response.status_code == 202:
        open_report(response.json()["id"])
        return True
    if response.status_code == 429:
        st.error(response.json()["detail"])
    elif response.status_code == 422:
        st.error("Please write a question with 3 to 500 characters.")
    elif response.status_code == 404:
        st.error("You cannot open this project any more.")
    else:
        response.raise_for_status()
    return False


def show_history(reports: list[dict]) -> None:
    if not reports:
        return

    def name(report_id: int) -> str:
        report = by_id[report_id]
        asked_at = datetime.fromisoformat(report["created_at"])
        failed = " (failed)" if report["status"] == "failed" else ""
        follow_up = "↳ " if report["follows_id"] else ""
        question = f"{follow_up}{report['question']}{failed}"
        return f"{asked_at:%d %b, %H:%M}: {question}"

    by_id = {report["id"]: report for report in reports}
    chosen = st.session_state.get("report_id")
    # A new key makes a new box, so it always shows the report that is open.
    key = f"history-{chosen}"
    st.selectbox(
        "Earlier questions",
        list(by_id),
        index=list(by_id).index(chosen) if chosen in by_id else None,
        format_func=name,
        placeholder="Open an old report",
        key=key,
        on_change=lambda: open_report(st.session_state[key]),
    )


# What the page says while each step of the backend runs.
STEPS = {
    "planner": "Step 1 of 4: The AI is planning what to look for",
    "collect": "Step 2 of 4: Reading Jira and the other sources",
    "analyst": "Step 3 of 4: The AI is writing the report",
    "verifier": "Step 4 of 4: The AI is checking the proof of each sentence",
    "rewrite": "The check found a problem, so the AI is writing the report again",
}


def show_report(path: str) -> None:
    report_path = f"{path}/{st.session_state.report_id}"

    def load() -> dict:
        response = get_with_login(report_path)
        response.raise_for_status()
        return response.json()

    data = load()
    if data["status"] in ("queued", "running"):
        # Ask the backend again every 2 seconds. Only this part of the page runs
        # again, not the whole page.
        @st.fragment(run_every=2)
        def wait() -> None:
            newest = load()
            if newest["status"] not in ("queued", "running"):
                st.rerun()
            step = STEPS.get(newest["step"], "Starting")
            st.info(f"{step}. Please wait.")

        wait()
        return

    st.header("Report")
    show_conversation(data["earlier"])
    st.text(data["question"])
    if data["status"] == "failed":
        st.error("The report could not be made.")
        st.text(data["error"])
        if st.button("Try again") and start_report(
            path, data["question"], data["follows_id"]
        ):
            st.rerun()
        return
    project = st.session_state.project
    can_draft = project["role"] in ("member", "lead") and project["jira_project_key"]
    render_report(data, draft_task(data["id"]) if can_draft else None)
    show_suggestions(data)
    show_follow_up(path, data["id"])


def show_conversation(earlier: list[dict]) -> None:
    for item in earlier:
        with st.container(border=True):
            asked_at = datetime.fromisoformat(item["created_at"])
            st.caption(f"Asked before, on {asked_at:%d %b %Y at %H:%M}")
            st.text(item["question"])
            st.text(item["answer"])
            st.button(
                "Open this report",
                key=f"earlier-{item['id']}",
                on_click=open_report,
                args=[item["id"]],
            )


def show_follow_up(path: str, report_id: int) -> None:
    st.subheader("Ask a follow-up")
    st.caption(
        "The AI remembers this answer and the 2 before it. It reads Jira and GitHub "
        "again, and sees what changed."
    )
    with st.form(f"follow-up-{report_id}"):
        question = st.text_input(
            "Your follow-up question",
            placeholder="Has that blocker changed?",
            max_chars=500,
        )
        submitted = st.form_submit_button("Ask follow-up", type="primary")
    if submitted and start_report(path, question, report_id):
        st.rerun()


def show_projects() -> None:
    response = get_with_login("/projects")
    response.raise_for_status()

    st.title("Your projects")
    projects = response.json()
    if not projects:
        st.info("You are not a member of any project yet.")
    for project in projects:
        with st.container(border=True):
            # st.text shows the words exactly as they are, so a project name
            # cannot add links or pictures to the page.
            st.text(project["name"])
            details = [
                f"Your role: {project['role']}",
                f"Jira: {project['jira_project_key'] or 'not connected'}",
                f"GitHub: {project['github_repo'] or 'not connected'}",
                f"Slack: {'connected' if project['slack_channel_id'] else 'not connected'}",
            ]
            st.text("\n".join(details))
            with st.container(horizontal=True):
                for page, name in PAGES.items():
                    st.button(
                        "Open dashboard" if page == "dashboard" else name,
                        key=f"{page}-{project['id']}",
                        on_click=open_project,
                        args=[project, page],
                    )


# The dashboard has tables, so it uses the full width of the window.
is_dashboard = "project" in st.session_state and st.session_state.page == "dashboard"
layout = "wide" if is_dashboard else "centered"
st.set_page_config(page_title="EngineeringOS", layout=layout)
if "token" in st.session_state:
    show_sidebar()
    if "project" in st.session_state and st.session_state.page == "ask":
        show_ask_page()
    elif "project" in st.session_state and st.session_state.page == "documents":
        show_documents_page()
    elif "project" in st.session_state and st.session_state.page == "memory":
        show_memory_page()
    elif "project" in st.session_state and st.session_state.page == "actions":
        show_actions_page()
    elif "project" in st.session_state:
        show_dashboard()
    else:
        show_projects()
else:
    show_login()
