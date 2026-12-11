"""Trusted execution authorization policy persistence.

Revision ID: 0006_execution_auth_policy
Revises: 0005_control_plane_orchestration
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_execution_auth_policy"
down_revision: str | None = "0005_control_plane_orchestration"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "execution_actor_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", sa.String(length=200), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "actor_id",
            "project_id",
            "operation",
            name="uq_execution_actor_permissions_operation",
        ),
    )
    op.create_index(
        "ix_execution_actor_permissions_project",
        "execution_actor_permissions",
        ["project_id"],
    )

    op.create_table(
        "execution_capability_policy",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation", sa.String(length=100), nullable=False),
        sa.Column("capability", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("project_id", "operation", "capability"),
    )


def downgrade() -> None:
    op.drop_table("execution_capability_policy")
    op.drop_index(
        "ix_execution_actor_permissions_project",
        table_name="execution_actor_permissions",
    )
    op.drop_table("execution_actor_permissions")
