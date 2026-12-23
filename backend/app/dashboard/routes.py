from fastapi import APIRouter

from app.config import settings
from app.dashboard.service import Dashboard, build_dashboard
from app.db.session import DbSession
from app.projects.access import ProjectAccess

router = APIRouter(prefix="/projects/{project_id}/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard(access: ProjectAccess, db: DbSession) -> Dashboard:
    project, _ = access
    # Jira and GitHub can take some seconds. Give the database connection back
    # first, so that slow pages cannot use up all the connections.
    db.close()
    return build_dashboard(project, settings)
