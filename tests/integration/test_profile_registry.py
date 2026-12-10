from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.profile_bootstrap import ensure_initial_profiles, initial_profiles
from specductor.domain.configuration_profile import (
    AvailabilityStatus,
    ConfigurationProfile,
    ConfigurationProfileSelection,
    ProfileCompatibility,
    ProfileType,
)
from specductor.domain.errors import (
    ProfileDeprecatedError,
    ProfileIncompatibleError,
    ProfileNotFoundError,
    ProfileVersionAlreadyPublishedError,
)
from specductor.infrastructure.models import ConfigurationProfileModel
from specductor.infrastructure.profile_repository import SqlAlchemyProfileStore


def definition(framework: str = "spec-driven") -> dict[str, object]:
    return {
        "framework": framework,
        "spec_root": "openspec",
        "contract_version": "1",
    }


def profile(**overrides: object) -> ConfigurationProfile:
    values: dict[str, object] = {
        "profile_type": ProfileType.SPECIFICATION_FRAMEWORK,
        "profile_id": "spec-default",
        "version": 1,
        "definition": definition(),
    }
    values.update(overrides)
    return ConfigurationProfile(**values)  # type: ignore[arg-type]


def selection(**overrides: object) -> ConfigurationProfileSelection:
    values: dict[str, object] = {
        "profile_type": ProfileType.SPECIFICATION_FRAMEWORK,
        "profile_id": "spec-default",
        "version": 1,
    }
    values.update(overrides)
    return ConfigurationProfileSelection(**values)  # type: ignore[arg-type]


@pytest.fixture()
def store(session: Session) -> SqlAlchemyProfileStore:
    return SqlAlchemyProfileStore(session)


@pytest.fixture()
def registry(store: SqlAlchemyProfileStore) -> ProfileRegistry:
    return ProfileRegistry(store)


def test_publishes_and_resolves_a_profile(
    store: SqlAlchemyProfileStore, registry: ProfileRegistry
) -> None:
    published = registry.publish(
        profile(
            compatibility=ProfileCompatibility(frozenset({"network"})),
            published_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )

    resolved = registry.resolve(published.selection, supported_capabilities={"network"})

    assert resolved.definition == published.definition
    assert resolved.compatibility.required_capabilities == frozenset({"network"})
    assert resolved.availability is AvailabilityStatus.AVAILABLE
    assert store.get(ProfileType.SPECIFICATION_FRAMEWORK, "spec-default", 1) == published


def test_rejects_duplicate_published_version(registry: ProfileRegistry) -> None:
    registry.publish(profile())

    with pytest.raises(ProfileVersionAlreadyPublishedError):
        registry.publish(profile(definition=definition("changed")))


def test_database_rejects_definition_edit_but_allows_deprecation(
    session: Session, registry: ProfileRegistry
) -> None:
    published = registry.publish(profile())

    with pytest.raises(DBAPIError):
        session.execute(
            update(ConfigurationProfileModel).values(definition={"framework": "changed"})
        )
    session.rollback()

    deprecated = registry.deprecate(published.selection)

    assert deprecated.availability is AvailabilityStatus.DEPRECATED
    reloaded = registry.get(published.profile_type, published.profile_id, published.version)
    assert reloaded is not None
    assert reloaded.definition == published.definition
    assert reloaded.availability is AvailabilityStatus.DEPRECATED


def test_database_rejects_delete(
    session: Session, registry: ProfileRegistry
) -> None:
    published = registry.publish(profile())

    with pytest.raises(DBAPIError):
        session.execute(delete(ConfigurationProfileModel))
    session.rollback()

    assert registry.get(published.profile_type, published.profile_id, published.version)


def test_new_version_does_not_change_existing_meaning(registry: ProfileRegistry) -> None:
    first = registry.publish(profile(version=1))
    second = registry.publish(profile(version=2, definition=definition("changed")))

    resolved_first = registry.resolve(first.selection, supported_capabilities=set())
    resolved_second = registry.resolve(second.selection, supported_capabilities=set())

    assert resolved_first.definition["framework"] == "spec-driven"
    assert resolved_second.definition["framework"] == "changed"


def test_deprecated_version_still_resolves_for_history(registry: ProfileRegistry) -> None:
    first = registry.publish(profile(version=1))
    second = registry.publish(profile(version=2, definition=definition("changed")))
    registry.deprecate(first.selection)

    historical = registry.resolve(first.selection, supported_capabilities=set())

    assert historical.version == 1
    assert historical.availability is AvailabilityStatus.DEPRECATED
    with pytest.raises(ProfileDeprecatedError):
        registry.resolve(
            first.selection, supported_capabilities=set(), allow_deprecated=False
        )
    assert registry.resolve(second.selection, supported_capabilities=set(), allow_deprecated=False)


def test_resolution_fails_closed(registry: ProfileRegistry) -> None:
    with pytest.raises(ProfileNotFoundError):
        registry.resolve(selection(), supported_capabilities=set())

    registry.publish(profile(compatibility=ProfileCompatibility(frozenset({"gpu"}))))

    with pytest.raises(ProfileIncompatibleError):
        registry.resolve(selection(), supported_capabilities={"network"})


def test_initial_profiles_resolve_every_required_category(
    registry: ProfileRegistry,
) -> None:
    seeded = ensure_initial_profiles(registry)

    assert {item.profile_type for item in seeded} == set(ProfileType)
    for item in initial_profiles():
        resolved = registry.resolve(item.selection, supported_capabilities=set())
        assert resolved.profile_type is item.profile_type
        assert resolved.version == 1

    ensure_initial_profiles(registry)


def test_two_consumers_share_the_same_definitions(registry: ProfileRegistry) -> None:
    published = registry.publish(profile())

    project_registration = registry.resolve(published.selection, supported_capabilities=set())
    control_plane = registry.resolve(published.selection, supported_capabilities=set())

    assert project_registration == control_plane == published


def test_store_exposes_no_definition_edit_path(store: SqlAlchemyProfileStore) -> None:
    assert not hasattr(store, "update")
    assert hasattr(store, "set_availability")
