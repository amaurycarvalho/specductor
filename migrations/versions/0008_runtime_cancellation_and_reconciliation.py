"""Runtime cancellation, timeout, and expected-response persistence.

Revision ID: 0008_runtime_cancellation
Revises: 0007_concurrency_safety
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_runtime_cancellation"
down_revision: str | None = "0007_concurrency_safety"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "execution_requests",
        sa.Column(
            "expected_response_seconds",
            sa.Integer(),
            server_default=sa.text("300"),
            nullable=False,
        ),
    )
    op.add_column(
        "execution_requests",
        sa.Column("cancellation_requested_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "execution_requests",
        sa.Column("cancellation_observed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "execution_requests",
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "execution_sessions",
        sa.Column("expected_response_by", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "execution_sessions",
        sa.Column("last_progress_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.execute(
        "UPDATE execution_requests "
        "SET deadline_at = created_at + (timeout_seconds * interval '1 second') "
        "WHERE deadline_at IS NULL"
    )
    op.execute(
        "UPDATE execution_sessions AS sessions "
        "SET expected_response_by = executions.created_at "
        "+ (executions.expected_response_seconds * interval '1 second') "
        "FROM execution_requests AS executions "
        "WHERE sessions.execution_id = executions.id "
        "AND sessions.expected_response_by IS NULL "
        "AND sessions.status IN ('received', 'authorized', 'provisioning', 'running')"
    )


def downgrade() -> None:
    op.drop_column("execution_sessions", "last_progress_at")
    op.drop_column("execution_sessions", "expected_response_by")
    op.drop_column("execution_requests", "deadline_at")
    op.drop_column("execution_requests", "cancellation_observed_at")
    op.drop_column("execution_requests", "cancellation_requested_at")
    op.drop_column("execution_requests", "expected_response_seconds")
