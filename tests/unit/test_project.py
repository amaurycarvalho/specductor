from datetime import UTC, datetime, timedelta

import pytest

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
from specductor.domain.project import (
    AssociationStatus,
    ExecutionRelationshipReference,
    Project,
    ProjectLifecycle,
    ProjectRepositoryAssociation,
    ProjectSlug,
    Repository,
)


def selection(profile_type: ProfileType, version: int = 1) -> ConfigurationProfileSelection:
    return ConfigurationProfileSelection(
        profile_type=profile_type,
        profile_id=f"{profile_type.value.replace('_', '-')}-default",
        version=version,
    )


def selections() -> tuple[ConfigurationProfileSelection, ...]:
    return tuple(selection(profile_type) for profile_type in ProfileType)


def project(**overrides: object) -> Project:
    values: dict[str, object] = {
        "slug": ProjectSlug("acme"),
        "display_name": "Acme",
        "profile_selections": selections(),
    }
    values.update(overrides)
    return Project(**values)  # type: ignore[arg-type]


def association(**overrides: object) -> ProjectRepositoryAssociation:
    values: dict[str, object] = {
        "project_id": new_uuid7(),
        "repository_id": new_uuid7(),
        "began_at": datetime.now(UTC),
    }
    values.update(overrides)
    return ProjectRepositoryAssociation(**values)  # type: ignore[arg-type]


def test_project_requires_all_four_profile_selections() -> None:
    with pytest.raises(MissingRequiredProfileSelectionError):
        project(profile_selections=selections()[:3])


def test_project_rejects_duplicate_profile_selection() -> None:
    duplicated = (selection(ProfileType.SPECIFICATION_FRAMEWORK), *selections())
    with pytest.raises(InvalidProfileSelectionError):
        project(profile_selections=duplicated)


def test_project_rejects_blank_display_name() -> None:
    with pytest.raises(InvalidProjectError):
        project(display_name="  ")


def test_project_rejects_alias_equal_to_current_slug() -> None:
    with pytest.raises(InvalidProjectError):
        project(aliases=(ProjectSlug("acme"),))


def test_change_slug_retains_old_slug_as_alias() -> None:
    original = project()

    renamed = original.change_slug(ProjectSlug("acme-portal"))

    assert renamed.slug == ProjectSlug("acme-portal")
    assert renamed.aliases == (ProjectSlug("acme"),)
    assert original.slug == ProjectSlug("acme")


def test_change_slug_rejects_reusing_a_retained_alias() -> None:
    original = project(aliases=(ProjectSlug("acme-old"),))
    with pytest.raises(InvalidProjectError):
        original.change_slug(ProjectSlug("acme-old"))


def test_repository_identity_is_project_independent() -> None:
    repository = Repository(provider="github", external_id="1", locator="acme/portal")
    assert repository.default_branch == "main"
    assert repository.metadata == {}


def test_repository_locator_can_change_without_new_identity() -> None:
    repository = Repository(provider="github", external_id="1", locator="acme/portal")
    renamed = repository.with_locator("acme/portal-renamed")
    assert renamed.id == repository.id
    assert renamed.locator == "acme/portal-renamed"


def test_repository_rejects_empty_fields() -> None:
    with pytest.raises(InvalidRepositoryError):
        Repository(provider="", external_id="1", locator="acme/portal")
    with pytest.raises(InvalidRepositoryError):
        Repository(provider="github", external_id="1", locator=" ")


def test_active_association_requires_no_end_time() -> None:
    with pytest.raises(InvalidAssociationError):
        association(ended_at=datetime.now(UTC))


def test_closed_association_requires_end_time() -> None:
    with pytest.raises(InvalidAssociationError):
        association(status=AssociationStatus.CLOSED)


def test_closing_association_clears_primary_and_is_terminal() -> None:
    active = association(is_primary=True)

    closed = active.close(datetime.now(UTC))

    assert closed.status is AssociationStatus.CLOSED
    assert closed.is_primary is False
    assert closed.ended_at is not None
    with pytest.raises(InvalidAssociationError):
        closed.close(datetime.now(UTC))


def test_lifecycle_transitions_are_guarded() -> None:
    active = project()
    suspended = active.transition_to(ProjectLifecycle.SUSPENDED)
    archived = suspended.transition_to(ProjectLifecycle.ARCHIVED)

    assert suspended.lifecycle is ProjectLifecycle.SUSPENDED
    assert archived.transition_to(ProjectLifecycle.ACTIVE).lifecycle is ProjectLifecycle.ACTIVE

    with pytest.raises(InvalidLifecycleTransitionError):
        archived.transition_to(ProjectLifecycle.SUSPENDED)


def test_removed_is_terminal() -> None:
    removed = project(lifecycle=ProjectLifecycle.REMOVED)
    assert removed.is_removed is True
    with pytest.raises(InvalidLifecycleTransitionError):
        removed.transition_to(ProjectLifecycle.ACTIVE)


def test_only_active_projects_accept_new_executions() -> None:
    assert project().accepts_new_executions is True
    assert project(lifecycle=ProjectLifecycle.SUSPENDED).accepts_new_executions is False
    assert project(lifecycle=ProjectLifecycle.ARCHIVED).accepts_new_executions is False
    assert project(lifecycle=ProjectLifecycle.REMOVED).accepts_new_executions is False


def test_execution_relationship_reference_validates_identifiers() -> None:
    reference = ExecutionRelationshipReference(
        project_id=new_uuid7(),
        repository_id=new_uuid7(),
        association_id=new_uuid7(),
    )
    assert isinstance(reference.project_id, type(new_uuid7()))

    with pytest.raises(InvalidProjectError):
        ExecutionRelationshipReference(
            project_id="not-a-uuid",  # type: ignore[arg-type]
            repository_id=new_uuid7(),
            association_id=new_uuid7(),
        )


def test_association_older_than_now_orders_deterministically() -> None:
    now = datetime.now(UTC)
    earlier = association(began_at=now - timedelta(minutes=1))
    later = association(began_at=now)
    assert min([later, earlier], key=lambda item: item.began_at) is earlier


def test_slug_rejects_invalid_format() -> None:
    with pytest.raises(InvalidProjectSlugError):
        ProjectSlug("Not Valid")


def test_archived_project_rejects_identity_and_configuration_mutations() -> None:
    archived = project(lifecycle=ProjectLifecycle.ARCHIVED)

    with pytest.raises(ArchivedProjectReadOnlyError):
        archived.change_slug(ProjectSlug("acme-portal"))
    with pytest.raises(ArchivedProjectReadOnlyError):
        archived.change_display_name("Acme Portal")
    with pytest.raises(ArchivedProjectReadOnlyError):
        archived.change_profile_selections(selections())


def test_suspended_project_is_not_read_only() -> None:
    suspended = project(lifecycle=ProjectLifecycle.SUSPENDED)

    renamed = suspended.change_slug(ProjectSlug("acme-portal"))
    renamed = renamed.change_display_name("Acme Portal")
    renamed = renamed.change_profile_selections(selections())

    assert renamed.slug == ProjectSlug("acme-portal")
    assert renamed.display_name == "Acme Portal"


def test_ordinary_lookup_visibility_excludes_archived_and_removed() -> None:
    assert project().is_visible_to_ordinary_lookup is True
    assert project(lifecycle=ProjectLifecycle.SUSPENDED).is_visible_to_ordinary_lookup is True
    assert project(lifecycle=ProjectLifecycle.ARCHIVED).is_visible_to_ordinary_lookup is False
    assert project(lifecycle=ProjectLifecycle.REMOVED).is_visible_to_ordinary_lookup is False
