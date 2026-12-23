"""The screens. This part only talks to the backend, never to the database."""

import os

import httpx
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


def call_backend(method: str, path: str, **kwargs) -> httpx.Response:
    headers = {}
    if "token" in st.session_state:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        response = httpx.request(
            method, BACKEND_URL + path, headers=headers, timeout=10, **kwargs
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


def show_projects() -> None:
    response = call_backend("GET", "/projects")
    if response.status_code == 401:
        log_out()
        st.session_state.login_expired = True
        st.rerun()
    response.raise_for_status()

    with st.sidebar:
        st.write("Logged in as")
        st.text(st.session_state.email)
        st.button("Log out", on_click=log_out)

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


st.set_page_config(page_title="EngineeringOS")
if "token" in st.session_state:
    show_projects()
else:
    show_login()
