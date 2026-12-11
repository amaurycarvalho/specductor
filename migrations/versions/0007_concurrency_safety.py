"""Concurrency-safe execution and approval persistence.

Revision ID: 0007_concurrency_safety
Revises: 0006_execution_auth_policy
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_concurrency_safety"
down_revision: str | None = "0006_execution_auth_policy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TERMINAL_STATE_CHANGE_FUNCTION = """
CREATE FUNCTION reject_terminal_state_change() RETURNS trigger AS $$
BEGIN
    IF OLD.status IN ('succeeded', 'failed', 'cancelled', 'granted', 'rejected')
       AND NEW.status IS DISTINCT FROM OLD.status THEN
        RAISE EXCEPTION 'terminal state is immutable';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.add_column(
        "execution_requests",
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )
    op.add_column(
        "approval_requests",
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )

    op.create_unique_constraint(
        "uq_project_repository_associations_binding",
        "project_repository_associations",
        ["id", "project_id", "repository_id"],
    )
    op.create_foreign_key(
        "fk_execution_requests_binding",
        "execution_requests",
        "project_repository_associations",
        ["association_id", "project_id", "repository_id"],
        ["id", "project_id", "repository_id"],
    )

    op.create_index(
        "uq_execution_events_sequence",
        "execution_events",
        ["execution_id", "attempt", "sequence"],
        unique=True,
        postgresql_where=sa.text("sequence > 0"),
    )

    op.execute(_TERMINAL_STATE_CHANGE_FUNCTION)
    op.execute(
        "CREATE TRIGGER execution_requests_no_terminal_change "
        "BEFORE UPDATE ON execution_requests FOR EACH ROW "
        "EXECUTE FUNCTION reject_terminal_state_change()"
    )
    op.execute(
        "CREATE TRIGGER approval_requests_no_terminal_change "
        "BEFORE UPDATE ON approval_requests FOR EACH ROW "
        "EXECUTE FUNCTION reject_terminal_state_change()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER approval_requests_no_terminal_change ON approval_requests")
    op.execute("DROP TRIGGER execution_requests_no_terminal_change ON execution_requests")
    op.execute("DROP FUNCTION reject_terminal_state_change()")

    op.drop_index("uq_execution_events_sequence", table_name="execution_events")
    op.drop_constraint(
        "fk_execution_requests_binding",
        "execution_requests",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_project_repository_associations_binding",
        "project_repository_associations",
        type_="unique",
    )
    op.drop_column("approval_requests", "version")
    op.drop_column("execution_requests", "version")
