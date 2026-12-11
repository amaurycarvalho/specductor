from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from specductor.application.audit import AuditService
from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.profile_bootstrap import ensure_initial_profiles
from specductor.application.registration import (
    ArchiveProjectCommand,
    AssociateRepositoryCommand,
    ChangeProfileSelectionsCommand,
    CloseAssociationCommand,
    PrivilegedProjectLookupCommand,
    ProjectRegistrationService,
    ReactivateProjectCommand,
    RegisterProjectCommand,
    RemoveProjectCommand,
    RenameProjectCommand,
    RepositoryInput,
    SuspendProjectCommand,
    UnarchiveProjectCommand,
)
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import AuditOutcome, AuditQuery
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
    ArchivedProjectReadOnlyError,
    AssociationConflictError,
    DuplicateProjectSlugError,
    DuplicateRepositoryAssociationError,
    InvalidActorContextError,
    InvalidLifecycleTransitionError,
    InvalidProjectError,
    MissingRequiredProfileSelectionError,
    NoPrimaryRepositoryError,
    PrivilegedProjectLookupDeniedError,
    ProfileNotFoundError,
    ProjectHasActiveExecutionsError,
    ProjectNotFoundError,
    ProjectRemovedError,
    RepositoryHasActiveExecutionsError,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.project import (
    AssociationStatus,
    ProjectLifecycle,
    ProjectRepositoryAssociation,
    Repository,
)
from specductor.infrastructure import models
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
from specductor.infrastructure.models import (
    ProjectModel,
    ProjectRepositoryAssociationModel,
)
from specductor.infrastructure.profile_repository import SqlAlchemyProfileStore
from specductor.infrastructure.project_repository import SqlAlchemyProjectStore

SEED_PROFILE_IDS: dict[ProfileType, str] = {
    ProfileType.SPECIFICATION_FRAMEWORK: "spec-driven-default",
    ProfileType.AGENT_ORCHESTRATOR_RUNTIME: "runtime-default",
    ProfileType.EXECUTION_ENVIRONMENT: "sandbox-default",
    ProfileType.AUTHORIZATION_POLICY: "standard-approval",
}


def actor() -> ActorContext:
    return ActorContext(
        actor_id="admin-1",
        actor_type=ActorType.HUMAN,
        actor_source="control-plane",
        authorization_context="authz-admin",
    )


def selections() -> tuple[ConfigurationProfileSelection, ...]:
    return tuple(
        ConfigurationProfileSelection(
            profile_type=profile_type,
            profile_id=SEED_PROFILE_IDS[profile_type],
            version=1,
        )
        for profile_type in ProfileType
    )


def repository_input(external_id: str = "1", slug: str = "acme") -> RepositoryInput:
    return RepositoryInput(provider="github", external_id=external_id, locator=f"acme/{slug}")


def register_command(
    slug: str = "acme",
    *,
    external_id: str = "1",
    profile_selections: tuple[ConfigurationProfileSelection, ...] | None = None,
    repositories: tuple[RepositoryInput, ...] | None = None,
    selected_actor: ActorContext | None = None,
) -> RegisterProjectCommand:
    return RegisterProjectCommand(
        actor=actor() if selected_actor is None else selected_actor,
        slug=slug,
        display_name=slug.replace("-", " ").title(),
        profile_selections=selections() if profile_selections is None else profile_selections,
        repositories=(repository_input(external_id, slug),)
        if repositories is None
        else repositories,
    )


class FakeExecutions:
    def __init__(self) -> None:
        self.projects: set[UUID] = set()
        self.repositories: set[UUID] = set()

    def project_has_active_executions(self, project_id: UUID) -> bool:
        return project_id in self.projects

    def repository_has_active_executions(self, repository_id: UUID) -> bool:
        return repository_id in self.repositories


class RecordingCleanup:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    def revoke_repository_credentials(self, project_id: UUID, repository_id: UUID) -> None:
        self.calls.append(("revoke_repository", project_id, repository_id))

    def clean_repository_temporary_data(self, repository_id: UUID) -> None:
        self.calls.append(("clean_repository", repository_id))

    def revoke_project_credentials(self, project_id: UUID) -> None:
        self.calls.append(("revoke_project", project_id))

    def clean_project_temporary_data(self, project_id: UUID) -> None:
        self.calls.append(("clean_project", project_id))


class AllowPrivilegedLookups:
    def authorize(
        self, actor: ActorContext, operation: str, scope: str
    ) -> PrivilegedAuthorizationDecision:
        return PrivilegedAuthorizationDecision(
            actor_id=actor.actor_id, operation=operation, scope=scope
        )


class MismatchedPrivilegedLookups:
    def authorize(
        self, actor: ActorContext, operation: str, scope: str
    ) -> PrivilegedAuthorizationDecision:
        return PrivilegedAuthorizationDecision(
            actor_id="someone-else", operation=operation, scope=scope
        )


class SpyProjectStore(SqlAlchemyProjectStore):
    def __init__(self, session: Session) -> None:
        super().__init__(session)
        self.reads: list[tuple[str, object]] = []

    def get_project(self, project_id: UUID):
        self.reads.append(("id", project_id))
        return super().get_project(project_id)

    def get_project_by_slug(self, slug):
        self.reads.append(("slug", slug))
        return super().get_project_by_slug(slug)


@pytest.fixture()
def store(session: Session) -> SqlAlchemyProjectStore:
    return SqlAlchemyProjectStore(session)


@pytest.fixture()
def registry(session: Session) -> ProfileRegistry:
    registry = ProfileRegistry(SqlAlchemyProfileStore(session))
    ensure_initial_profiles(registry)
    return registry


@pytest.fixture()
def audit(session: Session) -> AuditService:
    return AuditService(SqlAlchemyAuditStore(session))


@pytest.fixture()
def executions() -> FakeExecutions:
    return FakeExecutions()


@pytest.fixture()
def cleanup() -> RecordingCleanup:
    return RecordingCleanup()


@pytest.fixture()
def service(
    store: SqlAlchemyProjectStore,
    registry: ProfileRegistry,
    audit: AuditService,
    executions: FakeExecutions,
    cleanup: RecordingCleanup,
) -> ProjectRegistrationService:
    return ProjectRegistrationService(store, registry, audit, executions, cleanup)


@pytest.fixture()
def privileged_service(
    store: SqlAlchemyProjectStore,
    registry: ProfileRegistry,
    audit: AuditService,
    executions: FakeExecutions,
    cleanup: RecordingCleanup,
) -> ProjectRegistrationService:
    return ProjectRegistrationService(
        store,
        registry,
        audit,
        executions,
        cleanup,
        authorizer=AllowPrivilegedLookups(),
    )


def project_count(session: Session) -> int:
    return int(session.scalar(select(func.count()).select_from(ProjectModel)) or 0)


def audit_actions(session: Session) -> list[str]:
    records = SqlAlchemyAuditStore(session).query(AuditQuery(limit=1000))
    return [record.action for record in records]


def test_registers_project_with_selections_and_primary_association(
    session: Session, store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())

    assert project.lifecycle is ProjectLifecycle.ACTIVE
    assert len(project.profile_selections) == 4
    assert project.accepts_new_executions is True
    primary = service.require_primary_association(project.id)
    assert primary.is_primary is True
    assert primary.project_id == project.id
    assert store.repository_by_identity("github", "1") is not None
    assert "project.register" in audit_actions(session)


def test_rejects_duplicate_project_slug(
    session: Session, service: ProjectRegistrationService
) -> None:
    service.register(register_command(external_id="1"))

    with pytest.raises(DuplicateProjectSlugError):
        service.register(register_command(external_id="2"))

    assert project_count(session) == 1


def test_rejects_repository_already_actively_associated(
    session: Session, service: ProjectRegistrationService
) -> None:
    service.register(register_command("acme", external_id="1"))

    with pytest.raises(DuplicateRepositoryAssociationError):
        service.register(register_command("other", external_id="1"))

    assert project_count(session) == 1


def test_reuses_canonical_repository_identity_after_deassociation(
    session: Session, store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    first = service.register(register_command("acme", external_id="1"))
    association = service.require_primary_association(first.id)
    repository_id = association.repository_id
    service.close_association(CloseAssociationCommand(actor=actor(), association_id=association.id))

    second = service.register(register_command("other", external_id="1"))

    reused = service.require_primary_association(second.id)
    assert reused.repository_id == repository_id
    assert store.get_repository(repository_id) is not None


def test_repository_can_exist_without_active_association(
    session: Session, store: SqlAlchemyProjectStore
) -> None:
    repository = Repository(provider="github", external_id="42", locator="acme/lib")
    store.add_repository(repository)
    store.commit()

    assert store.repository_by_identity("github", "42") == repository
    assert store.active_association_for_repository(repository.id) is None


def test_close_primary_association_promotes_remaining_association(
    session: Session,
    store: SqlAlchemyProjectStore,
    service: ProjectRegistrationService,
    cleanup: RecordingCleanup,
) -> None:
    project = service.register(register_command("acme", external_id="1"))
    primary = service.require_primary_association(project.id)
    secondary = service.associate(
        AssociateRepositoryCommand(
            actor=actor(), project_id=project.id, repository=repository_input("2", "acme")
        )
    )
    assert secondary.is_primary is False

    closed = service.close_association(
        CloseAssociationCommand(actor=actor(), association_id=primary.id)
    )

    assert closed.status is AssociationStatus.CLOSED
    assert closed.ended_at is not None
    promoted = service.require_primary_association(project.id)
    assert promoted.id == secondary.id
    assert ("revoke_repository", project.id, primary.repository_id) in cleanup.calls
    assert ("clean_repository", primary.repository_id) in cleanup.calls
    actions = audit_actions(session)
    assert "project.repository.detach" in actions
    assert "project.primary.promote" in actions


def test_primary_promotion_breaks_ties_by_repository_id(
    session: Session,
    store: SqlAlchemyProjectStore,
    service: ProjectRegistrationService,
) -> None:
    project = service.register(register_command("acme", external_id="1"))
    primary = service.require_primary_association(project.id)
    began_at = primary.began_at + timedelta(minutes=1)
    candidates: list[ProjectRepositoryAssociation] = []
    for external_id in ("2", "3"):
        repository = Repository(
            provider="github", external_id=external_id, locator=f"acme/{external_id}"
        )
        store.add_repository(repository)
        association = ProjectRepositoryAssociation(
            project_id=project.id,
            repository_id=repository.id,
            began_at=began_at,
            is_primary=False,
        )
        store.add_association(association)
        candidates.append(association)
    store.commit()

    service.close_association(CloseAssociationCommand(actor=actor(), association_id=primary.id))

    expected = min(candidates, key=lambda item: str(item.repository_id))
    assert service.require_primary_association(project.id).id == expected.id


def test_database_allows_active_to_closed_transition_and_rejects_later_updates(
    session: Session, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())
    association = service.require_primary_association(project.id)

    session.execute(
        update(ProjectRepositoryAssociationModel)
        .where(ProjectRepositoryAssociationModel.id == association.id)
        .values(status="closed", ended_at=datetime.now(UTC))
    )
    session.commit()

    forbidden = (
        {"status": "active", "ended_at": None},
        {"began_at": datetime.now(UTC) - timedelta(days=1)},
        {"ended_at": datetime.now(UTC) + timedelta(days=1)},
        {"is_primary": True},
        {"project_id": new_uuid7()},
        {"repository_id": new_uuid7()},
    )
    for values in forbidden:
        with pytest.raises(DBAPIError):
            session.execute(
                update(ProjectRepositoryAssociationModel)
                .where(ProjectRepositoryAssociationModel.id == association.id)
                .values(**values)
            )
        session.rollback()


def test_database_rejects_two_active_owners(
    session: Session, store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    first = service.register(register_command("acme", external_id="1"))
    second = service.register(register_command("other", external_id="2"))
    repository_id = service.require_primary_association(first.id).repository_id

    with pytest.raises(AssociationConflictError):
        store.add_association(
            ProjectRepositoryAssociation(
                project_id=second.id,
                repository_id=repository_id,
                began_at=datetime.now(UTC),
                is_primary=False,
            )
        )
    store.rollback()


def test_database_rejects_two_active_primaries(
    session: Session, store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command("acme", external_id="1"))
    repository = Repository(provider="github", external_id="2", locator="acme/second")
    store.add_repository(repository)
    with pytest.raises(AssociationConflictError):
        store.add_association(
            ProjectRepositoryAssociation(
                project_id=project.id,
                repository_id=repository.id,
                began_at=datetime.now(UTC),
                is_primary=True,
            )
        )
    store.rollback()


def test_reassociation_creates_a_new_record(
    store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())
    first = service.require_primary_association(project.id)
    service.close_association(CloseAssociationCommand(actor=actor(), association_id=first.id))

    second = service.associate(
        AssociateRepositoryCommand(
            actor=actor(), project_id=project.id, repository=repository_input("1", "acme")
        )
    )

    assert second.id != first.id
    assert second.status is AssociationStatus.ACTIVE
    assert second.repository_id == first.repository_id
    assert service.require_primary_association(project.id).id == second.id
    untouched = store.get_association(first.id)
    assert untouched is not None
    assert untouched.status is AssociationStatus.CLOSED


def test_require_primary_fails_when_no_active_association_remains(
    service: ProjectRegistrationService,
) -> None:
    project = service.register(register_command())
    association = service.require_primary_association(project.id)
    service.close_association(CloseAssociationCommand(actor=actor(), association_id=association.id))

    with pytest.raises(NoPrimaryRepositoryError):
        service.require_primary_association(project.id)
    with pytest.raises(NoPrimaryRepositoryError):
        service.execution_reference(project.id)


def test_registration_rejects_missing_required_selection(
    session: Session, service: ProjectRegistrationService
) -> None:
    with pytest.raises(MissingRequiredProfileSelectionError):
        service.register(register_command(profile_selections=selections()[:3]))
    assert project_count(session) == 0


def test_registration_rejects_unresolvable_selection(
    session: Session, service: ProjectRegistrationService
) -> None:
    broken = (
        ConfigurationProfileSelection(
            profile_type=ProfileType.SPECIFICATION_FRAMEWORK,
            profile_id="missing-profile",
            version=1,
        ),
        *selections()[1:],
    )
    with pytest.raises(ProfileNotFoundError):
        service.register(register_command(profile_selections=broken))
    assert project_count(session) == 0


def test_registration_requires_valid_actor(service: ProjectRegistrationService) -> None:
    command = register_command()
    with_actorless = RegisterProjectCommand(
        actor=None,  # type: ignore[arg-type]
        slug=command.slug,
        display_name=command.display_name,
        profile_selections=command.profile_selections,
        repositories=command.repositories,
    )
    with pytest.raises(InvalidActorContextError):
        service.register(with_actorless)


def test_suspend_and_reactivate(session: Session, service: ProjectRegistrationService) -> None:
    project = service.register(register_command())

    suspended = service.suspend(
        SuspendProjectCommand(actor=actor(), project_id=project.id, reason="maintenance")
    )
    assert suspended.lifecycle is ProjectLifecycle.SUSPENDED
    assert suspended.accepts_new_executions is False
    assert "project.suspend" in audit_actions(session)

    reactivated = service.reactivate(ReactivateProjectCommand(actor=actor(), project_id=project.id))
    assert reactivated.lifecycle is ProjectLifecycle.ACTIVE


def test_invalid_transitions_are_rejected(service: ProjectRegistrationService) -> None:
    project = service.register(register_command())
    service.suspend(
        SuspendProjectCommand(actor=actor(), project_id=project.id, reason="maintenance")
    )

    with pytest.raises(InvalidLifecycleTransitionError):
        service.unarchive(UnarchiveProjectCommand(actor=actor(), project_id=project.id))


def test_archive_requires_no_active_executions(
    service: ProjectRegistrationService, executions: FakeExecutions
) -> None:
    project = service.register(register_command())
    executions.projects.add(project.id)

    with pytest.raises(ProjectHasActiveExecutionsError):
        service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))

    executions.projects.discard(project.id)
    archived = service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))
    assert archived.lifecycle is ProjectLifecycle.ARCHIVED
    unarchived = service.unarchive(UnarchiveProjectCommand(actor=actor(), project_id=project.id))
    assert unarchived.lifecycle is ProjectLifecycle.ACTIVE


def test_lifecycle_visibility(
    service: ProjectRegistrationService,
) -> None:
    active = service.register(register_command("active-proj", external_id="1"))
    suspended = service.register(register_command("suspended-proj", external_id="2"))
    archived = service.register(register_command("archived-proj", external_id="3"))
    removed = service.register(register_command("removed-proj", external_id="4"))

    service.suspend(SuspendProjectCommand(actor=actor(), project_id=suspended.id, reason="hold"))
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=archived.id))
    service.remove(
        RemoveProjectCommand(actor=actor(), project_id=removed.id, reason="done", confirmed=True)
    )

    default_ids = {project.id for project in service.list_projects()}
    assert default_ids == {active.id, suspended.id}

    admin_ids = {project.id for project in service.list_projects(admin=True)}
    assert admin_ids == {active.id, suspended.id, archived.id, removed.id}
    removed_record = next(
        project for project in service.list_projects(admin=True) if project.id == removed.id
    )
    assert removed_record.lifecycle is ProjectLifecycle.REMOVED
    with pytest.raises(ProjectNotFoundError):
        service.get_project(removed.id)


def test_removed_is_terminal_and_identity_is_not_reused(
    session: Session, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command("acme", external_id="1"))
    removed = service.remove(
        RemoveProjectCommand(actor=actor(), project_id=project.id, reason="done", confirmed=True)
    )
    assert removed.lifecycle is ProjectLifecycle.REMOVED

    with pytest.raises(ProjectRemovedError):
        service.reactivate(ReactivateProjectCommand(actor=actor(), project_id=project.id))

    with pytest.raises(DuplicateProjectSlugError):
        service.register(register_command("acme", external_id="9"))

    admin_ids = {candidate.id for candidate in service.list_projects(admin=True)}
    assert project.id in admin_ids
    assert project_count(session) == 1


def test_lifecycle_transitions_are_idempotent(
    session: Session, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())

    service.suspend(
        SuspendProjectCommand(actor=actor(), project_id=project.id, reason="maintenance")
    )
    service.suspend(
        SuspendProjectCommand(actor=actor(), project_id=project.id, reason="maintenance")
    )

    assert audit_actions(session).count("project.suspend") == 1


def test_lifecycle_requires_actor(service: ProjectRegistrationService) -> None:
    project = service.register(register_command())
    with pytest.raises(InvalidActorContextError):
        service.suspend(
            SuspendProjectCommand(actor=None, project_id=project.id, reason="x")  # type: ignore[arg-type]
        )


def test_deassociation_is_guarded_by_active_executions(
    service: ProjectRegistrationService, executions: FakeExecutions
) -> None:
    project = service.register(register_command())
    association = service.require_primary_association(project.id)
    executions.repositories.add(association.repository_id)

    with pytest.raises(RepositoryHasActiveExecutionsError):
        service.close_association(
            CloseAssociationCommand(actor=actor(), association_id=association.id)
        )

    executions.repositories.discard(association.repository_id)
    closed = service.close_association(
        CloseAssociationCommand(actor=actor(), association_id=association.id)
    )
    assert closed.status is AssociationStatus.CLOSED


def test_removal_requires_confirmation_and_no_active_executions(
    service: ProjectRegistrationService, executions: FakeExecutions
) -> None:
    project = service.register(register_command())

    with pytest.raises(InvalidProjectError):
        service.remove(RemoveProjectCommand(actor=actor(), project_id=project.id, reason="done"))

    executions.projects.add(project.id)
    with pytest.raises(ProjectHasActiveExecutionsError):
        service.remove(
            RemoveProjectCommand(
                actor=actor(), project_id=project.id, reason="done", confirmed=True
            )
        )


def test_removal_closes_associations_and_preserves_identities(
    store: SqlAlchemyProjectStore,
    service: ProjectRegistrationService,
    cleanup: RecordingCleanup,
) -> None:
    project = service.register(register_command())
    primary = service.require_primary_association(project.id)
    repository_id = primary.repository_id

    service.remove(
        RemoveProjectCommand(actor=actor(), project_id=project.id, reason="done", confirmed=True)
    )

    association = store.get_association(primary.id)
    assert association is not None
    assert association.status is AssociationStatus.CLOSED
    assert store.get_repository(repository_id) is not None
    assert ("revoke_project", project.id) in cleanup.calls
    assert ("clean_project", project.id) in cleanup.calls


def test_execution_reference_uses_canonical_identifiers(
    service: ProjectRegistrationService,
) -> None:
    project = service.register(register_command())
    primary = service.require_primary_association(project.id)

    reference = service.execution_reference(project.id)

    assert reference.project_id == project.id
    assert reference.repository_id == primary.repository_id
    assert reference.association_id == primary.id


def test_archived_project_rejects_identity_changes(
    store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))

    with pytest.raises(ArchivedProjectReadOnlyError):
        service.rename(
            RenameProjectCommand(
                project_id=project.id, slug="acme-portal", display_name="Acme Portal"
            )
        )

    unchanged = store.get_project(project.id)
    assert unchanged is not None
    assert unchanged.slug.value == "acme"
    assert unchanged.display_name == "Acme"
    assert unchanged.lifecycle is ProjectLifecycle.ARCHIVED


def test_archived_project_rejects_profile_selection_changes(
    store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())
    before = store.get_project(project.id)
    assert before is not None
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))

    with pytest.raises(ArchivedProjectReadOnlyError):
        service.change_profile_selections(
            ChangeProfileSelectionsCommand(
                actor=actor(), project_id=project.id, profile_selections=selections()
            )
        )

    after = store.get_project(project.id)
    assert after is not None
    assert after.profile_selections == before.profile_selections


def test_archived_project_rejects_association_changes_but_removal_closes_them(
    store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())
    primary = service.require_primary_association(project.id)
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))

    with pytest.raises(ArchivedProjectReadOnlyError):
        service.associate(
            AssociateRepositoryCommand(
                actor=actor(), project_id=project.id, repository=repository_input("2", "acme")
            )
        )
    with pytest.raises(ArchivedProjectReadOnlyError):
        service.close_association(CloseAssociationCommand(actor=actor(), association_id=primary.id))

    untouched = store.get_association(primary.id)
    assert untouched is not None
    assert untouched.status is AssociationStatus.ACTIVE

    service.remove(
        RemoveProjectCommand(actor=actor(), project_id=project.id, reason="done", confirmed=True)
    )

    closed = store.get_association(primary.id)
    assert closed is not None
    assert closed.status is AssociationStatus.CLOSED


def test_archived_only_allows_governance_transitions(
    service: ProjectRegistrationService,
) -> None:
    project = service.register(register_command())
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))

    with pytest.raises(InvalidLifecycleTransitionError):
        service.suspend(
            SuspendProjectCommand(actor=actor(), project_id=project.id, reason="maintenance")
        )

    unarchived = service.unarchive(UnarchiveProjectCommand(actor=actor(), project_id=project.id))
    assert unarchived.lifecycle is ProjectLifecycle.ACTIVE

    service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))
    removed = service.remove(
        RemoveProjectCommand(actor=actor(), project_id=project.id, reason="done", confirmed=True)
    )
    assert removed.lifecycle is ProjectLifecycle.REMOVED


def test_suspended_blocks_new_executions_but_not_content_mutations(
    service: ProjectRegistrationService,
) -> None:
    project = service.register(register_command())

    suspended = service.suspend(
        SuspendProjectCommand(actor=actor(), project_id=project.id, reason="maintenance")
    )
    assert suspended.lifecycle is ProjectLifecycle.SUSPENDED
    assert suspended.accepts_new_executions is False

    renamed = service.rename(
        RenameProjectCommand(project_id=project.id, slug="acme-portal", display_name="Acme Portal")
    )
    assert renamed.lifecycle is ProjectLifecycle.SUSPENDED
    assert renamed.slug.value == "acme-portal"

    updated = service.change_profile_selections(
        ChangeProfileSelectionsCommand(
            actor=actor(), project_id=project.id, profile_selections=selections()
        )
    )
    assert updated.lifecycle is ProjectLifecycle.SUSPENDED

    association = service.associate(
        AssociateRepositoryCommand(
            actor=actor(), project_id=project.id, repository=repository_input("2", "acme")
        )
    )
    assert association.status is AssociationStatus.ACTIVE


def test_ordinary_lookup_excludes_archived_and_removed_by_id_and_slug(
    service: ProjectRegistrationService,
) -> None:
    active = service.register(register_command("active-proj", external_id="1"))
    suspended = service.register(register_command("suspended-proj", external_id="2"))
    archived = service.register(register_command("archived-proj", external_id="3"))
    removed = service.register(register_command("removed-proj", external_id="4"))
    aliased = service.register(register_command("alias-proj", external_id="5"))
    service.rename(RenameProjectCommand(project_id=aliased.id, slug="alias-renamed"))

    service.suspend(SuspendProjectCommand(actor=actor(), project_id=suspended.id, reason="hold"))
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=archived.id))
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=aliased.id))
    service.remove(
        RemoveProjectCommand(actor=actor(), project_id=removed.id, reason="done", confirmed=True)
    )

    assert service.get_project(active.id).id == active.id
    assert service.get_project(suspended.id).id == suspended.id
    assert service.get_project_by_slug("active-proj").id == active.id
    assert service.get_project_by_slug("suspended-proj").id == suspended.id

    for hidden in (archived, removed):
        with pytest.raises(ProjectNotFoundError):
            service.get_project(hidden.id)
        with pytest.raises(ProjectNotFoundError):
            service.get_project_by_slug(hidden.slug.value)
    with pytest.raises(ProjectNotFoundError):
        service.get_project_by_slug("alias-proj")
    with pytest.raises(ProjectNotFoundError):
        service.get_project_by_slug("alias-renamed")


def test_privileged_lookup_returns_historical_records_for_authorized_actor(
    privileged_service: ProjectRegistrationService, session: Session
) -> None:
    project = privileged_service.register(register_command())
    primary = privileged_service.require_primary_association(project.id)
    privileged_service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))

    archived = privileged_service.privileged_lookup(
        PrivilegedProjectLookupCommand(actor=actor(), project_id=project.id)
    )
    assert archived.project.lifecycle is ProjectLifecycle.ARCHIVED
    assert [association.id for association in archived.associations] == [primary.id]

    by_slug = privileged_service.privileged_lookup(
        PrivilegedProjectLookupCommand(actor=actor(), slug="acme")
    )
    assert by_slug.project.id == project.id

    privileged_service.remove(
        RemoveProjectCommand(actor=actor(), project_id=project.id, reason="done", confirmed=True)
    )
    removed = privileged_service.privileged_lookup(
        PrivilegedProjectLookupCommand(actor=actor(), project_id=project.id)
    )
    assert removed.project.lifecycle is ProjectLifecycle.REMOVED
    assert all(
        association.status is AssociationStatus.CLOSED for association in removed.associations
    )

    records = SqlAlchemyAuditStore(session).query(
        AuditQuery(action=PRIVILEGED_PROJECT_LOOKUP_OPERATION, limit=1000)
    )
    assert records
    assert all(record.actor.actor_id == "admin-1" for record in records)
    assert all(record.outcome is AuditOutcome.SUCCESS for record in records)


def test_privileged_lookup_denies_untrusted_actor_before_repository_access(
    session: Session,
    registry: ProfileRegistry,
    audit: AuditService,
    executions: FakeExecutions,
    cleanup: RecordingCleanup,
) -> None:
    store = SpyProjectStore(session)
    service = ProjectRegistrationService(store, registry, audit, executions, cleanup)
    project = service.register(register_command())
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))
    store.reads.clear()

    with pytest.raises(PrivilegedProjectLookupDeniedError):
        service.privileged_lookup(
            PrivilegedProjectLookupCommand(actor=actor(), project_id=project.id)
        )

    assert store.reads == []
    denials = SqlAlchemyAuditStore(session).query(
        AuditQuery(action=PRIVILEGED_PROJECT_LOOKUP_OPERATION, outcome=AuditOutcome.DENIED)
    )
    assert len(denials) == 1
    assert denials[0].actor == actor()
    assert denials[0].correlation_id is not None


def test_privileged_lookup_rejects_a_decision_that_does_not_match_the_actor(
    session: Session,
    registry: ProfileRegistry,
    audit: AuditService,
    executions: FakeExecutions,
    cleanup: RecordingCleanup,
) -> None:
    service = ProjectRegistrationService(
        SqlAlchemyProjectStore(session),
        registry,
        audit,
        executions,
        cleanup,
        authorizer=MismatchedPrivilegedLookups(),
    )
    project = service.register(register_command())
    service.archive(ArchiveProjectCommand(actor=actor(), project_id=project.id))

    with pytest.raises(PrivilegedProjectLookupDeniedError):
        service.privileged_lookup(
            PrivilegedProjectLookupCommand(actor=actor(), project_id=project.id)
        )

    denials = SqlAlchemyAuditStore(session).query(
        AuditQuery(action=PRIVILEGED_PROJECT_LOOKUP_OPERATION, outcome=AuditOutcome.DENIED)
    )
    assert len(denials) == 1


def test_privileged_lookup_scope_is_fixed_by_the_contract() -> None:
    decision = PrivilegedAuthorizationDecision(
        actor_id="admin-1",
        operation=PRIVILEGED_PROJECT_LOOKUP_OPERATION,
        scope=PRIVILEGED_PROJECT_LOOKUP_SCOPE,
    )
    assert decision.covers(
        actor(), PRIVILEGED_PROJECT_LOOKUP_OPERATION, PRIVILEGED_PROJECT_LOOKUP_SCOPE
    )
    assert not decision.covers(actor(), PRIVILEGED_PROJECT_LOOKUP_OPERATION, "arbitrary:scope")


def test_privileged_lookup_contract_has_no_reverse_dependencies() -> None:
    source_root = Path(__file__).resolve().parents[2] / "src" / "specductor"
    authorization = (source_root / "domain" / "authorization.py").read_text(encoding="utf-8")
    registration = (source_root / "application" / "registration.py").read_text(encoding="utf-8")
    assert "platform-security-governance" in authorization.lower()
    for forbidden in (
        "orchestration",
        "provisioning",
        "messaging",
        "rabbitmq",
        "outbox",
        "inbox",
    ):
        assert forbidden not in authorization.lower()
        assert forbidden not in registration.lower()


def test_project_domain_has_no_execution_or_broker_concepts() -> None:
    for name in ("ExecutionRequestModel", "ExecutionSessionModel", "OutboxModel", "InboxModel"):
        assert not hasattr(models, name)

    project_source = (
        (Path(__file__).resolve().parents[2] / "src" / "specductor" / "domain" / "project.py")
        .read_text(encoding="utf-8")
        .lower()
    )
    for forbidden in (
        "rabbitmq",
        "exchange",
        "routing-key",
        "routing_key",
        "outbox",
        "inbox",
        "executionrequest",
        "executionsession",
    ):
        assert forbidden not in project_source
