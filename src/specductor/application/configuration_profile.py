"""Configuration profile registry application service.

The registry publishes immutable profile versions and resolves pinned selections
fail-closed. Deprecated versions remain resolvable for existing configuration and
history, but can be blocked for new selections.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import UTC, datetime

from specductor.application.ports import ProfileStore
from specductor.domain.configuration_profile import (
    AvailabilityStatus,
    ConfigurationProfile,
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    InvalidProfileError,
    ProfileDeprecatedError,
    ProfileIncompatibleError,
    ProfileNotFoundError,
    ProfileVersionAlreadyPublishedError,
)


class ProfileRegistry:
    """Shared, provider-neutral registry of typed, immutable profile versions."""

    def __init__(self, store: ProfileStore) -> None:
        self._store = store

    def publish(self, profile: ConfigurationProfile) -> ConfigurationProfile:
        """Publish a new immutable profile version."""
        if profile.availability is not AvailabilityStatus.AVAILABLE or profile.deprecated_at:
            raise InvalidProfileError("a newly published profile must be available")
        existing = self._store.get(profile.profile_type, profile.profile_id, profile.version)
        if existing is not None:
            raise ProfileVersionAlreadyPublishedError(
                profile.profile_type, profile.profile_id, profile.version
            )
        self._store.add(profile)
        return profile

    def get(
        self, profile_type: ProfileType, profile_id: str, version: int
    ) -> ConfigurationProfile | None:
        """Return an exact published profile version."""
        return self._store.get(profile_type, profile_id, version)

    def list(self, profile_type: ProfileType | None = None) -> Sequence[ConfigurationProfile]:
        """Return published profile versions, optionally filtered by type."""
        return self._store.list(profile_type)

    def resolve(
        self,
        selection: ConfigurationProfileSelection,
        supported_capabilities: Iterable[str],
        *,
        allow_deprecated: bool = True,
    ) -> ConfigurationProfile:
        """Resolve a pinned selection, failing closed on any problem.

        Existing configuration and history resolve deprecated versions with
        ``allow_deprecated=True``. New selections pass ``allow_deprecated=False``.
        """
        profile = self._store.get(
            selection.profile_type, selection.profile_id, selection.version
        )
        if profile is None:
            raise ProfileNotFoundError(
                selection.profile_type, selection.profile_id, selection.version
            )
        if profile.availability is AvailabilityStatus.DEPRECATED and not allow_deprecated:
            raise ProfileDeprecatedError(
                selection.profile_type, selection.profile_id, selection.version
            )
        if not profile.compatibility.is_satisfied_by(supported_capabilities):
            raise ProfileIncompatibleError(
                selection.profile_type, selection.profile_id, selection.version
            )
        return profile

    def deprecate(self, selection: ConfigurationProfileSelection) -> ConfigurationProfile:
        """Mark a profile version deprecated without changing its definition."""
        profile = self._store.get(
            selection.profile_type, selection.profile_id, selection.version
        )
        if profile is None:
            raise ProfileNotFoundError(
                selection.profile_type, selection.profile_id, selection.version
            )
        if profile.availability is AvailabilityStatus.DEPRECATED:
            return profile
        deprecated_at = datetime.now(UTC)
        self._store.set_availability(
            selection.profile_type,
            selection.profile_id,
            selection.version,
            AvailabilityStatus.DEPRECATED,
            deprecated_at,
        )
        return replace(
            profile,
            availability=AvailabilityStatus.DEPRECATED,
            deprecated_at=deprecated_at,
        )
