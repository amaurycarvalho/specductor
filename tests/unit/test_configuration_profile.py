from dataclasses import replace

import pytest

from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.profile_bootstrap import (
    ensure_initial_profiles,
    initial_profiles,
)
from specductor.domain.configuration_profile import (
    PROFILE_SCHEMAS,
    AvailabilityStatus,
    ConfigurationProfile,
    ConfigurationProfileSelection,
    ProfileCompatibility,
    ProfileType,
    schema_for,
    validate_profile_definition,
)
from specductor.domain.errors import (
    InvalidProfileDefinitionError,
    InvalidProfileError,
    InvalidProfileSelectionError,
    ProfileDeprecatedError,
    ProfileIncompatibleError,
    ProfileNotFoundError,
    ProfileVersionAlreadyPublishedError,
    UnknownProfileTypeError,
)

DEFINITIONS: dict[ProfileType, dict[str, object]] = {
    ProfileType.SPECIFICATION_FRAMEWORK: {
        "framework": "spec-driven",
        "spec_root": "openspec",
        "contract_version": "1",
    },
    ProfileType.AGENT_ORCHESTRATOR_RUNTIME: {
        "runtime": "default-orchestrator",
        "protocol_version": "1",
        "endpoint_ref": "service://orchestrator",
    },
    ProfileType.EXECUTION_ENVIRONMENT: {
        "image": "specductor/execution-environment:sandbox",
        "mount_policy_ref": "policy://mounts/default",
        "egress_policy_ref": "policy://egress/deny-all",
        "cpu_limit": "2",
        "memory_limit": "4Gi",
    },
    ProfileType.AUTHORIZATION_POLICY: {
        "policy_ref": "policy://approval/standard",
        "approval_required": True,
        "capability_set_ref": "policy://capabilities/default",
    },
}


def definition(
    profile_type: ProfileType = ProfileType.SPECIFICATION_FRAMEWORK,
) -> dict[str, object]:
    return dict(DEFINITIONS[profile_type])


def profile(**overrides: object) -> ConfigurationProfile:
    values: dict[str, object] = {
        "profile_type": ProfileType.SPECIFICATION_FRAMEWORK,
        "profile_id": "spec-default",
        "version": 1,
        "definition": definition(),
    }
    values.update(overrides)
    return ConfigurationProfile(**values)  # type: ignore[arg-type]


class FakeProfileStore:
    def __init__(self) -> None:
        self.profiles: dict[tuple[ProfileType, str, int], ConfigurationProfile] = {}

    def add(self, item: ConfigurationProfile) -> None:
        key = (item.profile_type, item.profile_id, item.version)
        if key in self.profiles:
            raise ProfileVersionAlreadyPublishedError(*key)
        self.profiles[key] = item

    def get(
        self, profile_type: ProfileType, profile_id: str, version: int
    ) -> ConfigurationProfile | None:
        return self.profiles.get((profile_type, profile_id, version))

    def list(self, profile_type: ProfileType | None = None) -> list[ConfigurationProfile]:
        return [
            item
            for item in self.profiles.values()
            if profile_type is None or item.profile_type is profile_type
        ]

    def set_availability(
        self,
        profile_type: ProfileType,
        profile_id: str,
        version: int,
        availability: AvailabilityStatus,
        deprecated_at: object,
    ) -> None:
        item = self.get(profile_type, profile_id, version)
        if item is None:
            raise ProfileNotFoundError(profile_type, profile_id, version)
        self.profiles[(profile_type, profile_id, version)] = replace(
            item, availability=availability, deprecated_at=deprecated_at
        )


def selection(**overrides: object) -> ConfigurationProfileSelection:
    values: dict[str, object] = {
        "profile_type": ProfileType.SPECIFICATION_FRAMEWORK,
        "profile_id": "spec-default",
        "version": 1,
    }
    values.update(overrides)
    return ConfigurationProfileSelection(**values)  # type: ignore[arg-type]


def test_every_profile_type_has_a_category_schema() -> None:
    assert set(PROFILE_SCHEMAS) == set(ProfileType)
    for profile_type in ProfileType:
        assert schema_for(profile_type)


def test_unknown_profile_type_is_rejected() -> None:
    with pytest.raises(UnknownProfileTypeError):
        ProfileType.parse("hermes")
    with pytest.raises(UnknownProfileTypeError):
        profile(profile_type="bogus")


def test_valid_definition_for_each_category() -> None:
    for profile_type in ProfileType:
        ConfigurationProfile(
            profile_type=profile_type,
            profile_id=f"test-{profile_type.value.replace('_', '-')}",
            version=1,
            definition=definition(profile_type),
        )


def test_invalid_definition_reports_every_invalid_field() -> None:
    invalid = dict(definition())
    invalid.pop("framework")
    invalid["contract_version"] = 1
    invalid["spec_root"] = "  "
    invalid["extra"] = "nope"
    invalid["password"] = "hunter2"

    with pytest.raises(InvalidProfileDefinitionError) as excinfo:
        validate_profile_definition(ProfileType.SPECIFICATION_FRAMEWORK, invalid)

    fields = excinfo.value.field_errors
    assert set(fields) == {"framework", "contract_version", "spec_root", "extra", "password"}
    assert "secret" in fields["password"]


def test_secret_bearing_definition_is_rejected() -> None:
    with pytest.raises(InvalidProfileDefinitionError) as excinfo:
        validate_profile_definition(
            ProfileType.AUTHORIZATION_POLICY,
            {**definition(ProfileType.AUTHORIZATION_POLICY), "api_key": "abc"},
        )
    assert "api_key" in excinfo.value.field_errors


def test_invalid_definition_blocks_profile_creation() -> None:
    with pytest.raises(InvalidProfileDefinitionError):
        profile(definition={"framework": "spec-driven"})


def test_selection_requires_an_explicit_valid_version() -> None:
    for version in (0, -1, True, None):
        with pytest.raises(InvalidProfileSelectionError):
            selection(version=version)

    assert selection().version == 1
    assert profile().selection == selection()


def test_profile_id_must_be_kebab_case() -> None:
    with pytest.raises(InvalidProfileError):
        profile(profile_id="Not Valid")


def test_compatibility_is_satisfied_only_by_supported_context() -> None:
    compatibility = ProfileCompatibility(frozenset({"gpu", "network"}))

    assert compatibility.is_satisfied_by({"gpu", "network", "extra"}) is True
    assert compatibility.is_satisfied_by({"gpu"}) is False


def test_profiles_are_provider_neutral() -> None:
    for runtime in ("opencode", "another-runtime"):
        ConfigurationProfile(
            profile_type=ProfileType.AGENT_ORCHESTRATOR_RUNTIME,
            profile_id="runtime-default",
            version=1,
            definition={**DEFINITIONS[ProfileType.AGENT_ORCHESTRATOR_RUNTIME], "runtime": runtime},
        )
    assert "hermes" not in str(schema_for(ProfileType.AGENT_ORCHESTRATOR_RUNTIME)).lower()


def test_published_version_cannot_be_edited_in_place() -> None:
    registry = ProfileRegistry(FakeProfileStore())
    registry.publish(profile())

    with pytest.raises(ProfileVersionAlreadyPublishedError):
        registry.publish(profile(definition={**definition(), "framework": "changed"}))


def test_new_version_does_not_change_existing_meaning() -> None:
    registry = ProfileRegistry(FakeProfileStore())
    first = registry.publish(profile())
    registry.publish(profile(version=2, definition={**definition(), "framework": "changed"}))

    resolved = registry.resolve(first.selection, supported_capabilities=set())
    assert resolved.definition["framework"] == "spec-driven"


def test_resolution_fails_closed_when_missing() -> None:
    registry = ProfileRegistry(FakeProfileStore())
    with pytest.raises(ProfileNotFoundError):
        registry.resolve(selection(), supported_capabilities=set())


def test_resolution_fails_closed_when_incompatible() -> None:
    registry = ProfileRegistry(FakeProfileStore())
    registry.publish(profile(compatibility=ProfileCompatibility(frozenset({"gpu"}))))

    with pytest.raises(ProfileIncompatibleError):
        registry.resolve(selection(), supported_capabilities={"network"})


def test_deprecated_version_resolves_for_history_but_blocks_new_selections() -> None:
    registry = ProfileRegistry(FakeProfileStore())
    published = registry.publish(profile())
    registry.deprecate(published.selection)

    existing = registry.resolve(
        published.selection, supported_capabilities=set(), allow_deprecated=True
    )
    assert existing.availability is AvailabilityStatus.DEPRECATED
    assert existing.definition == published.definition

    with pytest.raises(ProfileDeprecatedError):
        registry.resolve(
            published.selection, supported_capabilities=set(), allow_deprecated=False
        )


def test_initial_profiles_cover_the_required_categories() -> None:
    registry = ProfileRegistry(FakeProfileStore())
    expected = initial_profiles()
    seeded = ensure_initial_profiles(registry)

    assert {item.profile_type for item in seeded} == set(ProfileType)
    for item in expected:
        resolved = registry.resolve(item.selection, supported_capabilities=set())
        assert resolved.profile_type is item.profile_type
        assert resolved.definition == item.definition


def test_two_consumers_resolve_the_same_definition() -> None:
    registry = ProfileRegistry(FakeProfileStore())
    published = registry.publish(profile())

    project_registration = registry.resolve(published.selection, supported_capabilities=set())
    control_plane = registry.resolve(published.selection, supported_capabilities=set())

    assert project_registration == control_plane
    assert project_registration.definition == published.definition
