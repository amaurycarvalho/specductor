"""SQLAlchemy implementation of the configuration profile store."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from specductor.domain.configuration_profile import (
    AvailabilityStatus,
    ConfigurationProfile,
    ProfileCompatibility,
    ProfileType,
)
from specductor.domain.errors import (
    InvalidProfileError,
    ProfileNotFoundError,
    ProfileVersionAlreadyPublishedError,
)
from specductor.infrastructure.models import ConfigurationProfileModel

_PRIMARY_KEY_CONSTRAINT = "configuration_profiles_pkey"


class SqlAlchemyProfileStore:
    """Persist immutable profile versions through a synchronous SQLAlchemy session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, profile: ConfigurationProfile) -> None:
        self._session.add(_to_model(profile))
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            if _constraint_name(exc) == _PRIMARY_KEY_CONSTRAINT:
                raise ProfileVersionAlreadyPublishedError(
                    profile.profile_type, profile.profile_id, profile.version
                ) from exc
            raise

    def get(
        self, profile_type: ProfileType, profile_id: str, version: int
    ) -> ConfigurationProfile | None:
        model = self._session.get(
            ConfigurationProfileModel, (profile_type.value, profile_id, version)
        )
        return None if model is None else _to_domain(model)

    def list(self, profile_type: ProfileType | None = None) -> Sequence[ConfigurationProfile]:
        statement = select(ConfigurationProfileModel)
        if profile_type is not None:
            statement = statement.where(
                ConfigurationProfileModel.profile_type == profile_type.value
            )
        statement = statement.order_by(
            ConfigurationProfileModel.profile_type,
            ConfigurationProfileModel.profile_id,
            ConfigurationProfileModel.version,
        )
        return [_to_domain(model) for model in self._session.scalars(statement)]

    def set_availability(
        self,
        profile_type: ProfileType,
        profile_id: str,
        version: int,
        availability: AvailabilityStatus,
        deprecated_at: datetime | None,
    ) -> None:
        model = self._session.get(
            ConfigurationProfileModel, (profile_type.value, profile_id, version)
        )
        if model is None:
            raise ProfileNotFoundError(profile_type, profile_id, version)
        model.availability_status = availability.value
        model.deprecated_at = deprecated_at
        self._session.commit()


def _to_model(profile: ConfigurationProfile) -> ConfigurationProfileModel:
    return ConfigurationProfileModel(
        profile_type=profile.profile_type.value,
        profile_id=profile.profile_id,
        version=profile.version,
        definition=dict(profile.definition),
        compatibility={
            "required_capabilities": sorted(profile.compatibility.required_capabilities)
        },
        availability_status=profile.availability.value,
        published_at=profile.published_at,
        deprecated_at=profile.deprecated_at,
    )


def _to_domain(model: ConfigurationProfileModel) -> ConfigurationProfile:
    return ConfigurationProfile(
        profile_type=ProfileType(model.profile_type),
        profile_id=model.profile_id,
        version=model.version,
        definition=model.definition,
        compatibility=_compatibility_from_model(model),
        availability=AvailabilityStatus(model.availability_status),
        published_at=model.published_at,
        deprecated_at=model.deprecated_at,
    )


def _compatibility_from_model(model: ConfigurationProfileModel) -> ProfileCompatibility:
    raw = model.compatibility or {}
    if not isinstance(raw, dict):
        raise InvalidProfileError("stored compatibility metadata is malformed")
    required = raw.get("required_capabilities", [])
    if not isinstance(required, list) or any(not isinstance(item, str) for item in required):
        raise InvalidProfileError("stored compatibility metadata is malformed")
    return ProfileCompatibility(frozenset(required))


def _constraint_name(exc: IntegrityError) -> str | None:
    diagnostic = getattr(exc.orig, "diag", None)
    name = getattr(diagnostic, "constraint_name", None)
    return name if isinstance(name, str) else None
