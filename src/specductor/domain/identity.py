"""Identity, service-authentication, and runtime-report trust contracts.

These types keep the four trust layers distinct:

* :class:`~specductor.domain.actor.ActorContext` is human/agent attribution.
* :class:`ServiceIdentity` is an authenticated internal component identity.
* :class:`~specductor.domain.authorization.ExecutionAuthorizationDecision` is
  the only proof of project-scoped execution authority.
* :class:`RuntimeReport` is untrusted metadata reported by a runtime.

None of these types is interchangeable with another, and possessing one never
establishes the others.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from specductor.domain.ids import new_uuid7

MESSAGING_PUBLISH_OPERATION = "messaging.publish"
MESSAGING_CONSUME_OPERATION = "messaging.consume"


@dataclass(frozen=True, slots=True)
class ServiceIdentity:
    """An authenticated internal platform component identity.

    Service identity authorizes a transport operation such as publishing or
    consuming a message category. It never grants a project-scoped actor
    permission.
    """

    service_id: str
    service_type: str
    permitted_operations: frozenset[str]

    def __post_init__(self) -> None:
        for name in ("service_id", "service_type"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not isinstance(self.permitted_operations, frozenset):
            raise ValueError("permitted_operations must be a frozenset")
        if not all(
            isinstance(operation, str) and operation.strip()
            for operation in self.permitted_operations
        ):
            raise ValueError("permitted operations must be non-empty strings")

    def allows(self, operation: str) -> bool:
        """Return whether this service may perform the transport operation."""
        return operation in self.permitted_operations


@dataclass(frozen=True, slots=True)
class RuntimeReport:
    """Untrusted identity and event metadata reported by a runtime.

    The report is validated against the persisted execution binding,
    correlation, authorization context, and allowed transition. It is never
    authentication or authorization on its own.
    """

    producer: str
    execution_id: UUID
    attempt: int
    correlation_id: UUID
    payload: Mapping[str, object] = field(default_factory=dict)
    sequence: int = 0
    received_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    report_id: UUID = field(default_factory=new_uuid7)

    def __post_init__(self) -> None:
        if not self.producer.strip():
            raise ValueError("runtime report requires a producer reference")
        if not isinstance(self.execution_id, UUID) or not isinstance(self.correlation_id, UUID):
            raise ValueError("runtime report identifiers must be UUIDs")
        if self.attempt < 1:
            raise ValueError("runtime report attempt must be positive")
        if self.sequence < 0:
            raise ValueError("runtime report sequence must not be negative")
        if self.received_at.tzinfo is None:
            raise ValueError("runtime report received_at must be timezone-aware")
