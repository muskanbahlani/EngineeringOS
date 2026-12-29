from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.actions.routes import router as actions_router
from app.actions.service import mark_unfinished_as_unclear
from app.auth.routes import router as auth_router
from app.dashboard.routes import router as dashboard_router
from app.db.session import DbSession
from app.documents.routes import router as documents_router
from app.documents.service import fail_unfinished_documents
from app.investigations.jobs import fail_unfinished_jobs
from app.investigations.routes import router as investigations_router
from app.memory.routes import router as memory_router
from app.projects.routes import router as projects_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Jobs run inside this program, so a restart has stopped them all.
    fail_unfinished_jobs()
    fail_unfinished_documents()
    mark_unfinished_as_unclear()
    yield


app = FastAPI(title="EngineeringOS", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(dashboard_router)
app.include_router(documents_router)
app.include_router(investigations_router)
app.include_router(memory_router)
app.include_router(actions_router)


@app.get("/health", tags=["health"])
def health(db: DbSession) -> dict[str, str]:
    """Answers "ok" only if the database answers too."""
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
