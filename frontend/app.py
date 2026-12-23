"""The screens. This part only talks to the backend, never to the database."""

import os

import httpx
import streamlit as st
from dashboard import render_dashboard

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
    """Ask the backend, and go to the login page if the login has ended."""
    response = call_backend("GET", path, **kwargs)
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


def open_project(project: dict) -> None:
    st.session_state.project = project


def close_project() -> None:
    del st.session_state.project
    forget_dashboard()


def forget_dashboard() -> None:
    st.session_state.pop("dashboard", None)


def show_dashboard() -> None:
    project = st.session_state.project
    back, refresh, _ = st.columns([1, 1, 3])
    back.button("All projects", on_click=close_project, width="stretch")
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
            st.button(
                "Open dashboard",
                key=f"open-{project['id']}",
                on_click=open_project,
                args=[project],
            )


# The dashboard has tables, so it uses the full width of the window.
layout = "wide" if "project" in st.session_state else "centered"
st.set_page_config(page_title="EngineeringOS", layout=layout)
if "token" in st.session_state:
    show_sidebar()
    if "project" in st.session_state:
        show_dashboard()
    else:
        show_projects()
else:
    show_login()
