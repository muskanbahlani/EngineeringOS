"""Draws one AI report. Every link and every quoted text comes from the evidence,
never from the AI."""

from collections.abc import Callable
from datetime import datetime

import streamlit as st

KINDS = {
    "fact": ("Written in a source", "blue"),
    "inference": ("Worked out by the AI", "orange"),
}
CHECKS = {
    "supported": ("Proof checked", "green"),
    "weak": ("Weak proof", "yellow"),
    "not_checked": ("Proof not checked", "gray"),
}
SOURCES = {"github": "GitHub", "documents": "your documents", "slack": "Slack"}


def render_report(data: dict, draft_task: Callable[[int], None] | None = None) -> None:
    """ "draft_task" gets the number of a next step. Without it, there is no button."""
    report = data["report"]
    evidence = {item["evidence_id"]: item for item in data["evidence"]}

    if report["understood_as"]:
        st.text(f"The AI understood it as: {report['understood_as']}")
    if data["status"] == "partial":
        st.warning("This report is not complete, because some data is missing.")
    show_list(report["missing"])

    if report["second_check"] == "failed":
        st.info(
            "The AI was too busy to check its own proof this time. Open the proof "
            "yourself, or ask again."
        )

    # The words of the AI are always shown with st.text. It shows them exactly as
    # they are, so they cannot add links or pictures to the page.
    st.subheader("Short answer")
    st.text(report["answer"])
    if report["answer_why_weak"]:
        st.badge("Weak proof", color="yellow")
        st.text(f"The check says: {report['answer_why_weak']}")

    st.subheader("Findings")
    st.caption("Open the proof under each finding to check it.")
    if not report["findings"]:
        st.text("There are no findings with proof.")
    for number, finding in enumerate(report["findings"]):
        with st.container(border=True):
            label, color = KINDS[finding["kind"]]
            with st.container(horizontal=True):
                st.badge(label, color=color)
                if report["second_check"] != "off":
                    check, check_color = CHECKS[finding["check"]]
                    st.badge(check, color=check_color)
            st.text(finding["claim"])
            if finding["why_weak"]:
                st.text(f"The check says: {finding['why_weak']}")
            show_proof(finding["evidence_ids"], evidence, f"finding-{number}")
    if report["removed"]:
        st.caption(
            f"Left out: {len(report['removed'])} sentence(s) of the AI, because they "
            "had no proof, held a link, or named a task or proof that does not exist."
        )

    st.subheader("What we could not confirm")
    show_list(report["not_confirmed"], "The AI did not name anything.")

    st.subheader("Suggested next steps")
    if not report["next_steps"]:
        st.text("There are no suggestions.")
    for number, step in enumerate(report["next_steps"]):
        with st.container(border=True):
            st.text(step["action"])
            show_proof(step["evidence_ids"], evidence, f"step-{number}")
            if draft_task and st.button("Draft a Jira task", key=f"draft-{number}"):
                draft_task(number)

    show_work(report)
    show_evidence(data["evidence"])
    st.caption(
        "An AI wrote this report, and it can be wrong. It planned to read "
        f"{planned_sources(report['plan'])}."
    )
    st.caption(
        f"Model: {data['model']}. Time: {data['seconds']:.0f} seconds. "
        f"AI calls: {data['ai_calls']}. "
        f"Tokens: {data['tokens_in']:,} in, {data['tokens_out']:,} out."
    )


def planned_sources(plan: dict | None) -> str:
    # Reports from before the AI made plans always read everything.
    names = plan["sources"] if plan else ["github", "documents"]
    return ", ".join(["Jira", *(SOURCES[name] for name in names)])


def show_work(report: dict) -> None:
    """How the report was made: the plan, and what the second check found."""
    plan = report["plan"]
    if plan is None:  # a report from before the AI made plans
        return
    with st.expander("How the AI made this report"):
        st.text(f"1. It planned to read: {planned_sources(plan)}.")
        if plan["search_phrases"]:
            st.text("It searched your documents for:")
            show_list(plan["search_phrases"])
        if plan["points"]:
            st.text("It decided that a full answer needs:")
            show_list(plan["points"])
        st.text("2. It wrote the report.")
        if report["second_check"] == "done":
            st.text("3. It read the proof of each sentence again.")
        if report["rewritten"]:
            st.text("4. The check found a problem, so it wrote the report again.")
        if report["not_supported"]:
            st.text("Sentences removed, because the proof did not support them:")
            for item in report["not_supported"]:
                st.text(f"• {item['claim']}\n   Why: {item['reason']}")
        if report["steps_removed"]:
            st.text("Suggested next steps removed by the check:")
            for item in report["steps_removed"]:
                st.text(f"• {item['claim']}\n   Why: {item['reason']}")


def show_list(items: list[str], if_empty: str | None = None) -> None:
    if items:
        st.text("\n".join(f"• {item}" for item in items))
    elif if_empty:
        st.text(if_empty)


def show_proof(evidence_ids: list[str], evidence: dict, key: str) -> None:
    with st.container(horizontal=True, key=key):
        for evidence_id in dict.fromkeys(evidence_ids):  # removes repeats
            item = evidence[evidence_id]
            if item["url"]:
                st.link_button(proof_name(item), item["url"])
            else:
                # It has no web page, so show what the AI read.
                with st.popover(proof_name(item)):
                    if item["source"] == "document":
                        st.caption("The document starts with:")
                    st.text(item["title"])
                    if item["source"] == "document":
                        st.caption("The part that the AI read:")
                    st.text(item["content"])


def proof_name(item: dict) -> str:
    if item["record_type"] == "pull_request":
        return f"PR {item['record_id'].removeprefix('#')}"
    if item["record_type"] == "commit":
        return f"Commit {item['record_id']}"
    return item["record_id"]


def show_evidence(evidence: list[dict]) -> None:
    with st.expander(f"Everything the AI could read ({len(evidence)} records)"):
        st.caption("Saved when you asked. The sources may have changed since then.")
        rows = [
            {
                "Record": proof_name(item),
                "Link": item["url"],
                "Name": item["title"],
                "What it said": item["content"],
                "Last changed": item["source_updated_at"]
                and datetime.fromisoformat(item["source_updated_at"]).date(),
            }
            for item in evidence
        ]
        columns = {
            "Link": st.column_config.LinkColumn(display_text="Open"),
            "Last changed": st.column_config.DateColumn(format="D MMM YYYY"),
        }
        st.dataframe(rows, column_config=columns, hide_index=True, width="stretch")
