from fastapi import FastAPI
from sqlalchemy import text

from app.auth.routes import router as auth_router
from app.dashboard.routes import router as dashboard_router
from app.db.session import DbSession
from app.projects.routes import router as projects_router

app = FastAPI(title="EngineeringOS")
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(dashboard_router)


@app.get("/health", tags=["health"])
def health(db: DbSession) -> dict[str, str]:
    """Answers "ok" only if the database answers too."""
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
