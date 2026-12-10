"""Configuration profile registry schema.

Revision ID: 0003_profile_registry
Revises: 0002_audit_trail
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_profile_registry"
down_revision: str | None = "0002_audit_trail"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_GUARD_FUNCTION = """
CREATE OR REPLACE FUNCTION configuration_profiles_guard_mutation() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'configuration_profiles are immutable; publish a new version instead of deleting';
    END IF;
    IF NEW.profile_type <> OLD.profile_type
       OR NEW.profile_id <> OLD.profile_id
       OR NEW.version <> OLD.version
       OR NEW.definition::text <> OLD.definition::text
       OR NEW.compatibility::text <> OLD.compatibility::text
       OR NEW.published_at <> OLD.published_at THEN
        RAISE EXCEPTION
            'published configuration profiles are immutable; publish a new version';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.create_table(
        "configuration_profiles",
        sa.Column("profile_type", sa.String(length=50), nullable=False),
        sa.Column("profile_id", sa.String(length=63), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "definition",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "compatibility",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "availability_status",
            sa.String(length=20),
            server_default=sa.text("'available'"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deprecated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("version >= 1", name="ck_configuration_profiles_version"),
        sa.CheckConstraint(
            "availability_status IN ('available', 'deprecated')",
            name="ck_configuration_profiles_availability",
        ),
        sa.CheckConstraint(
            "profile_type IN ('specification_framework', 'agent_orchestrator_runtime', "
            "'execution_environment', 'authorization_policy')",
            name="ck_configuration_profiles_type",
        ),
        sa.PrimaryKeyConstraint("profile_type", "profile_id", "version"),
    )
    op.create_index(
        "ix_configuration_profiles_type_id",
        "configuration_profiles",
        ["profile_type", "profile_id"],
    )
    op.execute(_GUARD_FUNCTION)
    op.execute(
        "CREATE TRIGGER configuration_profiles_no_definition_update "
        "BEFORE UPDATE ON configuration_profiles "
        "FOR EACH ROW EXECUTE FUNCTION configuration_profiles_guard_mutation()"
    )
    op.execute(
        "CREATE TRIGGER configuration_profiles_no_delete "
        "BEFORE DELETE ON configuration_profiles "
        "FOR EACH ROW EXECUTE FUNCTION configuration_profiles_guard_mutation()"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS configuration_profiles_no_delete ON configuration_profiles"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS configuration_profiles_no_definition_update "
        "ON configuration_profiles"
    )
    op.execute("DROP FUNCTION IF EXISTS configuration_profiles_guard_mutation()")
    op.drop_index(
        "ix_configuration_profiles_type_id", table_name="configuration_profiles"
    )
    op.drop_table("configuration_profiles")
