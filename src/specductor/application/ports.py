"""Persistence and integration ports used by application services."""

from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.audit import AuditEvent, AuditIncident, AuditQuery
from specductor.domain.authorization import PrivilegedAuthorizationDecision
from specductor.domain.configuration_profile import (
    AvailabilityStatus,
    ConfigurationProfile,
    ProfileType,
)
from specductor.domain.project import (
    Project,
    ProjectLifecycle,
    ProjectRepositoryAssociation,
    ProjectSlug,
    Repository,
)


class ProjectStore(Protocol):
    """Persistence port for projects, repositories, and associations."""

    def commit(self) -> None:
        """Commit the current unit of work."""

    def rollback(self) -> None:
        """Roll back the current unit of work."""

    def slug_exists(self, slug: ProjectSlug) -> bool:
        """Return whether the slug is already a current slug, alias, or retired slug."""

    def add_project(self, project: Project) -> None:
        """Persist a new project and its profile selections."""

    def save_project(self, project: Project) -> None:
        """Persist changes to an existing project."""

    def get_project(self, project_id: UUID) -> Project | None:
        """Load a project aggregate, or return None when it does not exist."""

    def get_project_by_slug(self, slug: ProjectSlug) -> Project | None:
        """Load a project by current slug or retained alias, if it exists."""

    def list_projects(self, states: Collection[ProjectLifecycle]) -> Sequence[Project]:
        """Return projects in the given lifecycle states."""

    def add_repository(self, repository: Repository) -> None:
        """Persist a new canonical repository identity."""

    def save_repository(self, repository: Repository) -> None:
        """Persist changes to a repository identity."""

    def repository_by_identity(self, provider: str, external_id: str) -> Repository | None:
        """Return the canonical repository for a provider identity."""

    def get_repository(self, repository_id: UUID) -> Repository | None:
        """Return a repository identity by id."""

    def add_association(self, association: ProjectRepositoryAssociation) -> None:
        """Persist a new project-repository association."""

    def save_association(self, association: ProjectRepositoryAssociation) -> None:
        """Persist changes to an association."""

    def get_association(self, association_id: UUID) -> ProjectRepositoryAssociation | None:
        """Return an association by id."""

    def associations_for_project(self, project_id: UUID) -> Sequence[ProjectRepositoryAssociation]:
        """Return every association (active and closed) for a project."""

    def active_association_for_repository(
        self, repository_id: UUID
    ) -> ProjectRepositoryAssociation | None:
        """Return the active association for a repository, if any."""


class ExecutionStatePort(Protocol):
    """Read-only view of execution state owned by the orchestration capability."""

    def project_has_active_executions(self, project_id: UUID) -> bool:
        """Return whether a project has active executions."""

    def repository_has_active_executions(self, repository_id: UUID) -> bool:
        """Return whether a repository has active executions."""


class ProjectCleanupPort(Protocol):
    """Cleanup boundary for de-association and removal side effects."""

    def revoke_repository_credentials(self, project_id: UUID, repository_id: UUID) -> None:
        """Revoke credentials scoped to a project-repository association."""

    def clean_repository_temporary_data(self, repository_id: UUID) -> None:
        """Clean temporary execution data for a repository."""

    def revoke_project_credentials(self, project_id: UUID) -> None:
        """Revoke credentials scoped to a project."""

    def clean_project_temporary_data(self, project_id: UUID) -> None:
        """Clean temporary execution data for a project."""


class AuditStore(Protocol):
    """Append-only persistence port for audit records."""

    def append(self, event: AuditEvent) -> None:
        """Append a new audit record without mutating existing records."""

    def find_operation(self, event: AuditEvent) -> AuditEvent | None:
        """Return the existing record for an operation key, if recorded."""

    def get(self, event_id: UUID) -> AuditEvent | None:
        """Return an audit record by event identifier."""

    def query(self, query: AuditQuery) -> Sequence[AuditEvent]:
        """Return the audit records permitted by the supplied filters."""

    def dispose_expired(self, before: datetime) -> int:
        """Apply an explicit retention disposition and return the removed count."""


class IncidentRecorder(Protocol):
    """Port for recording failures to persist required audit evidence."""

    def record(self, incident: AuditIncident) -> None:
        """Durably record an audit-write incident."""


class AuditAccessPolicy(Protocol):
    """Authorization policy for reading the audit trail."""

    def is_authorized(self, actor: ActorContext) -> bool:
        """Return whether the actor may read audit records."""


class PrivilegedLookupAuthorizer(Protocol):
    """Trusted authorization boundary for privileged project lookup.

    Owned by the ``platform-security-governance`` capability. The returned
    decision is the only accepted proof of privilege.
    """

    def authorize(
        self, actor: ActorContext, operation: str, scope: str
    ) -> PrivilegedAuthorizationDecision | None:
        """Return a trusted decision for the actor, or None when it is not authorized."""


class ProfileStore(Protocol):
    """Persistence port for immutable configuration profile versions."""

    def add(self, profile: ConfigurationProfile) -> None:
        """Publish a new immutable profile version."""

    def get(
        self, profile_type: ProfileType, profile_id: str, version: int
    ) -> ConfigurationProfile | None:
        """Return the exact profile version, or None when it does not exist."""

    def list(self, profile_type: ProfileType | None = None) -> Sequence[ConfigurationProfile]:
        """Return published profile versions, optionally filtered by type."""

    def set_availability(
        self,
        profile_type: ProfileType,
        profile_id: str,
        version: int,
        availability: AvailabilityStatus,
        deprecated_at: datetime | None,
    ) -> None:
        """Update only the availability metadata of a published profile version."""
