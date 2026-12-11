"""Project registration domain.

Defines the Project aggregate, canonical Repository identity, and the explicit
ProjectRepositoryAssociation that links them. Repository identity is independent
of any project; associations are historical records. The domain is plain Python
and contains no execution persistence or broker-specific concepts.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from specductor.domain.configuration_profile import (
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    ArchivedProjectReadOnlyError,
    InvalidAssociationError,
    InvalidLifecycleTransitionError,
    InvalidProfileSelectionError,
    InvalidProjectError,
    InvalidProjectSlugError,
    InvalidRepositoryError,
    MissingRequiredProfileSelectionError,
)
from specductor.domain.ids import new_uuid7

_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_SLUG_MAX_LENGTH = 63

_PROFILE_ORDER: tuple[ProfileType, ...] = (
    ProfileType.SPECIFICATION_FRAMEWORK,
    ProfileType.AGENT_ORCHESTRATOR_RUNTIME,
    ProfileType.EXECUTION_ENVIRONMENT,
    ProfileType.AUTHORIZATION_POLICY,
)


class ProjectLifecycle(StrEnum):
    """Lifecycle states of a Project."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"
    REMOVED = "removed"


_ALLOWED_TRANSITIONS: dict[ProjectLifecycle, frozenset[ProjectLifecycle]] = {
    ProjectLifecycle.ACTIVE: frozenset(
        {ProjectLifecycle.SUSPENDED, ProjectLifecycle.ARCHIVED, ProjectLifecycle.REMOVED}
    ),
    ProjectLifecycle.SUSPENDED: frozenset(
        {ProjectLifecycle.ACTIVE, ProjectLifecycle.ARCHIVED, ProjectLifecycle.REMOVED}
    ),
    ProjectLifecycle.ARCHIVED: frozenset({ProjectLifecycle.ACTIVE, ProjectLifecycle.REMOVED}),
    ProjectLifecycle.REMOVED: frozenset(),
}


class AssociationStatus(StrEnum):
    """Lifecycle of a project-repository association."""

    ACTIVE = "active"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class ProjectSlug:
    """A validated, kebab-case project slug."""

    value: str

    def __post_init__(self) -> None:
        if not 1 <= len(self.value) <= _SLUG_MAX_LENGTH or not _SLUG_PATTERN.fullmatch(self.value):
            raise InvalidProjectSlugError(self.value)


@dataclass(frozen=True, slots=True)
class Repository:
    """Canonical repository identity, independent of any project."""

    provider: str
    external_id: str
    locator: str
    default_branch: str = "main"
    metadata: Mapping[str, object] = field(default_factory=dict)
    id: UUID = field(default_factory=new_uuid7)

    def __post_init__(self) -> None:
        for name, value in (
            ("provider", self.provider),
            ("external_id", self.external_id),
            ("locator", self.locator),
            ("default_branch", self.default_branch),
        ):
            if not isinstance(value, str) or not value.strip():
                raise InvalidRepositoryError(f"{name} must not be empty")
        if not isinstance(self.metadata, Mapping):
            raise InvalidRepositoryError("metadata must be a mapping")
        object.__setattr__(self, "metadata", dict(self.metadata))

    def with_locator(self, locator: str) -> Repository:
        """Return the repository identity with a renamed locator."""
        if not isinstance(locator, str) or not locator.strip():
            raise InvalidRepositoryError("locator must not be empty")
        return replace(self, locator=locator)


@dataclass(frozen=True, slots=True)
class ProjectRepositoryAssociation:
    """A historical association between one project and one repository."""

    project_id: UUID
    repository_id: UUID
    status: AssociationStatus = AssociationStatus.ACTIVE
    began_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    ended_at: datetime | None = None
    is_primary: bool = False
    id: UUID = field(default_factory=new_uuid7)

    def __post_init__(self) -> None:
        if not isinstance(self.project_id, UUID) or not isinstance(self.repository_id, UUID):
            raise InvalidAssociationError("project_id and repository_id must be UUIDs")
        if not isinstance(self.id, UUID):
            raise InvalidAssociationError("association id must be a UUID")
        if not isinstance(self.status, AssociationStatus):
            raise InvalidAssociationError("status must be an AssociationStatus")
        if not isinstance(self.began_at, datetime) or self.began_at.tzinfo is None:
            raise InvalidAssociationError("began_at must be a timezone-aware datetime")
        if self.status is AssociationStatus.ACTIVE:
            if self.ended_at is not None:
                raise InvalidAssociationError("an active association cannot have an end time")
        elif self.ended_at is None or self.ended_at.tzinfo is None:
            raise InvalidAssociationError("a closed association requires a timezone-aware end time")

    def close(self, ended_at: datetime) -> ProjectRepositoryAssociation:
        """Close the association; a closed association is never reopened."""
        if self.status is AssociationStatus.CLOSED:
            raise InvalidAssociationError("a closed association cannot be reopened")
        if not isinstance(ended_at, datetime) or ended_at.tzinfo is None:
            raise InvalidAssociationError("ended_at must be a timezone-aware datetime")
        return replace(
            self,
            status=AssociationStatus.CLOSED,
            ended_at=ended_at,
            is_primary=False,
        )

    def promote(self) -> ProjectRepositoryAssociation:
        """Mark this active association as its project's primary."""
        if self.status is not AssociationStatus.ACTIVE:
            raise InvalidAssociationError("only an active association can be primary")
        return replace(self, is_primary=True)

    def demote(self) -> ProjectRepositoryAssociation:
        """Clear this association's primary designation."""
        return replace(self, is_primary=False)


@dataclass(frozen=True, slots=True)
class Project:
    """The durable ownership and governance aggregate root."""

    slug: ProjectSlug
    display_name: str
    profile_selections: tuple[ConfigurationProfileSelection, ...]
    id: UUID = field(default_factory=new_uuid7)
    lifecycle: ProjectLifecycle = ProjectLifecycle.ACTIVE
    aliases: tuple[ProjectSlug, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.display_name, str) or not self.display_name.strip():
            raise InvalidProjectError("display_name must not be empty")
        if not isinstance(self.id, UUID):
            raise InvalidProjectError("id must be a UUID")
        if not isinstance(self.lifecycle, ProjectLifecycle):
            raise InvalidProjectError("lifecycle must be a ProjectLifecycle")
        if any(alias == self.slug for alias in self.aliases):
            raise InvalidProjectError("The current slug must not also be an alias")

        seen: dict[ProfileType, ConfigurationProfileSelection] = {}
        for selection in self.profile_selections:
            if not isinstance(selection, ConfigurationProfileSelection):
                raise InvalidProfileSelectionError(
                    "profile selections must be ConfigurationProfileSelection values"
                )
            if selection.profile_type in seen:
                raise InvalidProfileSelectionError(
                    f"duplicate profile selection for type {selection.profile_type.value!r}"
                )
            seen[selection.profile_type] = selection
        missing = [profile_type.value for profile_type in ProfileType if profile_type not in seen]
        if missing:
            raise MissingRequiredProfileSelectionError(missing)
        object.__setattr__(
            self,
            "profile_selections",
            tuple(seen[profile_type] for profile_type in _PROFILE_ORDER),
        )

    @property
    def selection_by_type(self) -> Mapping[ProfileType, ConfigurationProfileSelection]:
        """Return the pinned selections keyed by profile type."""
        return {selection.profile_type: selection for selection in self.profile_selections}

    @property
    def accepts_new_executions(self) -> bool:
        """Return whether the project lifecycle permits starting new executions."""
        return self.lifecycle is ProjectLifecycle.ACTIVE

    @property
    def is_removed(self) -> bool:
        """Return whether the project is in the terminal removed state."""
        return self.lifecycle is ProjectLifecycle.REMOVED

    @property
    def is_archived(self) -> bool:
        """Return whether the project is in the historical read-only state."""
        return self.lifecycle is ProjectLifecycle.ARCHIVED

    @property
    def is_visible_to_ordinary_lookup(self) -> bool:
        """Return whether ordinary lookup may return this project."""
        return self.lifecycle in {ProjectLifecycle.ACTIVE, ProjectLifecycle.SUSPENDED}

    def ensure_writable(self) -> None:
        """Reject content, configuration, and association mutations when archived."""
        if self.is_archived:
            raise ArchivedProjectReadOnlyError(self.id)

    def can_transition_to(self, target: ProjectLifecycle) -> bool:
        """Return whether a lifecycle transition is allowed."""
        return target in _ALLOWED_TRANSITIONS[self.lifecycle]

    def transition_to(self, target: ProjectLifecycle) -> Project:
        """Return the project moved to an allowed lifecycle state."""
        if target is self.lifecycle:
            return self
        if not self.can_transition_to(target):
            raise InvalidLifecycleTransitionError(self.lifecycle, target)
        return replace(self, lifecycle=target)

    def change_slug(self, new_slug: ProjectSlug) -> Project:
        """Return the project with a new current slug and the old slug retained."""
        self.ensure_writable()
        if new_slug == self.slug:
            return self
        if new_slug in self.aliases:
            raise InvalidProjectError("A retained alias cannot become the current slug")
        return replace(self, slug=new_slug, aliases=(*self.aliases, self.slug))

    def change_display_name(self, display_name: str) -> Project:
        """Return the project with a new display name."""
        self.ensure_writable()
        if not isinstance(display_name, str) or not display_name.strip():
            raise InvalidProjectError("display_name must not be empty")
        if display_name == self.display_name:
            return self
        return replace(self, display_name=display_name)

    def change_profile_selections(
        self, selections: tuple[ConfigurationProfileSelection, ...]
    ) -> Project:
        """Return the project with a new pinned configuration profile selection set."""
        self.ensure_writable()
        return replace(self, profile_selections=selections)


@dataclass(frozen=True, slots=True)
class ProjectExecutionEligibility:
    """Read-only project state consumed by the execution lifecycle boundary."""

    lifecycle: ProjectLifecycle
    primary_repository_id: UUID | None = None
    primary_association_id: UUID | None = None

    @property
    def has_primary_repository(self) -> bool:
        """Return whether the project has a primary active association."""
        return self.primary_repository_id is not None and self.primary_association_id is not None

    @property
    def accepts_new_executions(self) -> bool:
        """Return whether the project state permits a new execution."""
        return self.lifecycle is ProjectLifecycle.ACTIVE and self.has_primary_repository


@dataclass(frozen=True, slots=True)
class ExecutionRelationshipReference:
    """Canonical identifiers an execution record uses to reference project context."""

    project_id: UUID
    repository_id: UUID
    association_id: UUID

    def __post_init__(self) -> None:
        if not all(
            isinstance(value, UUID)
            for value in (self.project_id, self.repository_id, self.association_id)
        ):
            raise InvalidProjectError("execution relationship identifiers must be UUIDs")
