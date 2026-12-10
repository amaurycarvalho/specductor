from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from specductor.application.audit import AuditService
from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.profile_bootstrap import ensure_initial_profiles
from specductor.application.registration import (
    ArchiveProjectCommand,
    AssociateRepositoryCommand,
    CloseAssociationCommand,
    ProjectRegistrationService,
    ReactivateProjectCommand,
    RegisterProjectCommand,
    RemoveProjectCommand,
    RepositoryInput,
    SuspendProjectCommand,
    UnarchiveProjectCommand,
)
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import AuditQuery
from specductor.domain.configuration_profile import (
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    DuplicateProjectSlugError,
    DuplicateRepositoryAssociationError,
    InvalidActorContextError,
    InvalidLifecycleTransitionError,
    InvalidProjectError,
    MissingRequiredProfileSelectionError,
    NoPrimaryRepositoryError,
    ProfileNotFoundError,
    ProjectHasActiveExecutionsError,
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


def test_closed_association_cannot_be_reopened_or_reparented(
    session: Session, service: ProjectRegistrationService
) -> None:
    project = service.register(register_command())
    association = service.require_primary_association(project.id)
    service.close_association(CloseAssociationCommand(actor=actor(), association_id=association.id))

    with pytest.raises(DBAPIError):
        session.execute(
            update(ProjectRepositoryAssociationModel)
            .where(ProjectRepositoryAssociationModel.id == association.id)
            .values(status="active", ended_at=None)
        )
    session.rollback()

    with pytest.raises(DBAPIError):
        session.execute(
            update(ProjectRepositoryAssociationModel)
            .where(ProjectRepositoryAssociationModel.id == association.id)
            .values(project_id=new_uuid7())
        )
    session.rollback()


def test_database_rejects_two_active_owners(
    session: Session, store: SqlAlchemyProjectStore, service: ProjectRegistrationService
) -> None:
    first = service.register(register_command("acme", external_id="1"))
    second = service.register(register_command("other", external_id="2"))
    repository_id = service.require_primary_association(first.id).repository_id

    with pytest.raises(IntegrityError):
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
    with pytest.raises(IntegrityError):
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
    assert service.get_project(removed.id).lifecycle is ProjectLifecycle.REMOVED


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

    assert service.get_project(project.id).id == project.id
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
