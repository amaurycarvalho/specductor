"""SQLAlchemy mappings for platform persistence."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from specductor.infrastructure.db import Base


class ProjectModel(Base):
    """Persistent project record."""

    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    lifecycle_state: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'active'")
    )

    slugs: Mapped[list[ProjectSlugModel]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    profile_selections: Mapped[list[ProjectProfileSelectionModel]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "lifecycle_state IN ('active', 'suspended', 'archived', 'removed')",
            name="ck_projects_lifecycle_state",
        ),
    )


class ProjectSlugModel(Base):
    """A current or historical slug for a project."""

    __tablename__ = "project_slugs"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    slug: Mapped[str] = mapped_column(String(63), nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    project: Mapped[ProjectModel] = relationship(back_populates="slugs")

    __table_args__ = (
        Index("uq_project_slugs_slug", "slug", unique=True),
        Index(
            "uq_project_slugs_current",
            "project_id",
            unique=True,
            postgresql_where=text("is_current"),
        ),
        CheckConstraint("length(slug) BETWEEN 1 AND 63", name="ck_project_slugs_length"),
    )


class ProjectProfileSelectionModel(Base):
    """A pinned configuration profile selection owned by a project."""

    __tablename__ = "project_profile_selections"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    profile_type: Mapped[str] = mapped_column(String(50), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(63), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)

    project: Mapped[ProjectModel] = relationship(back_populates="profile_selections")

    __table_args__ = (
        CheckConstraint(
            "profile_type IN ('specification_framework', 'agent_orchestrator_runtime', "
            "'execution_environment', 'authorization_policy')",
            name="ck_project_profile_selections_type",
        ),
        CheckConstraint("version >= 1", name="ck_project_profile_selections_version"),
    )


class RepositoryModel(Base):
    """Canonical repository identity, independent of any project."""

    __tablename__ = "repositories"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    locator: Mapped[str] = mapped_column(String(300), nullable=False)
    default_branch: Mapped[str] = mapped_column(String(200), nullable=False)
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )

    __table_args__ = (UniqueConstraint("provider", "external_id", name="uq_repositories_identity"),)


class ProjectRepositoryAssociationModel(Base):
    """A historical association between a project and a repository identity."""

    __tablename__ = "project_repository_associations"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    repository_id: Mapped[UUID] = mapped_column(
        ForeignKey("repositories.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    began_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'closed')",
            name="ck_project_repository_associations_status",
        ),
        CheckConstraint(
            "(status = 'active' AND ended_at IS NULL) "
            "OR (status = 'closed' AND ended_at IS NOT NULL)",
            name="ck_project_repository_associations_ended",
        ),
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= began_at",
            name="ck_project_repository_associations_interval",
        ),
        Index(
            "uq_associations_active_repository",
            "repository_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_associations_active_primary",
            "project_id",
            unique=True,
            postgresql_where=text("status = 'active' AND is_primary"),
        ),
        Index("ix_associations_project", "project_id"),
        UniqueConstraint(
            "id",
            "project_id",
            "repository_id",
            name="uq_project_repository_associations_binding",
        ),
    )


class AuditRecordModel(Base):
    """Append-only audit record.

    Audit records reference entities by type and identifier rather than by a
    cascading foreign key, so evidence survives entity removal. The table has
    its own retention class and is never an application or execution log.
    """

    __tablename__ = "audit_records"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(200), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(200), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_source: Mapped[str] = mapped_column(String(200), nullable=False)
    authorization_context: Mapped[str] = mapped_column(String(300), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    phase: Mapped[str] = mapped_column(String(20), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    failure_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )

    __table_args__ = (
        Index(
            "uq_audit_records_operation",
            "correlation_id",
            "action",
            "phase",
            "entity_type",
            "entity_id",
            unique=True,
        ),
        Index("ix_audit_records_entity", "entity_type", "entity_id"),
        Index("ix_audit_records_correlation", "correlation_id"),
        Index("ix_audit_records_occurred_at", "occurred_at"),
        CheckConstraint(
            "outcome IN ('success', 'failure', 'denied')",
            name="ck_audit_records_outcome",
        ),
        CheckConstraint(
            "phase IN ('acceptance', 'transition', 'outcome')",
            name="ck_audit_records_phase",
        ),
        CheckConstraint(
            "actor_type IN ('human', 'system', 'service')",
            name="ck_audit_records_actor_type",
        ),
    )


class ExecutionRequestModel(Base):
    """Persisted Control Plane execution request and contract binding."""

    __tablename__ = "execution_requests"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    repository_id: Mapped[UUID] = mapped_column(
        ForeignKey("repositories.id", ondelete="RESTRICT"), nullable=False
    )
    association_id: Mapped[UUID] = mapped_column(
        ForeignKey("project_repository_associations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    workspace_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    specification_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    requested_operation: Mapped[str] = mapped_column(String(200), nullable=False)
    authorized_capabilities: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    approval_requirements: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_response_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("300")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    contract_version: Mapped[int] = mapped_column(Integer, nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    tracing_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    recovery_policy: Mapped[str] = mapped_column(String(50), nullable=False)
    status_channel: Mapped[str] = mapped_column(String(100), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(200), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_source: Mapped[str] = mapped_column(String(200), nullable=False)
    authorization_context: Mapped[str] = mapped_column(String(300), nullable=False)
    evidence_json: Mapped[list[dict[str, object]]] = mapped_column(
        "evidence", JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancellation_observed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("attempt >= 1", name="ck_execution_requests_attempt"),
        CheckConstraint(
            "status IN ('received', 'authorized', 'provisioning', 'running', "
            "'succeeded', 'failed', 'cancelled', 'interrupted')",
            name="ck_execution_requests_status",
        ),
        Index("ix_execution_requests_project", "project_id"),
        Index("ix_execution_requests_status", "status"),
        ForeignKeyConstraint(
            ["association_id", "project_id", "repository_id"],
            [
                "project_repository_associations.id",
                "project_repository_associations.project_id",
                "project_repository_associations.repository_id",
            ],
            name="fk_execution_requests_binding",
        ),
    )


class ExecutionSessionModel(Base):
    """Persisted runtime session for an execution attempt."""

    __tablename__ = "execution_sessions"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    execution_id: Mapped[UUID] = mapped_column(
        ForeignKey("execution_requests.id", ondelete="CASCADE"), nullable=False
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    runtime_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    expected_response_by: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_progress_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("execution_id", "attempt", name="uq_execution_sessions_attempt"),
        CheckConstraint("attempt >= 1", name="ck_execution_sessions_attempt"),
        CheckConstraint(
            "status IN ('received', 'authorized', 'provisioning', 'running', "
            "'succeeded', 'failed', 'cancelled', 'interrupted')",
            name="ck_execution_sessions_status",
        ),
    )


class ExecutionEventModel(Base):
    """Persisted platform event or diagnostic runtime event for an execution."""

    __tablename__ = "execution_events"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    execution_id: Mapped[UUID] = mapped_column(
        ForeignKey("execution_requests.id", ondelete="CASCADE"), nullable=False
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    diagnostic: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    payload_json: Mapped[dict[str, object]] = mapped_column(
        "payload", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("attempt >= 1", name="ck_execution_events_attempt"),
        CheckConstraint("sequence >= 0", name="ck_execution_events_sequence"),
        Index("ix_execution_events_execution", "execution_id", "attempt", "sequence"),
        Index(
            "uq_execution_events_sequence",
            "execution_id",
            "attempt",
            "sequence",
            unique=True,
            postgresql_where=text("sequence > 0"),
        ),
    )


class ApprovalRequestModel(Base):
    """Persisted governance approval or clarification request."""

    __tablename__ = "approval_requests"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    execution_id: Mapped[UUID] = mapped_column(
        ForeignKey("execution_requests.id", ondelete="CASCADE"), nullable=False
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    operation: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    self_approval_claimed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    requested_by_actor_id: Mapped[str] = mapped_column(String(200), nullable=False)
    requested_by_actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    requested_by_actor_source: Mapped[str] = mapped_column(String(200), nullable=False)
    requested_by_authorization_context: Mapped[str] = mapped_column(String(300), nullable=False)
    decided_by_actor_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    decided_by_actor_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    decided_by_actor_source: Mapped[str | None] = mapped_column(String(200), nullable=True)
    decided_by_authorization_context: Mapped[str | None] = mapped_column(String(300), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("attempt >= 1", name="ck_approval_requests_attempt"),
        CheckConstraint(
            "status IN ('pending', 'granted', 'rejected')",
            name="ck_approval_requests_status",
        ),
        Index("ix_approval_requests_execution", "execution_id"),
    )


class ExecutionActorPermissionModel(Base):
    """A persisted project-scoped execution authorization permission."""

    __tablename__ = "execution_actor_permissions"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(200), nullable=False)
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    operation: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "actor_id",
            "project_id",
            "operation",
            name="uq_execution_actor_permissions_operation",
        ),
        Index("ix_execution_actor_permissions_project", "project_id"),
    )


class ExecutionCapabilityPolicyModel(Base):
    """A persisted project-scoped capability policy rule."""

    __tablename__ = "execution_capability_policy"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    operation: Mapped[str] = mapped_column(String(100), primary_key=True)
    capability: Mapped[str] = mapped_column(String(200), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OutboxMessageModel(Base):
    """A durable Transactional Outbox publication obligation."""

    __tablename__ = "outbox_messages"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    message_type: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'event'"))
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    producer: Mapped[str] = mapped_column(String(100), nullable=False)
    payload_json: Mapped[dict[str, object]] = mapped_column("payload", JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    correlation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    causation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    execution_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    project_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    repository_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    actor_json: Mapped[dict[str, object] | None] = mapped_column(
        "actor_context", JSONB, nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("attempts >= 0", name="ck_outbox_messages_attempts"),
        CheckConstraint(
            "status IN ('pending', 'published', 'failed', 'dead_lettered')",
            name="ck_outbox_messages_status",
        ),
        CheckConstraint(
            "kind IN ('command', 'event', 'response')",
            name="ck_outbox_messages_kind",
        ),
        Index("ix_outbox_messages_status", "status", "next_attempt_at"),
        Index("ix_outbox_messages_execution", "execution_id"),
    )


class InboxMessageModel(Base):
    """A processed message identifier for idempotent consumption."""

    __tablename__ = "inbox_messages"

    message_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    consumer: Mapped[str] = mapped_column(String(100), primary_key=True)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ConfigurationProfileModel(Base):
    """Immutable, versioned configuration profile definition.

    The composite primary key is the profile identity and version. Definition
    content is immutable once published; only availability metadata may change.
    """

    __tablename__ = "configuration_profiles"

    profile_type: Mapped[str] = mapped_column(String(50), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(63), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    definition: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    compatibility: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    availability_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'available'")
    )
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deprecated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_configuration_profiles_type_id", "profile_type", "profile_id"),
        CheckConstraint("version >= 1", name="ck_configuration_profiles_version"),
        CheckConstraint(
            "availability_status IN ('available', 'deprecated')",
            name="ck_configuration_profiles_availability",
        ),
        CheckConstraint(
            "profile_type IN ('specification_framework', 'agent_orchestrator_runtime', "
            "'execution_environment', 'authorization_policy')",
            name="ck_configuration_profiles_type",
        ),
    )
