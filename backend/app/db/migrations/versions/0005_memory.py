"""follow-up questions and saved decisions"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("investigations", sa.Column("follows_id", sa.Integer()))
    op.create_foreign_key(
        op.f("fk_investigations_follows_id_investigations"),
        "investigations",
        "investigations",
        ["follows_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "project_memory",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("approved_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_project_memory_project_id_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
            name=op.f("fk_project_memory_approved_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_memory")),
        sa.UniqueConstraint(
            "project_id", "text", name=op.f("uq_project_memory_project_id")
        ),
    )


def downgrade() -> None:
    op.drop_table("project_memory")
    op.drop_constraint(
        op.f("fk_investigations_follows_id_investigations"),
        "investigations",
        type_="foreignkey",
    )
    op.drop_column("investigations", "follows_id")
