"""Draws the decisions that a lead has saved, with buttons to add and delete them."""

import re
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


# Words that say nothing about what was decided.
SMALL_WORDS = re.compile(
    r"\b(?:a|an|and|are|as|at|be|before|by|can|decided|for|from|has|have|in|is|it|its"
    r"|must|not|of|on|only|or|requires|required|stated|than|that|the|this|to|was|we"
    r"|were|when|which|who|will|with|written|wrote|you)\b"
)
MONTHS = r"January|February|March|April|May|June|July|August|September|October"
DATE = re.compile(rf"\b\d{{1,2}} (?:{MONTHS}|November|December) \d{{4}}\b")
FILE_NAME = re.compile(r"\S+\.(?:pdf|docx|txt|md)\b(?:, page \d+)?")
SAME_WORDS = 0.6  # tried with real suggestions, see evals/results/phase-6-memory.md


def main_words(text: str) -> set[str]:
    text = FILE_NAME.sub(" ", DATE.sub(" ", text)).lower()
    return set(re.findall(r"[a-z0-9]+", SMALL_WORDS.sub(" ", text)))


def find_similar(text: str, saved: list[str]) -> str | None:
    """A saved decision that shares most of its main words with this text.

    It cannot know if the meaning is the same: a new decision that replaces an old one
    has similar words too. So use it only for a note, and never to hide something."""
    words = main_words(text)
    for other in saved:
        shorter = min(len(words), len(main_words(other)))
        if shorter and len(words & main_words(other)) / shorter >= SAME_WORDS:
            return other
    return None


def render_suggestions(
    suggestions: list[dict],
    saved: list[str],
    can_approve: bool,
    approve: Callable[[int], str | None],
) -> None:
    """Decisions that the AI found in the documents. They are not saved yet."""
    if not suggestions:
        return
    new, similar = [], []
    for number, suggestion in enumerate(suggestions):
        text = suggestion["text"]
        like = None if text in saved else find_similar(text, saved)
        (similar if like else new).append((number, suggestion, like))

    def show(items: list[tuple[int, dict, str | None]]) -> None:
        for number, suggestion, like in items:
            with st.container(border=True):
                st.text(suggestion["text"])
                st.text(f"Source: {suggestion['source']}")
                if like:
                    st.text(f"You already saved: {like}")
                if suggestion["text"] in saved:
                    st.badge("Saved", color="green")
                elif not can_approve:
                    st.caption("Only a lead can save it.")
                elif st.button("Save this decision", key=f"approve-{number}"):
                    if problem := approve(number):
                        st.error(problem)
                    else:
                        st.rerun()

    if new:
        st.subheader("Decisions you can save")
        st.caption(
            "The AI found these in your documents. If a lead saves one, later answers "
            "can use it. Check it first."
        )
        show(new)
    if similar:
        with st.expander(f"Similar to a decision you already saved ({len(similar)})"):
            st.caption("Save one only if it says something new.")
            show(similar)
