"""SQLAlchemy mappings for the project registration domain."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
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
    repositories: Mapped[list[RepositoryModel]] = relationship(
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


class RepositoryModel(Base):
    """Persistent repository record."""

    __tablename__ = "repositories"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    locator: Mapped[str] = mapped_column(String(300), nullable=False)
    default_branch: Mapped[str] = mapped_column(String(200), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False)
    association_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'associated'")
    )

    project: Mapped[ProjectModel] = relationship(back_populates="repositories")

    __table_args__ = (
        Index(
            "uq_repositories_active_external",
            "provider",
            "external_id",
            unique=True,
            postgresql_where=text("association_status = 'associated'"),
        ),
        CheckConstraint(
            "association_status IN ('associated', 'detached')",
            name="ck_repositories_association_status",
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
    deprecated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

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
