"""Transport-neutral platform messaging contract.

The platform messaging contract is owned by the orchestration capability. It is
independent of RabbitMQ and carries identifiers and references rather than
duplicating authoritative records. Every attributable operation carries the
shared ``ActorContext`` value object; receiving it does not authenticate the
actor or grant authorization.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.errors import InvalidActorContextError, InvalidEnvelopeError
from specductor.domain.ids import new_uuid7
from specductor.domain.redaction import contains_sensitive_key, redact_value

SUPPORTED_SCHEMA_MAJOR = 1

_RUNTIME_EVENT_FIELDS = frozenset(
    {
        "attempt",
        "sequence",
        "reason",
        "result",
        "evidence",
        "runtime_reference",
        "source",
        "timeout_id",
        "cancellation_id",
        "status",
        "observed_at",
        "deadline_at",
    }
)
_EVIDENCE_FIELDS = frozenset(
    {
        "kind",
        "reference",
        "operation",
        "description",
        "execution_id",
        "attempt",
        "correlation_id",
        "runtime_report_id",
    }
)
_MINIMIZED_EVIDENCE_FIELDS = frozenset({"kind", "reference", "operation", "description"})
_MINIMIZED_EVENT_FIELDS = _RUNTIME_EVENT_FIELDS
_MESSAGE_FIELDS: Mapping[str, frozenset[str]] = {
    "execution.requested": frozenset(
        {
            "execution_id",
            "project_id",
            "repository_id",
            "association_id",
            "workspace_reference",
            "requested_operation",
            "objective",
            "specification_reference",
            "authorized_capabilities",
            "timeout_seconds",
            "approval_requirements",
            "correlation_id",
            "tracing_id",
            "attempt",
            "expected_response_seconds",
            "schema_version",
        }
    ),
    "execution.cancellation.requested": frozenset({"attempt", "reason", "cancellation_id"}),
    "execution.timeout.requested": frozenset({"attempt", "reason", "timeout_id"}),
    "workspace.cleanup.requested": frozenset({"workspace_reference"}),
    "approval.resolved": frozenset({"approval_id", "decision"}),
    "audit.event": frozenset(
        {
            "entity_type",
            "entity_id",
            "action",
            "outcome",
            "phase",
            "occurred_at",
            "metadata",
        }
    ),
}


class MessageKind(StrEnum):
    """The platform-level kind of a message."""

    COMMAND = "command"
    EVENT = "event"
    RESPONSE = "response"


def schema_major(schema_version: int) -> int:
    """Return the major schema version for a platform schema version."""
    return schema_version // 1000 if schema_version >= 1000 else schema_version


def is_supported_schema(schema_version: int) -> bool:
    """Return whether the message major schema version is supported."""
    return schema_major(schema_version) == SUPPORTED_SCHEMA_MAJOR


def contains_sensitive_data(value: object) -> bool:
    """Return whether a payload contains a known sensitive field name."""
    return contains_sensitive_key(value)


def permitted_payload(message_type: str, payload: Mapping[str, Any]) -> dict[str, object]:
    """Return payload fields permitted for the message type with redacted values."""
    allowed = _allowed_fields(message_type)
    sanitized: dict[str, object] = {}
    for key, value in payload.items():
        if key not in allowed:
            continue
        if key == "evidence":
            sanitized[key] = _sanitize_evidence(value)
        else:
            sanitized[key] = redact_value(value)
    return sanitized


def minimize_event_payload(payload: Mapping[str, object]) -> dict[str, object]:
    """Return only the event payload data needed for execution diagnostics."""
    minimized: dict[str, object] = {}
    for key, value in payload.items():
        if key not in _MINIMIZED_EVENT_FIELDS:
            continue
        if key == "evidence":
            minimized[key] = _minimize_evidence(value)
        else:
            minimized[key] = redact_value(value)
    return minimized


def _allowed_fields(message_type: str) -> frozenset[str]:
    if message_type in _MESSAGE_FIELDS:
        return _MESSAGE_FIELDS[message_type]
    if message_type.startswith(("execution.", "session.", "connection.", "message.", "stream.")):
        return _RUNTIME_EVENT_FIELDS
    if message_type.startswith("approval."):
        return _MESSAGE_FIELDS["approval.resolved"]
    if message_type.startswith("workspace.cleanup."):
        return _MESSAGE_FIELDS["workspace.cleanup.requested"]
    return frozenset()


def _sanitize_evidence(value: object) -> object:
    if not isinstance(value, (list, tuple)):
        return redact_value(value)
    sanitized: list[object] = []
    for item in value:
        if not isinstance(item, Mapping):
            sanitized.append(redact_value(item))
            continue
        sanitized.append(
            {
                key: redact_value(item_value)
                for key, item_value in item.items()
                if key in _EVIDENCE_FIELDS
            }
        )
    return sanitized


def _minimize_evidence(value: object) -> object:
    if not isinstance(value, (list, tuple)):
        return redact_value(value)
    minimized: list[object] = []
    for item in value:
        if not isinstance(item, Mapping):
            continue
        minimized.append(
            {
                key: redact_value(item_value)
                for key, item_value in item.items()
                if key in _MINIMIZED_EVIDENCE_FIELDS
            }
        )
    return minimized


def _isoformat(value: datetime) -> str:
    return value.isoformat()


def _parse_datetime(value: object, name: str) -> datetime:
    if not isinstance(value, str):
        raise InvalidEnvelopeError(f"{name} must be an ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise InvalidEnvelopeError(f"{name} must be an ISO-8601 string") from error
    if parsed.tzinfo is None:
        raise InvalidEnvelopeError(f"{name} must be timezone-aware")
    return parsed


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


def _optional_uuid(data: Mapping[str, object], name: str) -> UUID | None:
    value = data.get(name)
    return None if value is None else _parse_uuid(value, name)


@dataclass(frozen=True, slots=True)
class OperationEnvelope:
    """The standard platform message envelope."""

    message_id: UUID
    message_type: str
    schema_version: int
    occurred_at: datetime
    producer: str
    payload: Mapping[str, Any]
    actor_context: ActorContext | None = None
    kind: MessageKind = MessageKind.EVENT
    published_at: datetime | None = None
    correlation_id: UUID | None = None
    causation_id: UUID | None = None
    execution_id: UUID | None = None
    project_id: UUID | None = None
    repository_id: UUID | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.message_id, UUID):
            raise InvalidEnvelopeError("message_id must be a UUID")
        if not isinstance(self.message_type, str) or not self.message_type.strip():
            raise InvalidEnvelopeError("message_type must be a non-empty string")
        if not isinstance(self.schema_version, int) or self.schema_version < 1:
            raise InvalidEnvelopeError("schema_version must be at least 1")
        if not isinstance(self.occurred_at, datetime) or self.occurred_at.tzinfo is None:
            raise InvalidEnvelopeError("occurred_at must be a timezone-aware datetime")
        if not isinstance(self.producer, str) or not self.producer.strip():
            raise InvalidEnvelopeError("producer must be a non-empty string")
        if not isinstance(self.payload, Mapping):
            raise InvalidEnvelopeError("payload must be a mapping")
        if self.actor_context is not None and not isinstance(self.actor_context, ActorContext):
            raise InvalidActorContextError("actor_context must be an ActorContext")
        if not isinstance(self.kind, MessageKind):
            raise InvalidEnvelopeError("kind must be a MessageKind")
        if self.published_at is not None and self.published_at.tzinfo is None:
            raise InvalidEnvelopeError("published_at must be timezone-aware")
        if contains_sensitive_data(self.payload):
            raise InvalidEnvelopeError("message payload must not contain sensitive data")
        object.__setattr__(
            self,
            "payload",
            permitted_payload(self.message_type, self.payload),
        )

    @property
    def supported(self) -> bool:
        """Return whether this message's major schema version is supported."""
        return is_supported_schema(self.schema_version)

    def to_mapping(self) -> dict[str, object]:
        """Serialize the envelope for transport."""
        mapping: dict[str, object] = {
            "message_id": str(self.message_id),
            "message_type": self.message_type,
            "kind": self.kind.value,
            "schema_version": self.schema_version,
            "occurred_at": _isoformat(self.occurred_at),
            "producer": self.producer,
            "payload": dict(self.payload),
        }
        optional: dict[str, object | None] = {
            "published_at": _isoformat(self.published_at) if self.published_at else None,
            "correlation_id": str(self.correlation_id) if self.correlation_id else None,
            "causation_id": str(self.causation_id) if self.causation_id else None,
            "execution_id": str(self.execution_id) if self.execution_id else None,
            "project_id": str(self.project_id) if self.project_id else None,
            "repository_id": str(self.repository_id) if self.repository_id else None,
        }
        for name, value in optional.items():
            if value is not None:
                mapping[name] = value
        if self.actor_context is not None:
            mapping["actor_context"] = self.actor_context.to_mapping()
        return mapping

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> OperationEnvelope:
        """Reconstruct and validate a received envelope.

        Reconstruction validates structure only; it is never authentication.
        """
        actor_data = data.get("actor_context", data.get("actor"))
        actor_context: ActorContext | None = None
        if actor_data is not None:
            if not isinstance(actor_data, Mapping):
                raise InvalidActorContextError("actor context must be a mapping")
            actor_context = ActorContext.from_mapping(actor_data)

        payload = data.get("payload")
        if not isinstance(payload, Mapping):
            raise InvalidEnvelopeError("payload must be a mapping")

        schema_version = data.get("schema_version")
        if not isinstance(schema_version, int):
            raise InvalidEnvelopeError("schema_version must be an integer")

        kind_value = data.get("kind", MessageKind.EVENT.value)
        if not isinstance(kind_value, str):
            raise InvalidEnvelopeError("kind must be command, event, or response")
        try:
            kind = MessageKind(kind_value)
        except ValueError as error:
            raise InvalidEnvelopeError("kind must be command, event, or response") from error

        published_at = data.get("published_at")

        return cls(
            message_id=_parse_uuid(data.get("message_id"), "message_id"),
            message_type=_require_text(data, "message_type"),
            schema_version=schema_version,
            occurred_at=_parse_datetime(data.get("occurred_at"), "occurred_at"),
            producer=_require_text(data, "producer"),
            payload=payload,
            actor_context=actor_context,
            kind=kind,
            published_at=_parse_datetime(published_at, "published_at")
            if published_at is not None
            else None,
            correlation_id=_optional_uuid(data, "correlation_id"),
            causation_id=_optional_uuid(data, "causation_id"),
            execution_id=_optional_uuid(data, "execution_id"),
            project_id=_optional_uuid(data, "project_id"),
            repository_id=_optional_uuid(data, "repository_id"),
        )


def new_envelope(
    *,
    message_type: str,
    producer: str,
    payload: Mapping[str, Any],
    actor_context: ActorContext | None = None,
    kind: MessageKind = MessageKind.EVENT,
    correlation_id: UUID | None = None,
    causation_id: UUID | None = None,
    execution_id: UUID | None = None,
    project_id: UUID | None = None,
    repository_id: UUID | None = None,
) -> OperationEnvelope:
    """Build a new envelope with a fresh identifier and current timestamp."""
    return OperationEnvelope(
        message_id=new_uuid7(),
        message_type=message_type,
        schema_version=SUPPORTED_SCHEMA_MAJOR,
        occurred_at=datetime.now(UTC),
        producer=producer,
        payload=payload,
        actor_context=actor_context,
        kind=kind,
        correlation_id=correlation_id,
        causation_id=causation_id,
        execution_id=execution_id,
        project_id=project_id,
        repository_id=repository_id,
    )


class OutboxStatus(StrEnum):
    """The publication state of an Outbox record."""

    PENDING = "pending"
    PUBLISHED = "published"
    FAILED = "failed"
    DEAD_LETTERED = "dead_lettered"


@dataclass(frozen=True, slots=True)
class OutboxRecord:
    """A durable publication obligation committed with business state."""

    message: OperationEnvelope
    status: OutboxStatus = OutboxStatus.PENDING
    attempts: int = 0
    next_attempt_at: datetime | None = None
    last_error: str | None = None
    published_at: datetime | None = None

    @property
    def message_id(self) -> UUID:
        """Return the outbox record's message identifier."""
        return self.message.message_id


@dataclass(frozen=True, slots=True)
class InboxRecord:
    """A processed message identifier recorded with its business effect."""

    message_id: UUID
    consumer: str
    processed_at: datetime = field(default_factory=lambda: datetime.now(UTC))
