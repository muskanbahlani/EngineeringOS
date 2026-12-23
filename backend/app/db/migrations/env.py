"""Alembic runs this file to connect to the database and change its tables."""

from alembic import context

from app.db.models import Base
from app.db.session import engine

if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported. Start the database first.")

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
