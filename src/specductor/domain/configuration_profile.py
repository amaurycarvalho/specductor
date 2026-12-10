"""Configuration profile registry domain.

Defines typed, immutable, versioned configuration profiles, their per-category
schemas, declared compatibility, availability, and the pinned selection
references that projects share.

Profiles are provider-neutral, contain only schema-validated typed content, and
never store secret values. A profile may hold a non-secret reference that is
resolved elsewhere.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from specductor.domain.errors import (
    InvalidProfileDefinitionError,
    InvalidProfileError,
    InvalidProfileSelectionError,
    UnknownProfileTypeError,
)

_PROFILE_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_PROFILE_ID_MAX_LENGTH = 63

_SENSITIVE_KEY = re.compile(
    r"(password|passwd|secret|token|credential|api[_-]?key|private[_-]?key"
    r"|access[_-]?key|client[_-]?secret|bearer)",
    re.IGNORECASE,
)


class ProfileType(StrEnum):
    """The supported configuration profile categories."""

    SPECIFICATION_FRAMEWORK = "specification_framework"
    AGENT_ORCHESTRATOR_RUNTIME = "agent_orchestrator_runtime"
    EXECUTION_ENVIRONMENT = "execution_environment"
    AUTHORIZATION_POLICY = "authorization_policy"

    @classmethod
    def parse(cls, value: object) -> ProfileType:
        """Return the profile type for a raw value, rejecting unknown values."""
        if isinstance(value, ProfileType):
            return value
        if not isinstance(value, str):
            raise UnknownProfileTypeError(value)
        try:
            return cls(value)
        except ValueError as error:
            raise UnknownProfileTypeError(value) from error


class AvailabilityStatus(StrEnum):
    """Whether a profile version is available or deprecated."""

    AVAILABLE = "available"
    DEPRECATED = "deprecated"


PROFILE_SCHEMAS: dict[ProfileType, dict[str, type]] = {
    ProfileType.SPECIFICATION_FRAMEWORK: {
        "framework": str,
        "spec_root": str,
        "contract_version": str,
    },
    ProfileType.AGENT_ORCHESTRATOR_RUNTIME: {
        "runtime": str,
        "protocol_version": str,
        "endpoint_ref": str,
    },
    ProfileType.EXECUTION_ENVIRONMENT: {
        "image": str,
        "mount_policy_ref": str,
        "egress_policy_ref": str,
        "cpu_limit": str,
        "memory_limit": str,
    },
    ProfileType.AUTHORIZATION_POLICY: {
        "policy_ref": str,
        "approval_required": bool,
        "capability_set_ref": str,
    },
}


def schema_for(profile_type: ProfileType) -> dict[str, type]:
    """Return the category schema for a profile type."""
    return dict(PROFILE_SCHEMAS[profile_type])


def validate_profile_definition(
    profile_type: ProfileType, definition: Mapping[str, object]
) -> None:
    """Validate a definition against its category schema.

    Rejects missing, unknown, wrong-typed, untyped, and secret-bearing fields and
    reports every invalid field.
    """
    schema = PROFILE_SCHEMAS[profile_type]
    errors: dict[str, str] = {}
    if not isinstance(definition, Mapping):
        raise InvalidProfileDefinitionError({"definition": "must be a mapping"})

    for key in schema:
        if key not in definition:
            errors[key] = "required field is missing"

    for key, value in definition.items():
        if not isinstance(key, str):
            errors[str(key)] = "field name must be a string"
            continue
        if _SENSITIVE_KEY.search(key):
            errors[key] = "secret values are not allowed; use a non-secret reference"
            continue
        expected = schema.get(key)
        if expected is None:
            errors[key] = "unknown field"
            continue
        if isinstance(value, expected):
            if expected is str and isinstance(value, str) and not value.strip():
                errors[key] = "must not be empty"
        else:
            errors[key] = f"must be of type {expected.__name__}"

    if errors:
        raise InvalidProfileDefinitionError(errors)


def _require_profile_id(value: object) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= _PROFILE_ID_MAX_LENGTH
        or not _PROFILE_ID_PATTERN.fullmatch(value)
    ):
        raise InvalidProfileError(
            f"profile_id must be kebab-case and at most {_PROFILE_ID_MAX_LENGTH} characters"
        )
    return value


def _require_version(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise InvalidProfileError("version must be a positive integer")
    return value


@dataclass(frozen=True, slots=True)
class ProfileCompatibility:
    """Compatibility capabilities a profile declares as required."""

    required_capabilities: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not isinstance(self.required_capabilities, frozenset):
            object.__setattr__(
                self, "required_capabilities", frozenset(self.required_capabilities)
            )
        for capability in self.required_capabilities:
            if not isinstance(capability, str) or not capability.strip():
                raise InvalidProfileError("compatibility capabilities must be non-empty strings")

    def is_satisfied_by(self, supported: Iterable[str]) -> bool:
        """Return whether the requesting context supports every required capability."""
        return self.required_capabilities <= frozenset(supported)


@dataclass(frozen=True, slots=True)
class ConfigurationProfileSelection:
    """A pinned reference to one exact profile version."""

    profile_type: ProfileType
    profile_id: str
    version: int

    def __post_init__(self) -> None:
        parsed_type = ProfileType.parse(self.profile_type)
        if parsed_type is not self.profile_type:
            object.__setattr__(self, "profile_type", parsed_type)
        try:
            _require_profile_id(self.profile_id)
            _require_version(self.version)
        except InvalidProfileError as error:
            raise InvalidProfileSelectionError(str(error)) from error


@dataclass(frozen=True, slots=True)
class ConfigurationProfile:
    """A typed, immutable, versioned configuration profile definition."""

    profile_type: ProfileType
    profile_id: str
    version: int
    definition: Mapping[str, object]
    compatibility: ProfileCompatibility = field(default_factory=ProfileCompatibility)
    availability: AvailabilityStatus = AvailabilityStatus.AVAILABLE
    published_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    deprecated_at: datetime | None = None

    def __post_init__(self) -> None:
        parsed_type = ProfileType.parse(self.profile_type)
        if parsed_type is not self.profile_type:
            object.__setattr__(self, "profile_type", parsed_type)
        _require_profile_id(self.profile_id)
        _require_version(self.version)
        validate_profile_definition(parsed_type, self.definition)
        object.__setattr__(self, "definition", dict(self.definition))

        if not isinstance(self.compatibility, ProfileCompatibility):
            raise InvalidProfileError("compatibility must be a ProfileCompatibility")
        if not isinstance(self.availability, AvailabilityStatus):
            raise InvalidProfileError("availability must be an AvailabilityStatus")
        if not isinstance(self.published_at, datetime) or self.published_at.tzinfo is None:
            raise InvalidProfileError("published_at must be a timezone-aware datetime")
        if self.availability is AvailabilityStatus.DEPRECATED:
            if self.deprecated_at is None:
                raise InvalidProfileError("a deprecated profile requires deprecated_at")
        elif self.deprecated_at is not None:
            raise InvalidProfileError("only a deprecated profile may set deprecated_at")

    @property
    def selection(self) -> ConfigurationProfileSelection:
        """Return the pinned selection reference for this profile version."""
        return ConfigurationProfileSelection(
            profile_type=self.profile_type,
            profile_id=self.profile_id,
            version=self.version,
        )
