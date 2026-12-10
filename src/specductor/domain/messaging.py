"""Transport-neutral platform message envelope.

The platform messaging contract is owned by the orchestration capability. This
module defines the actor-bearing part of that envelope: every attributable
operation carried across an asynchronous boundary travels with the originating
actor context so that a consumer can reuse it for authorization and attribution
instead of recomputing an origin from transport metadata.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.errors import InvalidActorContextError, InvalidEnvelopeError
from specductor.domain.ids import new_uuid7


def _isoformat(value: datetime) -> str:
    return value.isoformat()


def _parse_datetime(value: object) -> datetime:
    if not isinstance(value, str):
        raise InvalidEnvelopeError("occurred_at must be an ISO-8601 string")
    try:
        return datetime.fromisoformat(value)
    except ValueError as error:
        raise InvalidEnvelopeError("occurred_at must be an ISO-8601 string") from error


def _parse_uuid(value: object, field_name: str) -> UUID:
    if not isinstance(value, str):
        raise InvalidEnvelopeError(f"{field_name} must be a UUID string")
    try:
        return UUID(value)
    except ValueError as error:
        raise InvalidEnvelopeError(f"{field_name} must be a UUID string") from error


def _require_text(data: Mapping[str, object], name: str) -> str:
    if name not in data:
        raise InvalidEnvelopeError(f"missing required envelope field: {name}")
    value = data[name]
    if not isinstance(value, str) or not value.strip():
        raise InvalidEnvelopeError(f"{name} must be a non-empty string")
    return value


@dataclass(frozen=True, slots=True)
class OperationEnvelope:
    """An attributable operation carried across a platform message boundary."""

    message_type: str
    producer: str
    actor: ActorContext
    payload: Mapping[str, Any] = field(default_factory=dict)
    schema_version: int = 1
    message_id: UUID = field(default_factory=new_uuid7)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    correlation_id: UUID | None = None

    def __post_init__(self) -> None:
        if not self.message_type or not self.message_type.strip():
            raise InvalidEnvelopeError("message_type must be a non-empty string")
        if not self.producer or not self.producer.strip():
            raise InvalidEnvelopeError("producer must be a non-empty string")
        if not isinstance(self.actor, ActorContext):
            raise InvalidActorContextError(
                "an attributable operation requires an actor context"
            )
        if self.schema_version < 1:
            raise InvalidEnvelopeError("schema_version must be at least 1")
        if not isinstance(self.payload, Mapping):
            raise InvalidEnvelopeError("payload must be a mapping")

    def to_mapping(self) -> dict[str, object]:
        """Serialize the envelope for transport; the actor context is included."""
        mapping: dict[str, object] = {
            "message_id": str(self.message_id),
            "message_type": self.message_type,
            "schema_version": self.schema_version,
            "occurred_at": _isoformat(self.occurred_at),
            "producer": self.producer,
            "actor": self.actor.to_mapping(),
            "payload": dict(self.payload),
        }
        if self.correlation_id is not None:
            mapping["correlation_id"] = str(self.correlation_id)
        return mapping

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> OperationEnvelope:
        """Reconstruct an envelope received by a consumer.

        Reconstruction validates structure only; it is not authentication.
        """
        actor_data = data.get("actor")
        if actor_data is None:
            raise InvalidActorContextError(
                "an attributable operation requires an actor context"
            )
        if not isinstance(actor_data, Mapping):
            raise InvalidActorContextError("actor context must be a mapping")
        actor = ActorContext.from_mapping(actor_data)

        payload = data.get("payload", {})
        if not isinstance(payload, Mapping):
            raise InvalidEnvelopeError("payload must be a mapping")

        schema_version = data.get("schema_version", 1)
        if not isinstance(schema_version, int):
            raise InvalidEnvelopeError("schema_version must be an integer")

        correlation_id = data.get("correlation_id")
        parsed_correlation = (
            None if correlation_id is None else _parse_uuid(correlation_id, "correlation_id")
        )

        return cls(
            message_type=_require_text(data, "message_type"),
            producer=_require_text(data, "producer"),
            actor=actor,
            payload=payload,
            schema_version=schema_version,
            message_id=_parse_uuid(data.get("message_id"), "message_id")
            if "message_id" in data
            else new_uuid7(),
            occurred_at=_parse_datetime(data["occurred_at"])
            if "occurred_at" in data
            else datetime.now(UTC),
            correlation_id=parsed_correlation,
        )
