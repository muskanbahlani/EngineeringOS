"""Draws the drafts of Jira tasks, with buttons to edit, approve and cancel them."""

from collections.abc import Callable
from datetime import datetime

import streamlit as st

STATUS = {
    "pending": ("Waiting for approval", "orange"),
    "running": ("Being created in Jira", "blue"),
    "created": ("Created in Jira", "green"),
    "unclear": ("Not sure if it was created", "red"),
    "cancelled": ("Cancelled", "gray"),
}
EVENTS = {
    "drafted": "asked the AI for this draft",
    "edited": "changed the text",
    "approved": "approved it",
    "created": "The task was created in Jira",
    "not_created": "Jira did not create it",
    "unclear": "The answer was lost, so it is not clear if the task exists",
    "reopened": "looked in Jira and said that the task is not there",
    "cancelled": "cancelled it",
}
BY_THE_APP = ("created", "not_created", "unclear")

# Does one thing with a draft: its ID, what to do, and the text on the screen.
Send = Callable[..., None]


def render_actions(
    actions: list[dict],
    role: str,
    jira_project: str | None,
    send: Send,
    problem: tuple[int, str] | None,
) -> None:
    if not actions:
        st.info(
            "There are no drafts yet. Ask the AI a question, then click **Draft a Jira "
            "task** under one of its suggested next steps."
        )
    for action in actions:
        with st.container(border=True):
            label, color = STATUS[action["status"]]
            st.badge(label, color=color)
            if problem and problem[0] == action["id"]:
                st.error("This did not work.")
                st.text(problem[1])
            if action["status"] == "pending" and role in ("member", "lead"):
                show_form(action, role, jira_project, send)
            else:
                show_text(action)
            if action["status"] == "created":
                st.link_button(f"Open {action['jira_key']}", action["jira_url"])
            if action["status"] == "running" and st.button(
                "Look again", key=f"look-{action['id']}"
            ):
                st.rerun()
            if action["status"] == "unclear":
                show_unclear(action, role, send)
            show_history(action["history"])


def show_text(action: dict) -> None:
    # st.text shows the words exactly as they are, without links or pictures.
    st.text(action["title"])
    st.text(action["description"])


def show_form(action: dict, role: str, jira_project: str | None, send: Send) -> None:
    number, is_lead = action["id"], role == "lead"
    if action["error"]:
        st.warning("The last try did not work. Nothing was created in Jira.")
        st.text(action["error"])
    # A new version gets new boxes, so they always show the saved text.
    key = f"{number}-{action['version']}"
    # Enter must never send the form, because one of its buttons writes to Jira.
    with st.form(f"draft-form-{key}", enter_to_submit=False, border=False):
        title = st.text_input(
            "Title", action["title"], max_chars=255, key=f"title-{key}"
        )
        description = st.text_area(
            "Description",
            action["description"],
            max_chars=5000,
            height="content",
            key=f"description-{key}",
        )
        st.caption(
            f"A lead can create this as a new task in the Jira project {jira_project}, "
            f"with exactly this text and the label {action['label']}."
        )
        with st.container(horizontal=True):
            save = st.form_submit_button("Save changes", key=f"save-{key}")
            approve = is_lead and st.form_submit_button(
                "Approve and create in Jira", type="primary", key=f"approve-{key}"
            )
            cancel = st.form_submit_button("Cancel this draft", key=f"cancel-{key}")
    text = {"title": title, "description": description, "version": action["version"]}
    if cancel:
        send(number, "cancel")
    elif approve:
        with st.spinner("Creating the task in Jira..."):
            send(number, "approve", text)
    elif save:
        send(number, "edit", text)


def show_unclear(action: dict, role: str, send: Send) -> None:
    st.warning(
        "Jira may have created this task, but its answer was lost. To avoid a second "
        "one, the app does not try again by itself."
    )
    if action["error"]:
        st.text(action["error"])
    st.text(f"Search in Jira for the label {action['label']}.")
    if role != "lead":
        st.caption("Only a lead can decide what happens next.")
        return
    with st.container(horizontal=True):
        if st.button("Look in Jira for me", key=f"check-{action['id']}"):
            send(action["id"], "check")
        if st.button(
            "It is not in Jira, go back to the draft", key=f"re-{action['id']}"
        ):
            send(action["id"], "reopen")


def show_history(history: list[dict]) -> None:
    with st.expander("History"):
        for item in history:
            at = f"{datetime.fromisoformat(item['created_at']):%d %b %Y, %H:%M}"
            who = item["user_email"] or "a user"
            what = EVENTS[item["event"]]
            line = what if item["event"] in BY_THE_APP else f"{who} {what}"
            if item["jira_key"] and item["event"] == "created":
                line += f" as {item['jira_key']}"
            st.text(f"{at}: {line}")
            if item["note"]:
                st.text(f"   {item['note']}")
            if item["event"] in ("drafted", "edited", "approved"):
                with st.popover("The text then"):
                    show_text(item)
