"""Project registration use cases.

Registration creates an independent project with pinned profile selections and
an initial repository association, failing closed on invalid references. The
service owns transaction boundaries and records lifecycle transitions and primary
promotions in the audit trail.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from specductor.application.audit import AuditService
from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.ports import (
    ExecutionStatePort,
    PrivilegedLookupAuthorizer,
    ProjectCleanupPort,
    ProjectStore,
)
from specductor.domain.actor import ActorContext
from specductor.domain.audit import AuditEvent, AuditOutcome
from specductor.domain.authorization import (
    PRIVILEGED_PROJECT_LOOKUP_OPERATION,
    PRIVILEGED_PROJECT_LOOKUP_SCOPE,
    PrivilegedAuthorizationDecision,
)
from specductor.domain.configuration_profile import (
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    AssociationNotFoundError,
    DuplicateProjectSlugError,
    DuplicateRepositoryAssociationError,
    InvalidActorContextError,
    InvalidAssociationError,
    InvalidLifecycleTransitionError,
    InvalidProfileSelectionError,
    InvalidProjectError,
    MissingRequiredProfileSelectionError,
    NoPrimaryRepositoryError,
    PrivilegedProjectLookupDeniedError,
    ProjectHasActiveExecutionsError,
    ProjectNotFoundError,
    ProjectRemovedError,
    RepositoryHasActiveExecutionsError,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.project import (
    AssociationStatus,
    ExecutionRelationshipReference,
    Project,
    ProjectExecutionEligibility,
    ProjectLifecycle,
    ProjectRepositoryAssociation,
    ProjectSlug,
    Repository,
)

_ALLOWED_SOURCES: dict[ProjectLifecycle, frozenset[ProjectLifecycle]] = {
    ProjectLifecycle.ACTIVE: frozenset({ProjectLifecycle.ACTIVE}),
    ProjectLifecycle.SUSPENDED: frozenset({ProjectLifecycle.ACTIVE, ProjectLifecycle.SUSPENDED}),
    ProjectLifecycle.ARCHIVED: frozenset(
        {
            ProjectLifecycle.ACTIVE,
            ProjectLifecycle.SUSPENDED,
            ProjectLifecycle.ARCHIVED,
        }
    ),
    ProjectLifecycle.REMOVED: frozenset(ProjectLifecycle),
}


class NoActiveExecutions:
    """Execution-state port for when no execution data exists yet."""

    def project_has_active_executions(self, project_id: UUID) -> bool:
        return False

    def repository_has_active_executions(self, repository_id: UUID) -> bool:
        return False


class NoopProjectCleanup:
    """Cleanup port for when no external resources exist yet."""

    def revoke_repository_credentials(self, project_id: UUID, repository_id: UUID) -> None:
        return None

    def clean_repository_temporary_data(self, repository_id: UUID) -> None:
        return None

    def revoke_project_credentials(self, project_id: UUID) -> None:
        return None

    def clean_project_temporary_data(self, project_id: UUID) -> None:
        return None


class DenyAllPrivilegedLookups:
    """Fail-closed authorizer used until the Control Plane boundary is wired."""

    def authorize(
        self, actor: ActorContext, operation: str, scope: str
    ) -> PrivilegedAuthorizationDecision | None:
        return None


@dataclass(frozen=True, slots=True)
class RepositoryInput:
    """Repository data supplied when registering or associating."""

    provider: str
    external_id: str
    locator: str
    default_branch: str = "main"
    metadata: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RegisterProjectCommand:
    """Input for registering an independent project."""

    actor: ActorContext
    slug: str
    display_name: str
    profile_selections: tuple[ConfigurationProfileSelection, ...]
    repositories: tuple[RepositoryInput, ...]
    supported_capabilities: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class RenameProjectCommand:
    """Input for changing a project's current slug and display name."""

    project_id: UUID
    slug: str
    display_name: str | None = None


@dataclass(frozen=True, slots=True)
class AssociateRepositoryCommand:
    """Input for associating a repository identity with a project."""

    actor: ActorContext
    project_id: UUID
    repository: RepositoryInput
    is_primary: bool = False


@dataclass(frozen=True, slots=True)
class CloseAssociationCommand:
    """Input for closing a project-repository association."""

    actor: ActorContext
    association_id: UUID


@dataclass(frozen=True, slots=True)
class SuspendProjectCommand:
    """Input for suspending an active project."""

    actor: ActorContext
    project_id: UUID
    reason: str


@dataclass(frozen=True, slots=True)
class ReactivateProjectCommand:
    """Input for reactivating a suspended project."""

    actor: ActorContext
    project_id: UUID


@dataclass(frozen=True, slots=True)
class ArchiveProjectCommand:
    """Input for archiving a project."""

    actor: ActorContext
    project_id: UUID


@dataclass(frozen=True, slots=True)
class UnarchiveProjectCommand:
    """Input for returning an archived project to active."""

    actor: ActorContext
    project_id: UUID


@dataclass(frozen=True, slots=True)
class RemoveProjectCommand:
    """Input for removing a project as a governance tombstone."""

    actor: ActorContext
    project_id: UUID
    reason: str
    confirmed: bool = False


@dataclass(frozen=True, slots=True)
class ChangeProfileSelectionsCommand:
    """Input for changing a project's pinned configuration profile selections."""

    actor: ActorContext
    project_id: UUID
    profile_selections: tuple[ConfigurationProfileSelection, ...]
    supported_capabilities: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class PrivilegedProjectLookupCommand:
    """Input for a privileged administrative or audit project lookup."""

    actor: ActorContext
    project_id: UUID | None = None
    slug: str | None = None

    def __post_init__(self) -> None:
        if (self.project_id is None) == (self.slug is None):
            raise InvalidProjectError(
                "privileged lookup requires exactly one of project_id or slug"
            )


@dataclass(frozen=True, slots=True)
class PrivilegedProjectRecord:
    """A historical project record returned only through privileged lookup."""

    project: Project
    associations: tuple[ProjectRepositoryAssociation, ...]


class ProjectRegistrationService:
    """Register projects and govern their repositories and lifecycle."""

    def __init__(
        self,
        projects: ProjectStore,
        registry: ProfileRegistry,
        audit: AuditService,
        executions: ExecutionStatePort | None = None,
        cleanup: ProjectCleanupPort | None = None,
        authorizer: PrivilegedLookupAuthorizer | None = None,
    ) -> None:
        self._projects = projects
        self._registry = registry
        self._audit = audit
        self._executions = executions or NoActiveExecutions()
        self._cleanup = cleanup or NoopProjectCleanup()
        self._authorizer = authorizer or DenyAllPrivilegedLookups()

    def register(self, command: RegisterProjectCommand) -> Project:
        actor = _require_actor(command.actor)
        slug = ProjectSlug(command.slug)
        if self._projects.slug_exists(slug):
            raise DuplicateProjectSlugError(slug.value)
        selections = self._validate_selections(
            command.profile_selections, command.supported_capabilities
        )
        if not command.repositories:
            raise InvalidProjectError("registration requires at least one repository association")

        correlation_id = new_uuid7()
        prepared: list[Repository] = []
        try:
            for item in command.repositories:
                repository = self._ensure_repository(item)
                if any(existing.id == repository.id for existing in prepared):
                    raise DuplicateRepositoryAssociationError(
                        repository.provider, repository.external_id
                    )
                if self._projects.active_association_for_repository(repository.id) is not None:
                    raise DuplicateRepositoryAssociationError(
                        repository.provider, repository.external_id
                    )
                prepared.append(repository)

            project = Project(
                slug=slug,
                display_name=command.display_name,
                profile_selections=selections,
            )
            self._projects.add_project(project)

            began_at = datetime.now(UTC)
            for index, repository in enumerate(prepared):
                self._projects.add_association(
                    ProjectRepositoryAssociation(
                        project_id=project.id,
                        repository_id=repository.id,
                        began_at=began_at,
                        is_primary=index == 0,
                    )
                )

            self._audit.record(
                AuditEvent(
                    entity_type="project",
                    entity_id=str(project.id),
                    action="project.register",
                    actor=actor,
                    correlation_id=correlation_id,
                    outcome=AuditOutcome.SUCCESS,
                    metadata={
                        "slug": slug.value,
                        "primary_repository_id": str(prepared[0].id),
                    },
                )
            )
            self._projects.commit()
        except Exception:
            self._projects.rollback()
            raise
        return project

    def rename(self, command: RenameProjectCommand) -> Project:
        project = self._load_project(command.project_id)
        if project.is_removed:
            raise ProjectRemovedError(command.project_id)
        project.ensure_writable()
        new_slug = ProjectSlug(command.slug)
        renamed = project
        if command.display_name is not None:
            renamed = renamed.change_display_name(command.display_name)
        if new_slug != project.slug:
            if self._projects.slug_exists(new_slug):
                raise DuplicateProjectSlugError(new_slug.value)
            renamed = renamed.change_slug(new_slug)
        if renamed == project:
            return project
        try:
            self._projects.save_project(renamed)
            self._projects.commit()
        except Exception:
            self._projects.rollback()
            raise
        return renamed

    def change_profile_selections(self, command: ChangeProfileSelectionsCommand) -> Project:
        _require_actor(command.actor)
        project = self._load_project(command.project_id)
        if project.is_removed:
            raise ProjectRemovedError(command.project_id)
        project.ensure_writable()
        selections = self._validate_selections(
            command.profile_selections, command.supported_capabilities
        )
        updated = project.change_profile_selections(selections)
        if updated == project:
            return project
        try:
            self._projects.save_project(updated)
            self._projects.commit()
        except Exception:
            self._projects.rollback()
            raise
        return updated

    def associate(self, command: AssociateRepositoryCommand) -> ProjectRepositoryAssociation:
        actor = _require_actor(command.actor)
        project = self._load_project(command.project_id)
        if project.is_removed:
            raise ProjectRemovedError(command.project_id)
        project.ensure_writable()

        correlation_id = new_uuid7()
        try:
            repository = self._ensure_repository(command.repository)
            if self._projects.active_association_for_repository(repository.id) is not None:
                raise DuplicateRepositoryAssociationError(
                    repository.provider, repository.external_id
                )
            active = [
                association
                for association in self._projects.associations_for_project(project.id)
                if association.status is AssociationStatus.ACTIVE
            ]
            has_primary = any(association.is_primary for association in active)
            if command.is_primary and has_primary:
                raise InvalidAssociationError("project already has a primary association")
            association = ProjectRepositoryAssociation(
                project_id=project.id,
                repository_id=repository.id,
                began_at=datetime.now(UTC),
                is_primary=command.is_primary or not has_primary,
            )
            self._projects.add_association(association)
            self._audit.record(
                AuditEvent(
                    entity_type="project",
                    entity_id=str(project.id),
                    action="project.repository.associate",
                    actor=actor,
                    correlation_id=correlation_id,
                    outcome=AuditOutcome.SUCCESS,
                    metadata={
                        "association_id": str(association.id),
                        "repository_id": str(repository.id),
                        "primary": association.is_primary,
                    },
                )
            )
            self._projects.commit()
        except Exception:
            self._projects.rollback()
            raise
        return association

    def close_association(self, command: CloseAssociationCommand) -> ProjectRepositoryAssociation:
        actor = _require_actor(command.actor)
        association = self._projects.get_association(command.association_id)
        if association is None:
            raise AssociationNotFoundError(command.association_id)
        if association.status is AssociationStatus.CLOSED:
            return association
        project = self._load_project(association.project_id)
        project.ensure_writable()
        if self._executions.repository_has_active_executions(association.repository_id):
            raise RepositoryHasActiveExecutionsError(association.repository_id)

        correlation_id = new_uuid7()
        try:
            closed = association.close(datetime.now(UTC))
            self._projects.save_association(closed)

            promoted: ProjectRepositoryAssociation | None = None
            if association.is_primary:
                remaining = [
                    candidate
                    for candidate in self._projects.associations_for_project(project.id)
                    if candidate.status is AssociationStatus.ACTIVE
                    and candidate.id != association.id
                ]
                if remaining:
                    promoted = min(
                        remaining,
                        key=lambda candidate: (
                            candidate.began_at,
                            str(candidate.repository_id),
                        ),
                    )
                    self._projects.save_association(promoted.promote())

            self._cleanup.revoke_repository_credentials(project.id, association.repository_id)
            self._cleanup.clean_repository_temporary_data(association.repository_id)
            self._audit.record(
                AuditEvent(
                    entity_type="project",
                    entity_id=str(project.id),
                    action="project.repository.detach",
                    actor=actor,
                    correlation_id=correlation_id,
                    outcome=AuditOutcome.SUCCESS,
                    metadata={
                        "association_id": str(association.id),
                        "repository_id": str(association.repository_id),
                    },
                )
            )
            if promoted is not None:
                self._audit.record(
                    AuditEvent(
                        entity_type="project",
                        entity_id=str(project.id),
                        action="project.primary.promote",
                        actor=actor,
                        correlation_id=correlation_id,
                        outcome=AuditOutcome.SUCCESS,
                        metadata={
                            "association_id": str(promoted.id),
                            "repository_id": str(promoted.repository_id),
                        },
                    )
                )
            self._projects.commit()
        except Exception:
            self._projects.rollback()
            raise
        return closed

    def suspend(self, command: SuspendProjectCommand) -> Project:
        if not command.reason or not command.reason.strip():
            raise InvalidProjectError("suspension requires a reason")
        return self._transition(
            command.actor,
            command.project_id,
            ProjectLifecycle.SUSPENDED,
            action="project.suspend",
            allowed_from=_ALLOWED_SOURCES[ProjectLifecycle.SUSPENDED],
            reason=command.reason,
        )

    def reactivate(self, command: ReactivateProjectCommand) -> Project:
        return self._transition(
            command.actor,
            command.project_id,
            ProjectLifecycle.ACTIVE,
            action="project.reactivate",
            allowed_from=frozenset({ProjectLifecycle.SUSPENDED}),
        )

    def archive(self, command: ArchiveProjectCommand) -> Project:
        return self._transition(
            command.actor,
            command.project_id,
            ProjectLifecycle.ARCHIVED,
            action="project.archive",
            allowed_from=frozenset({ProjectLifecycle.ACTIVE, ProjectLifecycle.SUSPENDED}),
            require_no_executions=True,
        )

    def unarchive(self, command: UnarchiveProjectCommand) -> Project:
        return self._transition(
            command.actor,
            command.project_id,
            ProjectLifecycle.ACTIVE,
            action="project.unarchive",
            allowed_from=frozenset({ProjectLifecycle.ARCHIVED}),
        )

    def remove(self, command: RemoveProjectCommand) -> Project:
        if not command.confirmed:
            raise InvalidProjectError("project removal requires explicit confirmation")
        return self._transition(
            command.actor,
            command.project_id,
            ProjectLifecycle.REMOVED,
            action="project.remove",
            allowed_from=frozenset(
                {
                    ProjectLifecycle.ACTIVE,
                    ProjectLifecycle.SUSPENDED,
                    ProjectLifecycle.ARCHIVED,
                }
            ),
            require_no_executions=True,
            reason=command.reason,
        )

    def list_projects(self, *, admin: bool = False) -> Sequence[Project]:
        if admin:
            states = set(ProjectLifecycle)
        else:
            states = {ProjectLifecycle.ACTIVE, ProjectLifecycle.SUSPENDED}
        return self._projects.list_projects(states)

    def get_project(self, project_id: UUID) -> Project:
        project = self._load_project(project_id)
        if not project.is_visible_to_ordinary_lookup:
            raise ProjectNotFoundError(project_id)
        return project

    def get_project_by_slug(self, slug: str) -> Project:
        project = self._projects.get_project_by_slug(ProjectSlug(slug))
        if project is None or not project.is_visible_to_ordinary_lookup:
            raise ProjectNotFoundError(slug)
        return project

    def privileged_lookup(self, command: PrivilegedProjectLookupCommand) -> PrivilegedProjectRecord:
        actor = _require_actor(command.actor)
        operation = PRIVILEGED_PROJECT_LOOKUP_OPERATION
        scope = PRIVILEGED_PROJECT_LOOKUP_SCOPE
        correlation_id = new_uuid7()
        target = _describe_lookup_target(command)

        decision = self._authorizer.authorize(actor, operation, scope)
        if decision is None or not decision.covers(actor, operation, scope):
            try:
                self._audit.record(
                    AuditEvent(
                        entity_type="project",
                        entity_id=target,
                        action=operation,
                        actor=actor,
                        correlation_id=correlation_id,
                        outcome=AuditOutcome.DENIED,
                        metadata={"target": target, "scope": scope},
                    )
                )
                self._projects.commit()
            except Exception:
                self._projects.rollback()
                raise
            raise PrivilegedProjectLookupDeniedError(actor.actor_id)

        project = self._resolve_privileged_target(command)
        associations = tuple(self._projects.associations_for_project(project.id))
        try:
            self._audit.record(
                AuditEvent(
                    entity_type="project",
                    entity_id=str(project.id),
                    action=operation,
                    actor=actor,
                    correlation_id=correlation_id,
                    outcome=AuditOutcome.SUCCESS,
                    metadata={
                        "target": target,
                        "scope": scope,
                        "lifecycle": project.lifecycle.value,
                    },
                )
            )
            self._projects.commit()
        except Exception:
            self._projects.rollback()
            raise
        return PrivilegedProjectRecord(project=project, associations=associations)

    def require_primary_association(self, project_id: UUID) -> ProjectRepositoryAssociation:
        for association in self._projects.associations_for_project(project_id):
            if association.status is AssociationStatus.ACTIVE and association.is_primary:
                return association
        raise NoPrimaryRepositoryError(project_id)

    def execution_reference(self, project_id: UUID) -> ExecutionRelationshipReference:
        project = self._load_project(project_id)
        primary = self.require_primary_association(project.id)
        return ExecutionRelationshipReference(
            project_id=project.id,
            repository_id=primary.repository_id,
            association_id=primary.id,
        )

    def execution_eligibility(self, project_id: UUID) -> ProjectExecutionEligibility:
        project = self._load_project(project_id)
        try:
            primary = self.require_primary_association(project.id)
        except NoPrimaryRepositoryError:
            primary = None
        return ProjectExecutionEligibility(
            lifecycle=project.lifecycle,
            primary_repository_id=None if primary is None else primary.repository_id,
            primary_association_id=None if primary is None else primary.id,
        )

    def _transition(
        self,
        actor: ActorContext,
        project_id: UUID,
        target: ProjectLifecycle,
        *,
        action: str,
        allowed_from: frozenset[ProjectLifecycle],
        reason: str | None = None,
        require_no_executions: bool = False,
    ) -> Project:
        actor = _require_actor(actor)
        project = self._load_project(project_id)
        if project.lifecycle is target:
            return project
        if project.lifecycle is ProjectLifecycle.REMOVED:
            raise ProjectRemovedError(project_id)
        if project.lifecycle not in allowed_from:
            raise InvalidLifecycleTransitionError(project.lifecycle, target)
        if require_no_executions and self._executions.project_has_active_executions(project_id):
            raise ProjectHasActiveExecutionsError(project_id)

        correlation_id = new_uuid7()
        try:
            updated = project.transition_to(target)
            if target is ProjectLifecycle.REMOVED:
                ended_at = datetime.now(UTC)
                for association in self._projects.associations_for_project(project.id):
                    if association.status is AssociationStatus.ACTIVE:
                        self._projects.save_association(association.close(ended_at))
                self._cleanup.revoke_project_credentials(project.id)
                self._cleanup.clean_project_temporary_data(project.id)
            self._projects.save_project(updated)
            metadata: dict[str, object] = {
                "from": project.lifecycle.value,
                "to": target.value,
            }
            if reason:
                metadata["reason"] = reason
            self._audit.record(
                AuditEvent(
                    entity_type="project",
                    entity_id=str(project.id),
                    action=action,
                    actor=actor,
                    correlation_id=correlation_id,
                    outcome=AuditOutcome.SUCCESS,
                    metadata=metadata,
                )
            )
            self._projects.commit()
        except Exception:
            self._projects.rollback()
            raise
        return updated

    def _validate_selections(
        self,
        selections: tuple[ConfigurationProfileSelection, ...],
        supported_capabilities: frozenset[str],
    ) -> tuple[ConfigurationProfileSelection, ...]:
        by_type: dict[ProfileType, ConfigurationProfileSelection] = {}
        for selection in selections:
            if not isinstance(selection, ConfigurationProfileSelection):
                raise InvalidProfileSelectionError(
                    "profile selections must be ConfigurationProfileSelection values"
                )
            if selection.profile_type in by_type:
                raise InvalidProfileSelectionError(
                    f"duplicate profile selection for type {selection.profile_type.value!r}"
                )
            by_type[selection.profile_type] = selection
        missing = [
            profile_type.value for profile_type in ProfileType if profile_type not in by_type
        ]
        if missing:
            raise MissingRequiredProfileSelectionError(missing)
        ordered: list[ConfigurationProfileSelection] = []
        for profile_type in ProfileType:
            selection = by_type[profile_type]
            self._registry.resolve(selection, supported_capabilities, allow_deprecated=False)
            ordered.append(selection)
        return tuple(ordered)

    def _ensure_repository(self, item: RepositoryInput) -> Repository:
        repository = self._projects.repository_by_identity(item.provider, item.external_id)
        if repository is not None:
            return repository
        repository = Repository(
            provider=item.provider,
            external_id=item.external_id,
            locator=item.locator,
            default_branch=item.default_branch,
            metadata=dict(item.metadata),
        )
        self._projects.add_repository(repository)
        return repository

    def _resolve_privileged_target(self, command: PrivilegedProjectLookupCommand) -> Project:
        if command.project_id is not None:
            project = self._projects.get_project(command.project_id)
            if project is None:
                raise ProjectNotFoundError(command.project_id)
            return project
        if command.slug is not None:
            project = self._projects.get_project_by_slug(ProjectSlug(command.slug))
            if project is None:
                raise ProjectNotFoundError(command.slug)
            return project
        raise InvalidProjectError("privileged lookup requires a project target")

    def _load_project(self, project_id: UUID) -> Project:
        project = self._projects.get_project(project_id)
        if project is None:
            raise ProjectNotFoundError(project_id)
        return project


def _describe_lookup_target(command: PrivilegedProjectLookupCommand) -> str:
    if command.project_id is not None:
        return str(command.project_id)
    return str(command.slug)


def _require_actor(actor: ActorContext) -> ActorContext:
    if not isinstance(actor, ActorContext):
        raise InvalidActorContextError("a valid actor context is required")
    return actor
