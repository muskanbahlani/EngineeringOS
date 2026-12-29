"""Draws the decisions that a lead has saved, with buttons to add and delete them."""

from collections.abc import Callable
from datetime import datetime

import streamlit as st


def render_add(add: Callable[[str, str], str | None]) -> None:
    """Call "add" with the decision and its source. It returns a message if the
    decision was refused."""
    with st.form("add-decision"):
        text = st.text_area("What was decided?", max_chars=500)
        source = st.text_input(
            "Where was it decided?",
            max_chars=200,
            placeholder="Call with the Data Lead, 20 December 2026",
        )
        submitted = st.form_submit_button("Save decision", type="primary")
    if submitted:
        if problem := add(text, source):
            st.error(problem)
        else:
            st.success("Saved. New answers can use it.")


def render_decisions(
    decisions: list[dict], can_change: bool, delete: Callable[[int], None]
) -> None:
    if not decisions:
        st.info("There are no saved decisions yet.")
    for decision in decisions:
        with st.container(border=True):
            # st.text shows the words exactly as they are, without links or pictures.
            st.text(decision["text"])
            st.text(f"Source: {decision['source']}")
            saved = datetime.fromisoformat(decision["created_at"])
            who = decision["approved_by"] or "a user who was deleted"
            st.text(f"Approved by {who} on {saved:%d %b %Y at %H:%M}")
            if can_change:
                with st.popover("Delete"):
                    st.text("New reports will not use this decision any more.")
                    st.button(
                        "Yes, delete it",
                        key=f"delete-{decision['id']}",
                        on_click=delete,
                        args=[decision["id"]],
                    )


def render_suggestions(
    suggestions: list[dict],
    saved: set[str],
    can_approve: bool,
    approve: Callable[[int], str | None],
) -> None:
    """Decisions that the AI found in the documents. They are not saved yet."""
    if not suggestions:
        return
    st.subheader("Decisions you can save")
    st.caption(
        "The AI found these in your documents. If a lead saves one, later answers can "
        "use it. Check it first."
    )
    for number, suggestion in enumerate(suggestions):
        with st.container(border=True):
            st.text(suggestion["text"])
            st.text(f"Source: {suggestion['source']}")
            if suggestion["text"] in saved:
                st.badge("Saved", color="green")
            elif not can_approve:
                st.caption("Only a lead can save it.")
            elif st.button("Save this decision", key=f"approve-{number}"):
                if problem := approve(number):
                    st.error(problem)
                else:
                    st.rerun()
