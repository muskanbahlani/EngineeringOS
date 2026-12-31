from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.db.models import Project, ProjectMember
from app.db.session import DbSession
from app.projects.access import ProjectAccess

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectOut(BaseModel):
    id: int
    name: str
    jira_project_key: str | None
    github_repo: str | None
    slack_channel_id: str | None
    role: str


def to_output(project: Project, membership: ProjectMember) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        name=project.name,
        jira_project_key=project.jira_project_key,
        github_repo=project.github_repo,
        slack_channel_id=project.slack_channel_id,
        role=membership.role,
    )


@router.get("")
def list_projects(user: CurrentUser, db: DbSession) -> list[ProjectOut]:
    rows = db.execute(
        select(Project, ProjectMember)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id)
        .order_by(Project.name, Project.id)
    )
    return [to_output(project, membership) for project, membership in rows]


@router.get("/{project_id}")
def get_project(access: ProjectAccess) -> ProjectOut:
    return to_output(*access)
