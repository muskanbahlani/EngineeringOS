"""Draws the list of project documents, with buttons to add and delete them."""

from collections.abc import Callable
from datetime import datetime

import streamlit as st

FILE_TYPES = ["pdf", "docx", "txt", "md"]
STATUS = {
    "ready": ("Ready", "green"),
    "processing": ("Being read", "blue"),
    "failed": ("Failed", "red"),
}


def render_upload(upload: Callable[[str, bytes], str | None]) -> None:
    """Call "upload" for each file. It returns a message if the file was refused."""
    with st.form("upload", clear_on_submit=True):
        files = st.file_uploader(
            "Add documents (up to 10 MB each)",
            type=FILE_TYPES,
            accept_multiple_files=True,
        )
        submitted = st.form_submit_button("Add to project", type="primary")
    if not submitted:
        return
    if not files:
        st.error("Choose a PDF, DOCX, TXT or MD file first.")
    for file in files:
        with st.spinner("Reading the file..."):
            problem = upload(file.name, file.getvalue())
        if problem:
            # The name comes from the user, so st.text shows it as plain text.
            st.error("A file was not added.")
            st.text(f"{file.name}: {problem}")


def render_documents(
    documents: list[dict], can_change: bool, delete: Callable[[int], None]
) -> None:
    if not documents:
        st.info("This project has no documents yet.")
    for document in documents:
        with st.container(border=True):
            label, color = STATUS[document["status"]]
            st.badge(label, color=color)
            st.text(document["filename"])
            if document["error"]:
                st.text(document["error"])
            added = datetime.fromisoformat(document["created_at"])
            st.caption(f"Added on {added:%d %b %Y at %H:%M}")
            if can_change:
                with st.popover("Delete"):
                    st.text("New reports will not use this document any more.")
                    st.button(
                        "Yes, delete it",
                        key=f"delete-{document['id']}",
                        on_click=delete,
                        args=[document["id"]],
                    )
