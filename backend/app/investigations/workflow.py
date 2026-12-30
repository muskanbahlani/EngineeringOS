"""Answers one question in small steps. LangGraph runs them in this order:

    planner -> collect -> analyst -> check_ids -> verifier -> finish
                             ^                       |
                             |___ once at most ______|

Three steps use AI: planner, analyst and verifier. The others are plain Python.
"""

import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.connectors.http import SourceError
from app.connectors.models import SlackThread
from app.connectors.slack import fetch_threads
from app.dashboard.service import (
    Dashboard,
    Section,
    build_dashboard,
    read_section,
)
from app.db.models import Project
from app.db.session import SessionLocal
from app.investigations import planner, prompts, verifier
from app.investigations.ai import ask_ai
from app.investigations.document_search import Found, find_passages
from app.investigations.evidence import (
    Evidence,
    collect_evidence,
    decisions_as_evidence,
    threads_as_evidence,
)
from app.investigations.followup import MAX_EARLIER, Turn, compare, describe_turns
from app.investigations.planner import READ_ALL, FollowUpPlan, Plan
from app.investigations.prompts import (
    AiReport,
    build_data,
    build_facts,
    describe_evidence,
)
from app.investigations.verify import (
    Rejected,
    Report,
    check_report,
    find_ids,
    hide_codes,
)
from app.memory.service import list_decisions

logger = logging.getLogger(__name__)

# Hard limits for one question. They stop endless loops and surprise costs.
# Planner 1, Analyst 2, Verifier 1, then one more round of Analyst and Verifier.
MAX_AI_CALLS = 6
MAX_SECONDS = 240
PLANNER_SECONDS = 25  # a plan only helps, so do not wait long for it
ANALYST_SECONDS = 120
VERIFIER_SECONDS = 60
# Do not start the second round with less time than this.
SECOND_ROUND_SECONDS = 60

OPTIONAL_STEPS = ("planner", "verifier")


class Result(BaseModel):
    status: Literal["done", "partial", "failed"]
    error: str | None = None
    report: Report | None = None
    evidence: list[Evidence] = []
    model: str | None = None
    ai_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0


@dataclass
class Job:
    """What every step may use. It is not part of the state, so that keys and raw
    data are never written to a trace."""

    project: Project
    question: str  # in the words of the user
    settings: Settings
    steps: Sequence[str]
    on_step: Callable[[str], None]
    result: Result
    earlier: list[Turn]  # the questions before this one, oldest first
    deadline: float

    def seconds_left(self) -> float:
        return self.deadline - time.monotonic()

    def ask[Shape: BaseModel](
        self,
        shape: type[Shape],
        instructions: str,
        parts: dict[str, Any],
        max_seconds: float,
        tries: int = 1,
        thinking: str = "MEDIUM",
    ) -> Shape:
        """Ask the AI, and check that its answer has the right shape."""
        for _ in range(tries):
            seconds = min(max_seconds, self.seconds_left())
            if self.result.ai_calls >= MAX_AI_CALLS or seconds <= 0:
                raise SourceError("The report took too long. Try again.")
            self.result.ai_calls += 1
            reply = ask_ai(
                instructions,
                build_data(parts),
                shape.model_json_schema(),
                self.settings,
                seconds,
                thinking,
            )
            self.result.tokens_in += reply.tokens_in
            self.result.tokens_out += reply.tokens_out
            try:
                return shape.model_validate_json(reply.text)
            except ValidationError as error:
                logger.warning("The AI answer has the wrong shape: %s", error)
        raise SourceError("The AI did not give a usable answer. Try again.")


class State(TypedDict, total=False):
    """What the steps share. Each step reads what it needs and adds its result."""

    question: str  # a follow-up is written out in full by the Planner
    plan: Plan
    evidence: list[Evidence]
    facts: dict[str, Any]
    missing: list[str]  # for the reader of the report
    skipped: list[str]  # only for the AI: what the plan left out
    known_ids: set[str]
    is_partial: bool
    round: int
    draft: AiReport | None
    candidate: Report  # the newest report, before the Verifier has read it
    best: Report  # the best report that the Verifier has read
    rejected: list[Rejected]


def make_plan(state: State, runtime: Runtime[Job]) -> State:
    job = runtime.context
    if "planner" not in job.steps:
        return {"plan": READ_ALL}
    job.on_step("planner")
    instructions = planner.INSTRUCTIONS
    if job.project.slack_channel_id:
        instructions += planner.SLACK_RULE
    if job.earlier:
        return plan_follow_up(state["question"], instructions, job)
    try:
        plan = job.ask(
            Plan,
            instructions,
            {"question": state["question"]},
            PLANNER_SECONDS,
            thinking="LOW",
        )
    except SourceError as error:
        logger.warning("No plan, so everything is read: %s", error)
        plan = READ_ALL
    return {"plan": plan}


def plan_follow_up(question: str, instructions: str, job: Job) -> State:
    """Also write the question in full, so that every later step understands it."""
    earlier = describe_turns(job.earlier)
    try:
        reply = job.ask(
            FollowUpPlan,
            instructions + planner.FOLLOW_UP_RULE,
            {"earlier_questions": earlier, "question": question},
            PLANNER_SECONDS,
            thinking="LOW",
        )
    except SourceError as error:
        logger.warning("No plan for the follow-up, so everything is read: %s", error)
        return {"plan": READ_ALL}
    key = job.project.jira_project_key
    if not find_ids(reply.question, key) <= find_ids(f"{earlier} {question}", key):
        logger.warning("The Planner named a record that nobody spoke about")
        return {"plan": READ_ALL}
    # It may ask what changed, so read GitHub again too, whatever the plan says.
    sources = list(dict.fromkeys(["github", *reply.plan.sources]))
    plan = reply.plan.model_copy(update={"sources": sources})
    return {"plan": plan, "question": reply.question}


def collect(state: State, runtime: Runtime[Job]) -> State:
    """Read the sources and count the facts. No AI is used here."""
    job, question, plan = runtime.context, state["question"], state["plan"]
    job.on_step("collect")
    key = job.project.jira_project_key
    dashboard = build_dashboard(job.project, job.settings)
    skipped = []
    if not needs_github(plan, question, key, dashboard):
        dashboard = without_github(dashboard)
        skipped.append("GitHub was not read, because the plan did not ask for it.")
    if "documents" in plan.sources:
        phrases = plan.search_phrases
        if job.earlier and question == job.question:
            # The Planner did not write it out. "Why is that?" alone finds nothing.
            phrases = [*phrases, job.earlier[-1].question]
        found = find_passages(job.project, question, dashboard, phrases)
    else:
        found = Found()
        skipped.append("Documents were not read, because the plan did not ask for it.")

    # Without a channel, the AI may still have to answer a question about Slack.
    slack: Section[SlackThread] = Section(state="skipped")
    if not job.project.slack_channel_id:
        skipped.append("Slack is not connected to this project.")
        sources = [name for name in plan.sources if name != "slack"]
        plan = plan.model_copy(update={"sources": sources})
    elif "slack" in plan.sources:
        slack, slack_note = read_slack(job.project.slack_channel_id, job.settings)
    else:
        skipped.append("Slack was not read, because the plan did not ask for it.")

    evidence, notes = collect_evidence(dashboard, found.passages)
    evidence += threads_as_evidence(
        slack.records, len(evidence) + 1, dashboard.fetched_at.tzinfo
    )
    missing = find_missing_data(dashboard) + notes
    if slack.state == "failed":
        missing.append(f"Slack messages are missing. {slack.message}")
    elif slack.state == "ok" and slack_note:
        missing.append(slack_note)
    if found.note:
        missing.append(found.note)
    if not evidence:
        # Without evidence the AI could only guess, so do not ask it.
        raise SourceError(" ".join(["There is no data to read.", *missing]))

    with SessionLocal() as db:
        decisions = list_decisions(db, job.project.id)
    evidence += decisions_as_evidence(decisions, len(evidence) + 1)
    for turn in job.earlier:
        evidence.append(compare(turn, dashboard, len(evidence) + 1))

    # All records we read, also those that were too many for the AI.
    known_ids = {
        record.record_id
        for section in (dashboard.tasks, dashboard.pull_requests)
        for record in section.records
    }
    if dashboard.tasks.state == "ok":
        # Only tasks: we read open pull requests, so a closed one can still exist.
        asked = {i for i in find_ids(question, key) if not i.startswith("#")}
        missing += [f"{i} was not found in Jira." for i in sorted(asked - known_ids)]
    # The evidence can also name other records, such as a merged pull request in a
    # commit message, or the task of a pull request while Jira is off.
    for item in evidence:
        known_ids |= find_ids(f"{item.title}\n{item.content}", key)

    job.result.evidence = evidence
    sections = (dashboard.tasks, dashboard.pull_requests, dashboard.commits, slack)
    return {
        "plan": plan,
        "evidence": evidence,
        "facts": build_facts(dashboard),
        "missing": missing,
        "skipped": skipped,
        "known_ids": known_ids,
        "is_partial": found.failed or any(s.state == "failed" for s in sections),
    }


def read_slack(channel_id: str, settings: Settings) -> tuple[Section[SlackThread], str]:
    note = ""

    def fetch() -> list[SlackThread]:
        nonlocal note
        threads, note = fetch_threads(channel_id, settings)
        return threads

    return read_section("Slack", True, fetch), note


def needs_github(
    plan: Plan, question: str, project_key: str | None, dashboard: Dashboard
) -> bool:
    names_pull_request = any(
        name.startswith("#") for name in find_ids(question, project_key)
    )
    # Without Jira, GitHub is the best source that is left.
    return (
        "github" in plan.sources or names_pull_request or dashboard.tasks.state != "ok"
    )


def without_github(dashboard: Dashboard) -> Dashboard:
    skipped = Section(state="skipped")
    return dashboard.model_copy(
        update={
            "pull_requests": skipped,
            "commits": skipped,
            "pull_request_facts": None,
        }
    )


def find_missing_data(dashboard: Dashboard) -> list[str]:
    missing = []
    for name, source, section in (
        ("Jira task", "Jira", dashboard.tasks),
        ("GitHub pull request", "GitHub", dashboard.pull_requests),
        ("GitHub commit", None, dashboard.commits),
    ):
        if section.state == "failed":
            missing.append(f"{name} data is missing. {section.message}")
        elif section.state == "not_connected" and source:
            missing.append(f"{source} is not connected to this project.")
    return missing


def write_report(state: State, runtime: Runtime[Job]) -> State:
    """The Analyst: explain what is happening, with proof."""
    job, points = runtime.context, state["plan"].points
    rejected = state.get("rejected", [])
    job.on_step("rewrite" if rejected else "analyst")
    instructions = prompts.INSTRUCTIONS
    parts = {
        "evidence": describe_evidence(state["evidence"]),
        "counted_facts": state["facts"],
        "missing_data": state["missing"] + state["skipped"],
        "question": state["question"],
    }
    if any(item.source == "memory" for item in state["evidence"]):
        instructions += prompts.MEMORY_RULE
    if any(item.source == "slack" for item in state["evidence"]):
        instructions += prompts.SLACK_RULE
    if job.earlier:
        instructions += prompts.FOLLOW_UP_RULE
        parts["earlier_questions"] = describe_turns(job.earlier)
    if points:
        instructions += prompts.POINTS_RULE
        parts["points_to_cover"] = points
    if rejected:
        instructions += prompts.RETRY_RULE
        parts["rejected_claims"] = [item.model_dump() for item in rejected]

    this_round = state.get("round", 0) + 1
    try:
        tries = 1 if rejected else 2
        draft = job.ask(AiReport, instructions, parts, ANALYST_SECONDS, tries)
    except SourceError as error:
        if not rejected:
            raise  # there is no report at all
        logger.warning("No second report, so the first one stays: %s", error)
        draft = None
    return {"draft": draft, "round": this_round}


def check_ids(state: State, runtime: Runtime[Job]) -> State:
    """Remove claims with missing or made-up evidence IDs. No AI is used here."""
    report = check_report(
        state["draft"],
        state["evidence"],
        state["known_ids"],
        state["question"],
        runtime.context.project.jira_project_key,
        state["missing"],
    )
    if report.removed:
        logger.warning("Removed %d AI sentences", len(report.removed))
    report.plan = state["plan"]
    report.rewritten = state["round"] > 1
    if state["question"] != runtime.context.question:
        report.understood_as = state["question"]
    return {"candidate": report}


def check_claims(state: State, runtime: Runtime[Job]) -> State:
    """The Verifier: does the proof really support each claim?"""
    job, report, best = runtime.context, state["candidate"], state.get("best")
    job.on_step("verifier")
    missing = state["missing"] + state["skipped"]
    instructions = verifier.INSTRUCTIONS
    if job.earlier:
        instructions += verifier.COMPARISON_RULE
    if any(item.source == "slack" for item in state["evidence"]):
        instructions += verifier.SLACK_RULE
    try:
        checks = job.ask(
            verifier.Checks,
            instructions,
            verifier.build_parts(report, state["evidence"], state["facts"], missing),
            VERIFIER_SECONDS,
        )
    except SourceError as error:
        logger.warning("The second check did not run: %s", error)
        if best is None:
            update = {"second_check": "failed", "decisions": []}
            best = report.model_copy(update=update)
        return {"best": best, "rejected": []}
    for check in checks.checks:
        check.reason = hide_codes(check.reason, state["evidence"])
    checked = verifier.apply_checks(report, checks)
    if best is None or count_problems(checked) <= count_problems(best):
        best = checked
    return {"best": best, "rejected": checked.not_supported}


def count_problems(report: Report) -> tuple[bool, int]:
    """Losing the short answer is worse than losing findings."""
    lost_answer = report.answer == verifier.ANSWER_NOT_SUPPORTED
    return lost_answer, len(report.not_supported)


def finish(state: State, runtime: Runtime[Job]) -> State:
    result = runtime.context.result
    if "best" in state:
        result.report = state["best"]
    else:  # the Verifier is off, and nobody may save an unchecked decision
        result.report = state["candidate"].model_copy(update={"decisions": []})
    result.status = "partial" if state["is_partial"] else "done"
    return {}


# The choices of the workflow. Each one returns the name of the next step.


def after_analyst(state: State) -> str:
    return "finish" if state["draft"] is None else "check_ids"


def after_check_ids(_: State, runtime: Runtime[Job]) -> str:
    return "verifier" if "verifier" in runtime.context.steps else "finish"


def after_verifier(state: State, runtime: Runtime[Job]) -> str:
    job = runtime.context
    try_again = (
        state["rejected"]
        and state["round"] == 1
        and job.result.ai_calls + 2 <= MAX_AI_CALLS
        and job.seconds_left() >= SECOND_ROUND_SECONDS
    )
    return "analyst" if try_again else "finish"


def build_workflow():
    graph = StateGraph(State, context_schema=Job)
    graph.add_node("planner", make_plan)
    graph.add_node("collect", collect)
    graph.add_node("analyst", write_report)
    graph.add_node("check_ids", check_ids)
    graph.add_node("verifier", check_claims)
    graph.add_node("finish", finish)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "collect")
    graph.add_edge("collect", "analyst")
    graph.add_conditional_edges("analyst", after_analyst, ["check_ids", "finish"])
    graph.add_conditional_edges("check_ids", after_check_ids, ["verifier", "finish"])
    graph.add_conditional_edges("verifier", after_verifier, ["analyst", "finish"])
    graph.add_edge("finish", END)
    return graph.compile(name="investigation")


WORKFLOW = build_workflow()


def investigate(
    project: Project,
    question: str,
    settings: Settings,
    steps: Sequence[str] = OPTIONAL_STEPS,
    on_step: Callable[[str], None] = lambda step: None,
    earlier: Sequence[Turn] = (),
) -> Result:
    started = time.monotonic()
    result = Result(status="failed", model=settings.gemini_model)
    job = Job(
        project,
        question,
        settings,
        steps,
        on_step,
        result,
        list(earlier)[-MAX_EARLIER:],
        started + MAX_SECONDS,
    )
    try:
        WORKFLOW.invoke({"question": question}, context=job)
    except SourceError as error:
        result.error = str(error)
    result.seconds = round(time.monotonic() - started, 1)
    return result
