"""Initial project registration schema.

Revision ID: 0001_project_registration
Revises:
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_project_registration"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ASSOCIATION_GUARD = """
CREATE OR REPLACE FUNCTION project_repository_associations_guard_update()
RETURNS trigger AS $$
BEGIN
    IF NEW.project_id <> OLD.project_id OR NEW.repository_id <> OLD.repository_id THEN
        RAISE EXCEPTION
            'association project and repository are immutable';
    END IF;
    IF OLD.status = 'closed' AND NEW.status <> 'closed' THEN
        RAISE EXCEPTION
            'a closed association cannot be reopened or reused';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column(
            "lifecycle_state",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "lifecycle_state IN ('active', 'suspended', 'archived', 'removed')",
            name="ck_projects_lifecycle_state",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "project_slugs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=63), nullable=False),
        sa.Column("is_current", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint("length(slug) BETWEEN 1 AND 63", name="ck_project_slugs_length"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_project_slugs_slug", "project_slugs", ["slug"], unique=True)
    op.create_index(
        "uq_project_slugs_current",
        "project_slugs",
        ["project_id"],
        unique=True,
        postgresql_where=sa.text("is_current"),
    )
    op.create_table(
        "project_profile_selections",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("profile_type", sa.String(length=50), nullable=False),
        sa.Column("profile_id", sa.String(length=63), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "profile_type IN ('specification_framework', 'agent_orchestrator_runtime', "
            "'execution_environment', 'authorization_policy')",
            name="ck_project_profile_selections_type",
        ),
        sa.CheckConstraint("version >= 1", name="ck_project_profile_selections_version"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("project_id", "profile_type"),
    )
    op.create_table(
        "repositories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column("locator", sa.String(length=300), nullable=False),
        sa.Column("default_branch", sa.String(length=200), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "external_id", name="uq_repositories_identity"),
    )
    op.create_table(
        "project_repository_associations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column("began_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'closed')",
            name="ck_project_repository_associations_status",
        ),
        sa.CheckConstraint(
            "(status = 'active' AND ended_at IS NULL) "
            "OR (status = 'closed' AND ended_at IS NOT NULL)",
            name="ck_project_repository_associations_ended",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_associations_active_repository",
        "project_repository_associations",
        ["repository_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "uq_associations_active_primary",
        "project_repository_associations",
        ["project_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active' AND is_primary"),
    )
    op.create_index(
        "ix_associations_project",
        "project_repository_associations",
        ["project_id"],
    )
    op.execute(_ASSOCIATION_GUARD)
    op.execute(
        "CREATE TRIGGER project_repository_associations_no_reopen "
        "BEFORE UPDATE ON project_repository_associations "
        "FOR EACH ROW EXECUTE FUNCTION project_repository_associations_guard_update()"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS project_repository_associations_no_reopen "
        "ON project_repository_associations"
    )
    op.execute("DROP FUNCTION IF EXISTS project_repository_associations_guard_update()")
    op.drop_index("ix_associations_project", table_name="project_repository_associations")
    op.drop_index("uq_associations_active_primary", table_name="project_repository_associations")
    op.drop_index("uq_associations_active_repository", table_name="project_repository_associations")
    op.drop_table("project_repository_associations")
    op.drop_table("repositories")
    op.drop_table("project_profile_selections")
    op.drop_index("uq_project_slugs_current", table_name="project_slugs")
    op.drop_index("uq_project_slugs_slug", table_name="project_slugs")
    op.drop_table("project_slugs")
    op.drop_table("projects")
