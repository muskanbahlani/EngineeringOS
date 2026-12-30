"""slack channel"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "projects", sa.Column("slack_channel_id", sa.String(length=30), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("projects", "slack_channel_id")
