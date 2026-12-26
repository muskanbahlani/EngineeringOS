"""The screens. This part only talks to the backend, never to the database."""

import os
from datetime import datetime

import httpx
import streamlit as st
from dashboard import render_dashboard
from documents import render_documents, render_upload
from report import render_report

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


def call_backend(method: str, path: str, timeout: int = 10, **kwargs) -> httpx.Response:
    headers = {}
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


def show_login() -> None:
    st.title("EngineeringOS")
    if st.session_state.pop("login_expired", False):
        st.info("Your login has ended. Please log in again.")
    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")
    if submitted:
        response = call_backend(
            "POST", "/auth/login", data={"username": email, "password": password}
        )
        if response.status_code == 200:
            st.session_state.token = response.json()["access_token"]
            st.session_state.email = email.strip().lower()
            st.rerun()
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
    forget_dashboard()
    open_report(None)


def open_page(page: str) -> None:
    st.session_state.page = page


def open_report(report_id: int | None) -> None:
    st.session_state.report_id = report_id


def forget_dashboard() -> None:
    st.session_state.pop("dashboard", None)


def show_dashboard() -> None:
    project = st.session_state.project
    back, ask, documents, refresh, _ = st.columns([1, 1, 1, 1, 1])
    back.button("All projects", on_click=close_project, width="stretch")
    ask.button("Ask the AI", on_click=open_page, args=["ask"], width="stretch")
    documents.button(
        "Documents", on_click=open_page, args=["documents"], width="stretch"
    )
    refresh.button("Refresh", on_click=forget_dashboard, width="stretch")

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
    back, dashboard, documents, _ = st.columns([1, 1, 1, 2])
    back.button("All projects", on_click=close_project, width="stretch")
    dashboard.button(
        "Dashboard", on_click=open_page, args=["dashboard"], width="stretch"
    )
    documents.button(
        "Documents", on_click=open_page, args=["documents"], width="stretch"
    )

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
    back, dashboard, ask, _ = st.columns([1, 1, 1, 2])
    back.button("All projects", on_click=close_project, width="stretch")
    dashboard.button(
        "Dashboard", on_click=open_page, args=["dashboard"], width="stretch"
    )
    ask.button("Ask the AI", on_click=open_page, args=["ask"], width="stretch")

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


def start_report(path: str, question: str) -> bool:
    response = call_with_login("POST", path, json={"question": question})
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
        return f"{asked_at:%d %b, %H:%M}: {report['question']}{failed}"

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
    "collect": "Step 2 of 4: Reading Jira, GitHub and your documents",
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
    st.text(data["question"])
    if data["status"] == "failed":
        st.error("The report could not be made.")
        st.text(data["error"])
        if st.button("Try again") and start_report(path, data["question"]):
            st.rerun()
        return
    render_report(data)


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
            ]
            st.text("\n".join(details))
            with st.container(horizontal=True):
                st.button(
                    "Open dashboard",
                    key=f"open-{project['id']}",
                    on_click=open_project,
                    args=[project, "dashboard"],
                )
                st.button(
                    "Ask the AI",
                    key=f"ask-{project['id']}",
                    on_click=open_project,
                    args=[project, "ask"],
                )
                st.button(
                    "Documents",
                    key=f"documents-{project['id']}",
                    on_click=open_project,
                    args=[project, "documents"],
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
    elif "project" in st.session_state:
        show_dashboard()
    else:
        show_projects()
else:
    show_login()
