"""Persistence ports used by application services."""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.audit import AuditEvent, AuditIncident, AuditQuery
from specductor.domain.configuration_profile import (
    AvailabilityStatus,
    ConfigurationProfile,
    ProfileType,
)
from specductor.domain.project import Project, ProjectSlug


class ProjectStore(Protocol):
    """Persistence port for the Project aggregate."""

    def slug_exists(self, slug: ProjectSlug) -> bool:
        """Return whether the slug is already a current slug or alias."""

    def repository_is_actively_associated(self, provider: str, external_id: str) -> bool:
        """Return whether the repository is actively associated with any project."""

    def add(self, project: Project) -> None:
        """Persist a new project and its repositories."""

    def get_by_id(self, project_id: UUID) -> Project | None:
        """Load a project aggregate, or return None when it does not exist."""

    def save(self, project: Project) -> None:
        """Persist changes to an existing project aggregate."""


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
