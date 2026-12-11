"""Control Plane execution lifecycle and messaging persistence.

Revision ID: 0005_control_plane_orchestration
Revises: 0004_association_integrity
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_control_plane_orchestration"
down_revision: str | None = "0004_association_integrity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EXECUTION_STATES = (
    "'received', 'authorized', 'provisioning', 'running', "
    "'succeeded', 'failed', 'cancelled', 'interrupted'"
)


def upgrade() -> None:
    op.create_table(
        "execution_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("association_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_reference", sa.String(length=300), nullable=False),
        sa.Column("specification_reference", sa.String(length=300), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("requested_operation", sa.String(length=200), nullable=False),
        sa.Column(
            "authorized_capabilities",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "approval_requirements",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempt", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("contract_version", sa.Integer(), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recovery_policy", sa.String(length=50), nullable=False),
        sa.Column("status_channel", sa.String(length=100), nullable=False),
        sa.Column("actor_id", sa.String(length=200), nullable=False),
        sa.Column("actor_type", sa.String(length=20), nullable=False),
        sa.Column("actor_source", sa.String(length=200), nullable=False),
        sa.Column("authorization_context", sa.String(length=300), nullable=False),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("attempt >= 1", name="ck_execution_requests_attempt"),
        sa.CheckConstraint(f"status IN ({_EXECUTION_STATES})", name="ck_execution_requests_status"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["association_id"],
            ["project_repository_associations.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_requests_project", "execution_requests", ["project_id"])
    op.create_index("ix_execution_requests_status", "execution_requests", ["status"])

    op.create_table(
        "execution_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("runtime_reference", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("attempt >= 1", name="ck_execution_sessions_attempt"),
        sa.CheckConstraint(f"status IN ({_EXECUTION_STATES})", name="ck_execution_sessions_status"),
        sa.ForeignKeyConstraint(["execution_id"], ["execution_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("execution_id", "attempt", name="uq_execution_sessions_attempt"),
    )

    op.create_table(
        "execution_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("sequence", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("diagnostic", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("attempt >= 1", name="ck_execution_events_attempt"),
        sa.CheckConstraint("sequence >= 0", name="ck_execution_events_sequence"),
        sa.ForeignKeyConstraint(["execution_id"], ["execution_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_execution_events_execution",
        "execution_events",
        ["execution_id", "attempt", "sequence"],
    )

    op.create_table(
        "approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("operation", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "self_approval_claimed", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("requested_by_actor_id", sa.String(length=200), nullable=False),
        sa.Column("requested_by_actor_type", sa.String(length=20), nullable=False),
        sa.Column("requested_by_actor_source", sa.String(length=200), nullable=False),
        sa.Column("requested_by_authorization_context", sa.String(length=300), nullable=False),
        sa.Column("decided_by_actor_id", sa.String(length=200), nullable=True),
        sa.Column("decided_by_actor_type", sa.String(length=20), nullable=True),
        sa.Column("decided_by_actor_source", sa.String(length=200), nullable=True),
        sa.Column("decided_by_authorization_context", sa.String(length=300), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("attempt >= 1", name="ck_approval_requests_attempt"),
        sa.CheckConstraint(
            "status IN ('pending', 'granted', 'rejected')",
            name="ck_approval_requests_status",
        ),
        sa.ForeignKeyConstraint(["execution_id"], ["execution_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_approval_requests_execution", "approval_requests", ["execution_id"])

    op.create_table(
        "outbox_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("message_type", sa.String(length=100), nullable=False),
        sa.Column("kind", sa.String(length=20), server_default=sa.text("'event'"), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("producer", sa.String(length=100), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("causation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_context", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("attempts >= 0", name="ck_outbox_messages_attempts"),
        sa.CheckConstraint(
            "status IN ('pending', 'published', 'failed', 'dead_lettered')",
            name="ck_outbox_messages_status",
        ),
        sa.CheckConstraint(
            "kind IN ('command', 'event', 'response')",
            name="ck_outbox_messages_kind",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outbox_messages_status", "outbox_messages", ["status", "next_attempt_at"])
    op.create_index("ix_outbox_messages_execution", "outbox_messages", ["execution_id"])

    op.create_table(
        "inbox_messages",
        sa.Column("message_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consumer", sa.String(length=100), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("message_id", "consumer"),
    )


def downgrade() -> None:
    op.drop_table("inbox_messages")
    op.drop_index("ix_outbox_messages_execution", table_name="outbox_messages")
    op.drop_index("ix_outbox_messages_status", table_name="outbox_messages")
    op.drop_table("outbox_messages")
    op.drop_index("ix_approval_requests_execution", table_name="approval_requests")
    op.drop_table("approval_requests")
    op.drop_index("ix_execution_events_execution", table_name="execution_events")
    op.drop_table("execution_events")
    op.drop_table("execution_sessions")
    op.drop_index("ix_execution_requests_status", table_name="execution_requests")
    op.drop_index("ix_execution_requests_project", table_name="execution_requests")
    op.drop_table("execution_requests")
