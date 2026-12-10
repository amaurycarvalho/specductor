"""Audit trail domain.

Defines the append-only audit record envelope and its supporting value objects.
The audit trail records what happened for accountability. It is not an
authentication mechanism, an authorization engine, or an event-sourcing log, and
its records are kept separate from application and execution logs.

Audit record metadata is structured and non-secret. Sensitive keys are redacted
before a record is stored, and credentials must be referenced, never recorded.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import cast
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.errors import InvalidAuditEventError
from specductor.domain.ids import new_uuid7

AUDIT_RETENTION_CLASS = "audit_records"
ACCOUNTABILITY_ACTION = "accountability.failure"
AUDIT_QUERY_ACTION = "audit.query"

REDACTED = "[REDACTED]"

_SENSITIVE_KEY = re.compile(
    r"(password|passwd|secret|token|credential|api[_-]?key|private[_-]?key"
    r"|access[_-]?key|client[_-]?secret|bearer)",
    re.IGNORECASE,
)


class AuditOutcome(StrEnum):
    """The recorded outcome of an audited operation."""

    SUCCESS = "success"
    FAILURE = "failure"
    DENIED = "denied"


class AuditPhase(StrEnum):
    """The lifecycle phase an audit record describes."""

    ACCEPTANCE = "acceptance"
    TRANSITION = "transition"
    OUTCOME = "outcome"


def redact_value(value: object) -> object:
    """Return a copy of a metadata value with sensitive keys redacted."""
    if isinstance(value, Mapping):
        redacted: dict[str, object] = {}
        for key, item in value.items():
            text_key = str(key)
            redacted[text_key] = (
                REDACTED if _SENSITIVE_KEY.search(text_key) else redact_value(item)
            )
        return redacted
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    return value


def redact_metadata(metadata: Mapping[str, object]) -> dict[str, object]:
    """Return a redacted copy of structured audit metadata."""
    return cast("dict[str, object]", redact_value(metadata))


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """The minimum append-only audit record envelope."""

    entity_type: str
    entity_id: str
    action: str
    actor: ActorContext
    correlation_id: UUID
    outcome: AuditOutcome
    phase: AuditPhase = AuditPhase.OUTCOME
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    failure_context: str | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)
    event_id: UUID = field(default_factory=new_uuid7)

    def __post_init__(self) -> None:
        for name in ("entity_type", "entity_id", "action"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise InvalidAuditEventError(f"{name} must be a non-empty string")
        if not isinstance(self.actor, ActorContext):
            raise InvalidAuditEventError("an audit event requires an actor context")
        if not isinstance(self.correlation_id, UUID):
            raise InvalidAuditEventError("correlation_id must be a UUID")
        if not isinstance(self.outcome, AuditOutcome):
            raise InvalidAuditEventError("outcome must be an AuditOutcome")
        if not isinstance(self.phase, AuditPhase):
            raise InvalidAuditEventError("phase must be an AuditPhase")
        if not isinstance(self.occurred_at, datetime) or self.occurred_at.tzinfo is None:
            raise InvalidAuditEventError("occurred_at must be a timezone-aware datetime")
        if not isinstance(self.metadata, Mapping):
            raise InvalidAuditEventError("metadata must be a mapping")
        if self.failure_context is not None and not isinstance(self.failure_context, str):
            raise InvalidAuditEventError("failure_context must be a string")
        object.__setattr__(self, "metadata", redact_metadata(self.metadata))

    @property
    def operation_key(self) -> tuple[UUID, str, str, str, str]:
        """Return the idempotency key for an operation phase on an entity."""
        return (
            self.correlation_id,
            self.action,
            self.phase.value,
            self.entity_type,
            self.entity_id,
        )


@dataclass(frozen=True, slots=True)
class AuditIncident:
    """A recorded failure to persist a required audit event."""

    event: AuditEvent
    reason: str
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class AuditQuery:
    """Filters for an authorized audit query."""

    entity_type: str | None = None
    entity_id: str | None = None
    correlation_id: UUID | None = None
    action: str | None = None
    outcome: AuditOutcome | None = None
    since: datetime | None = None
    until: datetime | None = None
    limit: int = 100

    def __post_init__(self) -> None:
        if self.limit < 1:
            raise InvalidAuditEventError("limit must be at least 1")
