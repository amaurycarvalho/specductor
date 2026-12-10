"""Append-only audit trail schema.

Revision ID: 0002_audit_trail
Revises: 0001_project_registration
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_audit_trail"
down_revision: str | None = "0001_project_registration"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRIGGER_FUNCTION = """
CREATE OR REPLACE FUNCTION audit_records_reject_mutation() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE'
       AND current_setting('specductor.audit_retention', true) = 'on' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'audit_records is append-only; % is not permitted', TG_OP;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.create_table(
        "audit_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=200), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("actor_id", sa.String(length=200), nullable=False),
        sa.Column("actor_type", sa.String(length=20), nullable=False),
        sa.Column("actor_source", sa.String(length=200), nullable=False),
        sa.Column("authorization_context", sa.String(length=300), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("phase", sa.String(length=20), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("failure_context", sa.Text(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "outcome IN ('success', 'failure', 'denied')",
            name="ck_audit_records_outcome",
        ),
        sa.CheckConstraint(
            "phase IN ('acceptance', 'transition', 'outcome')",
            name="ck_audit_records_phase",
        ),
        sa.CheckConstraint(
            "actor_type IN ('human', 'system', 'service')",
            name="ck_audit_records_actor_type",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_audit_records_operation",
        "audit_records",
        ["correlation_id", "action", "phase", "entity_type", "entity_id"],
        unique=True,
    )
    op.create_index(
        "ix_audit_records_entity", "audit_records", ["entity_type", "entity_id"]
    )
    op.create_index(
        "ix_audit_records_correlation", "audit_records", ["correlation_id"]
    )
    op.create_index(
        "ix_audit_records_occurred_at", "audit_records", ["occurred_at"]
    )
    op.execute(_TRIGGER_FUNCTION)
    op.execute(
        "CREATE TRIGGER audit_records_no_update "
        "BEFORE UPDATE ON audit_records "
        "FOR EACH ROW EXECUTE FUNCTION audit_records_reject_mutation()"
    )
    op.execute(
        "CREATE TRIGGER audit_records_no_delete "
        "BEFORE DELETE ON audit_records "
        "FOR EACH ROW EXECUTE FUNCTION audit_records_reject_mutation()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_records_no_delete ON audit_records")
    op.execute("DROP TRIGGER IF EXISTS audit_records_no_update ON audit_records")
    op.execute("DROP FUNCTION IF EXISTS audit_records_reject_mutation()")
    op.drop_index("ix_audit_records_occurred_at", table_name="audit_records")
    op.drop_index("ix_audit_records_correlation", table_name="audit_records")
    op.drop_index("ix_audit_records_entity", table_name="audit_records")
    op.drop_index("uq_audit_records_operation", table_name="audit_records")
    op.drop_table("audit_records")
