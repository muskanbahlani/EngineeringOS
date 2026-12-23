"""Authorisation: decides whether this user may open this project.

Every route with a project ID in its address must use ProjectAccess.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.db.models import Project, ProjectMember
from app.db.session import DbSession


def require_project_access(
    project_id: int, user: CurrentUser, db: DbSession
) -> tuple[Project, ProjectMember]:
    row = db.execute(
        select(Project, ProjectMember)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(Project.id == project_id, ProjectMember.user_id == user.id)
    ).one_or_none()
    if row is None:
        # The same answer for "does not exist" and "not yours", so nobody can
        # find out which projects exist by trying different numbers.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return row


ProjectAccess = Annotated[
    tuple[Project, ProjectMember], Depends(require_project_access)
]
