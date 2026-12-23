"""Draws the dashboard. It only shows numbers that the backend has counted."""

from datetime import date, datetime

import streamlit as st

REVIEW_STATUS = {
    "waiting_for_review": "Waiting for review",
    "changes_requested": "Changes requested",
    "approved": "Approved",
    "draft": "Draft",
}
TASK_LINK = st.column_config.LinkColumn("Task", display_text=r"/browse/(.+)$")
PULL_LINK = st.column_config.LinkColumn("PR", display_text=r"/pull/(\d+)$")
COMMIT_LINK = st.column_config.LinkColumn("Commit", display_text=r"/commit/(.{7})")
DATE = st.column_config.DateColumn(format="D MMM YYYY")


def render_dashboard(project: dict, data: dict) -> None:
    st.title("Dashboard")
    st.text(project["name"])
    fetched_at = datetime.fromisoformat(data["fetched_at"])
    st.caption(f"Last read on {fetched_at:%d %b %Y at %H:%M}")

    show_problem("Jira", "Task", data["tasks"])
    show_problem("GitHub", "Pull request", data["pull_requests"])
    show_numbers(data["task_facts"], data["pull_request_facts"])
    if data["task_facts"]:
        show_tasks(data)
    if data["pull_request_facts"]:
        show_pull_requests(data["pull_requests"]["records"])
    show_commits(data["commits"])


def show_problem(source: str, what: str, section: dict) -> None:
    if section["state"] == "failed":
        st.warning(f"{what} data is missing. {section['message']}")
    elif section["state"] == "not_connected":
        st.info(f"{source} is not connected to this project.")
    elif source == "Jira" and not section["records"]:
        st.info("Jira sent no tasks. The project is empty, or the key cannot see it.")


def show_numbers(tasks: dict | None, pulls: dict | None) -> None:
    def number(facts: dict | None, name: str) -> int | str:
        # A dash means "we do not know". Showing 0 would be wrong.
        return len(facts[name]) if facts else "–"

    first, second = st.columns(4), st.columns(4)
    first[0].metric("Done", number(tasks, "done"))
    first[1].metric("In progress", number(tasks, "in_progress"))
    first[2].metric("Blocked", number(tasks, "blocked"))
    first[3].metric("To do", number(tasks, "to_do"))
    second[0].metric("Overdue", number(tasks, "overdue"))
    second[1].metric("Waiting for another task", number(tasks, "waiting"))
    second[2].metric("PRs waiting for review", number(pulls, "waiting_for_review"))
    second[3].metric("Draft PRs", number(pulls, "draft"))


def show_tasks(data: dict) -> None:
    facts = data["task_facts"]
    tasks = {task["record_id"]: task for task in data["tasks"]["records"]}
    today = date.fromisoformat(data["today"])

    st.subheader("Blocked tasks")
    st.caption('Tasks with the status "Blocked" in Jira.')
    show_table(
        [task_row(tasks[key], blockers=True) for key in facts["blocked"]],
        "No task is blocked.",
    )

    st.subheader("Waiting for another task")
    st.caption("Not marked as blocked, but linked to a task that is not finished.")
    show_table(
        [task_row(tasks[key], blockers=True) for key in facts["waiting"]],
        "No task is waiting for another one.",
    )

    st.subheader("Overdue tasks")
    st.caption("The due date has passed and the task is not done.")
    overdue = []
    for key in facts["overdue"]:
        due = date.fromisoformat(tasks[key]["details"]["due_date"])
        overdue.append({**task_row(tasks[key]), "Days late": (today - due).days})
    overdue.sort(key=lambda row: row["Days late"], reverse=True)
    show_table(overdue, "No task is overdue.")

    with st.expander(f"All tasks ({len(tasks)})"):
        show_table([task_row(task) for task in tasks.values()], "No tasks.")


def task_row(task: dict, blockers: bool = False) -> dict:
    details = task["details"]
    due = details["due_date"]
    row = {
        "Task": task["url"],
        "Name": task["title"],
        "Status": task["status"],
        "Owner": details["owner"] or "No owner",
        "Due date": date.fromisoformat(due) if due else None,
    }
    if blockers:
        open_blockers = [task for task in details["blocked_by"] if not task["done"]]
        # Several names do not fit in the table, so then show only the keys.
        row["Waiting for"] = ", ".join(
            f"{blocker['key']} {blocker['title']}"
            if len(open_blockers) == 1
            else blocker["key"]
            for blocker in open_blockers
        )
    return row


def show_pull_requests(pulls: list[dict]) -> None:
    st.subheader("Open pull requests")
    rows = [
        {
            "PR": pull["url"],
            "Name": pull["title"],
            "Status": REVIEW_STATUS[pull["status"]],
            "Task": ", ".join(pull["details"]["linked_tasks"]) or "No linked task",
            "Opened": datetime.fromisoformat(pull["details"]["created_at"]).date(),
        }
        for pull in pulls
    ]
    show_table(rows, "No pull request is open.", {"PR": PULL_LINK, "Opened": DATE})


def show_commits(section: dict) -> None:
    if section["state"] == "not_connected":
        return
    st.subheader("Newest commits")
    if section["state"] == "failed":
        st.warning(f"Commit data is missing. {section['message']}")
        return
    rows = [
        {
            "Commit": commit["url"],
            "Message": commit["title"],
            "Date": datetime.fromisoformat(commit["source_updated_at"]).date(),
        }
        for commit in section["records"]
    ]
    show_table(rows, "There are no commits.", {"Commit": COMMIT_LINK, "Date": DATE})


def show_table(rows: list[dict], if_empty: str, columns: dict | None = None) -> None:
    if not rows:
        st.text(if_empty)
        return
    # A table shows every value as plain text, so a task name cannot add links
    # or pictures to the page.
    config = columns or {"Task": TASK_LINK, "Due date": DATE}
    # height="content" shows every row, without a second scroll bar.
    st.dataframe(
        rows,
        column_config=config,
        hide_index=True,
        width="stretch",
        height="content",
    )
