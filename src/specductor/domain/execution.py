"""Execution lifecycle domain.

Defines the Control Plane governed execution contract, execution aggregate,
state machine, platform event classification, recovery decisions, and approval
records. The domain is plain Python and does not depend on a broker, adapter, or
runtime-specific protocol.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.errors import (
    ApprovalAlreadyResolvedError,
    InvalidEvidenceError,
    InvalidExecutionError,
    InvalidExecutionTransitionError,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import minimize_event_payload

EXECUTION_CONTRACT_VERSION = 1
PLATFORM_EVENT_SCHEMA_VERSION = 1


class ExecutionState(StrEnum):
    """The explicit Control Plane execution lifecycle states."""

    RECEIVED = "received"
    AUTHORIZED = "authorized"
    PROVISIONING = "provisioning"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


_TERMINAL_STATES = frozenset(
    {ExecutionState.SUCCEEDED, ExecutionState.FAILED, ExecutionState.CANCELLED}
)

_ALLOWED_TRANSITIONS: dict[ExecutionState, frozenset[ExecutionState]] = {
    ExecutionState.RECEIVED: frozenset({ExecutionState.AUTHORIZED, ExecutionState.FAILED}),
    ExecutionState.AUTHORIZED: frozenset(
        {
            ExecutionState.PROVISIONING,
            ExecutionState.FAILED,
            ExecutionState.CANCELLED,
            ExecutionState.INTERRUPTED,
        }
    ),
    ExecutionState.PROVISIONING: frozenset(
        {
            ExecutionState.RUNNING,
            ExecutionState.FAILED,
            ExecutionState.CANCELLED,
            ExecutionState.INTERRUPTED,
        }
    ),
    ExecutionState.RUNNING: frozenset(
        {
            ExecutionState.SUCCEEDED,
            ExecutionState.FAILED,
            ExecutionState.CANCELLED,
            ExecutionState.INTERRUPTED,
        }
    ),
    ExecutionState.INTERRUPTED: frozenset(
        {
            ExecutionState.AUTHORIZED,
            ExecutionState.CANCELLED,
            ExecutionState.FAILED,
        }
    ),
    ExecutionState.SUCCEEDED: frozenset(),
    ExecutionState.FAILED: frozenset(),
    ExecutionState.CANCELLED: frozenset(),
}


class RecoveryDecision(StrEnum):
    """An authorized decision after an execution is interrupted."""

    RETRY = "retry"
    CLEANUP = "cleanup"
    ABANDON = "abandon"


class PlatformEventType(StrEnum):
    """Stable platform-level execution lifecycle events."""

    ACCEPTED = "execution.accepted"
    REJECTED = "execution.rejected"
    PROVISIONING = "execution.provisioning"
    PROGRESSED = "execution.progressed"
    COMPLETED = "execution.completed"
    FAILED = "execution.failed"
    TIMED_OUT = "execution.timed_out"
    CANCELLED = "execution.cancelled"
    INTERRUPTED = "execution.interrupted"


_EVENT_STATES: dict[PlatformEventType, ExecutionState] = {
    PlatformEventType.ACCEPTED: ExecutionState.AUTHORIZED,
    PlatformEventType.REJECTED: ExecutionState.FAILED,
    PlatformEventType.PROVISIONING: ExecutionState.PROVISIONING,
    PlatformEventType.PROGRESSED: ExecutionState.RUNNING,
    PlatformEventType.COMPLETED: ExecutionState.SUCCEEDED,
    PlatformEventType.FAILED: ExecutionState.FAILED,
    PlatformEventType.TIMED_OUT: ExecutionState.INTERRUPTED,
    PlatformEventType.CANCELLED: ExecutionState.CANCELLED,
    PlatformEventType.INTERRUPTED: ExecutionState.INTERRUPTED,
}

_RUNTIME_EVENT_MAP: dict[str, PlatformEventType | None] = {
    "session.created": PlatformEventType.PROVISIONING,
    "session.activated": PlatformEventType.PROGRESSED,
    "execution.accepted": PlatformEventType.ACCEPTED,
    "execution.rejected": PlatformEventType.REJECTED,
    "execution.provisioning": PlatformEventType.PROVISIONING,
    "execution.started": PlatformEventType.PROGRESSED,
    "execution.progressed": PlatformEventType.PROGRESSED,
    "execution.completed": PlatformEventType.COMPLETED,
    "execution.failed": PlatformEventType.FAILED,
    "execution.timed_out": PlatformEventType.TIMED_OUT,
    "execution.cancelled": PlatformEventType.CANCELLED,
    "execution.interrupted": PlatformEventType.INTERRUPTED,
    "run.completed": PlatformEventType.COMPLETED,
    "run.failed": PlatformEventType.FAILED,
    "run.cancelled": PlatformEventType.CANCELLED,
    "run.interrupted": PlatformEventType.INTERRUPTED,
    "run.queued": None,
    "run.stopping": None,
    "run.steered": None,
    "approval.request": None,
    "approval.responded": None,
    "clarification.request": None,
    "message.delta": None,
    "message.interim": None,
    "connection.opened": None,
    "connection.closed": None,
    "message.delivered": None,
    "stream.closed": None,
}


def is_terminal(state: ExecutionState) -> bool:
    """Return whether the state is terminal."""
    return state in _TERMINAL_STATES


def map_runtime_event(name: str) -> PlatformEventType | None:
    """Map a runtime event to a platform event, or None when unmapped."""
    return _RUNTIME_EVENT_MAP.get(name)


def state_for_event(event: PlatformEventType) -> ExecutionState:
    """Return the lifecycle state a platform event transitions to."""
    return _EVENT_STATES[event]


@dataclass(frozen=True, slots=True)
class EvidenceReference:
    """A non-secret reference correlated with one governed runtime report."""

    kind: str
    reference: str
    execution_id: UUID
    attempt: int
    operation: str
    correlation_id: UUID
    runtime_report_id: UUID
    description: str = ""

    def __post_init__(self) -> None:
        for name in ("kind", "reference", "operation"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise InvalidExecutionError(f"evidence {name} must not be empty")
        if not isinstance(self.execution_id, UUID):
            raise InvalidExecutionError("evidence execution_id must be a UUID")
        if not isinstance(self.attempt, int) or self.attempt < 1:
            raise InvalidExecutionError("evidence attempt must be positive")
        if not isinstance(self.correlation_id, UUID):
            raise InvalidExecutionError("evidence correlation_id must be a UUID")
        if not isinstance(self.runtime_report_id, UUID):
            raise InvalidExecutionError("evidence runtime_report_id must be a UUID")

    @classmethod
    def from_mapping(
        cls,
        data: Mapping[str, object],
        *,
        execution_id: UUID,
        attempt: int,
        correlation_id: UUID,
        runtime_report_id: UUID,
    ) -> EvidenceReference:
        """Validate report evidence and bind it to trusted report context."""
        kind = data.get("kind")
        reference = data.get("reference")
        operation = data.get("operation")
        description = data.get("description", "")
        if not isinstance(kind, str) or not kind.strip():
            raise InvalidEvidenceError("evidence kind must be a non-empty string")
        if not isinstance(reference, str) or not reference.strip():
            raise InvalidEvidenceError("evidence reference must be a non-empty string")
        if not isinstance(operation, str) or not operation.strip():
            raise InvalidEvidenceError("evidence operation must be a non-empty string")
        if not isinstance(description, str):
            raise InvalidEvidenceError("evidence description must be a string")
        _reject_evidence_identity_mismatch(data, "execution_id", execution_id)
        _reject_evidence_identity_mismatch(data, "attempt", attempt)
        _reject_evidence_identity_mismatch(data, "correlation_id", correlation_id)
        _reject_evidence_identity_mismatch(data, "runtime_report_id", runtime_report_id)
        return cls(
            kind=kind,
            reference=reference,
            execution_id=execution_id,
            attempt=attempt,
            operation=operation,
            correlation_id=correlation_id,
            runtime_report_id=runtime_report_id,
            description=description,
        )


def _reject_evidence_identity_mismatch(
    data: Mapping[str, object], name: str, expected: object
) -> None:
    value = data.get(name)
    if value is None:
        return
    if isinstance(expected, UUID):
        try:
            actual: object = UUID(str(value))
        except ValueError as error:
            raise InvalidEvidenceError(f"evidence {name} must be a UUID") from error
    elif isinstance(expected, int):
        if not isinstance(value, int) or isinstance(value, bool):
            raise InvalidEvidenceError(f"evidence {name} must be an integer")
        actual = value
    else:
        actual = value
    if actual != expected:
        raise InvalidEvidenceError(f"evidence {name} does not match the runtime report")


@dataclass(frozen=True, slots=True)
class ExecutionContract:
    """The versioned, authorized execution contract record."""

    execution_id: UUID
    project_id: UUID
    repository_id: UUID
    association_id: UUID
    workspace_reference: str
    specification_reference: str
    objective: str
    requested_operation: str
    authorized_capabilities: frozenset[str]
    timeout_seconds: int
    approval_requirements: frozenset[str]
    correlation_id: UUID
    requesting_actor: ActorContext
    expected_response_seconds: int = 300
    tracing_id: UUID = field(default_factory=new_uuid7)
    schema_version: int = EXECUTION_CONTRACT_VERSION
    recovery_policy: str = "manual"
    status_channel: str = "execution.events"

    def __post_init__(self) -> None:
        for name in ("execution_id", "project_id", "repository_id", "association_id"):
            if not isinstance(getattr(self, name), UUID):
                raise InvalidExecutionError(f"{name} must be a UUID")
        if not isinstance(self.requesting_actor, ActorContext):
            raise InvalidExecutionError("execution contract requires an actor context")
        for name in (
            "workspace_reference",
            "specification_reference",
            "objective",
            "requested_operation",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise InvalidExecutionError(f"{name} must be a non-empty string")
        if not isinstance(self.correlation_id, UUID) or not isinstance(self.tracing_id, UUID):
            raise InvalidExecutionError("correlation and tracing identifiers must be UUIDs")
        if not isinstance(self.timeout_seconds, int) or self.timeout_seconds < 1:
            raise InvalidExecutionError("timeout_seconds must be a positive integer")
        if (
            not isinstance(self.expected_response_seconds, int)
            or self.expected_response_seconds < 1
        ):
            raise InvalidExecutionError("expected_response_seconds must be a positive integer")
        if not isinstance(self.schema_version, int) or self.schema_version < 1:
            raise InvalidExecutionError("schema_version must be at least 1")
        if not all(isinstance(item, str) and item.strip() for item in self.authorized_capabilities):
            raise InvalidExecutionError("authorized capabilities must be non-empty strings")
        if not all(isinstance(item, str) and item.strip() for item in self.approval_requirements):
            raise InvalidExecutionError("approval requirements must be non-empty strings")


@dataclass(frozen=True, slots=True)
class Execution:
    """The persisted execution aggregate."""

    contract: ExecutionContract
    state: ExecutionState = ExecutionState.RECEIVED
    attempt: int = 1
    version: int = 1
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    failure_reason: str | None = None
    cancellation_reason: str | None = None
    cancellation_requested_at: datetime | None = None
    cancellation_observed_at: datetime | None = None
    deadline_at: datetime | None = None
    evidence: tuple[EvidenceReference, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.contract, ExecutionContract):
            raise InvalidExecutionError("an execution requires a contract")
        if not isinstance(self.state, ExecutionState):
            raise InvalidExecutionError("state must be an ExecutionState")
        if not isinstance(self.attempt, int) or self.attempt < 1:
            raise InvalidExecutionError("attempt must be a positive integer")
        if not isinstance(self.version, int) or self.version < 1:
            raise InvalidExecutionError("version must be a positive integer")
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise InvalidExecutionError("execution timestamps must be timezone-aware")
        for name in (
            "cancellation_requested_at",
            "cancellation_observed_at",
            "deadline_at",
        ):
            value = getattr(self, name)
            if value is not None and value.tzinfo is None:
                raise InvalidExecutionError(f"{name} must be timezone-aware")

    @property
    def id(self) -> UUID:
        """Return the canonical execution identifier."""
        return self.contract.execution_id

    @property
    def project_id(self) -> UUID:
        """Return the bound project identity."""
        return self.contract.project_id

    @property
    def repository_id(self) -> UUID:
        """Return the bound repository identity."""
        return self.contract.repository_id

    @property
    def association_id(self) -> UUID:
        """Return the bound association identity."""
        return self.contract.association_id

    @property
    def is_terminal(self) -> bool:
        """Return whether the execution has reached a terminal state."""
        return is_terminal(self.state)

    def can_transition_to(self, target: ExecutionState) -> bool:
        """Return whether the transition is allowed."""
        return target in _ALLOWED_TRANSITIONS[self.state]

    def transition_to(
        self,
        target: ExecutionState,
        *,
        now: datetime | None = None,
        failure_reason: str | None = None,
    ) -> Execution:
        """Return the execution moved to an allowed state."""
        if target is self.state:
            return self
        if not self.can_transition_to(target):
            raise InvalidExecutionTransitionError(self.state, target)
        return replace(
            self,
            state=target,
            updated_at=now or datetime.now(UTC),
            failure_reason=failure_reason if target is ExecutionState.FAILED else None,
        )

    def cancel(self, reason: str, *, now: datetime | None = None) -> Execution:
        """Return the execution cancelled with a recorded reason."""
        if not reason.strip():
            raise InvalidExecutionError("cancellation requires a reason")
        if self.state is ExecutionState.CANCELLED:
            return self
        cancelled = self.transition_to(ExecutionState.CANCELLED, now=now)
        return replace(cancelled, cancellation_reason=reason)

    def interrupt(self, reason: str, *, now: datetime | None = None) -> Execution:
        """Return the execution interrupted with a recorded reason."""
        if not reason.strip():
            raise InvalidExecutionError("interruption requires a reason")
        interrupted = self.transition_to(ExecutionState.INTERRUPTED, now=now)
        return replace(interrupted, failure_reason=reason)

    def observe_cancellation(self, *, now: datetime | None = None) -> Execution:
        """Return the execution with a separately recorded runtime cancellation outcome."""
        if self.state is not ExecutionState.CANCELLED:
            raise InvalidExecutionTransitionError(self.state, ExecutionState.CANCELLED)
        current = now or datetime.now(UTC)
        return replace(
            self,
            cancellation_observed_at=current,
            updated_at=current,
        )

    def resolve_recovery(
        self, decision: RecoveryDecision, *, now: datetime | None = None
    ) -> Execution:
        """Return the execution moved by an authorized recovery decision."""
        current = now or datetime.now(UTC)
        if decision is RecoveryDecision.RETRY:
            if self.state is not ExecutionState.INTERRUPTED:
                raise InvalidExecutionTransitionError(self.state, ExecutionState.AUTHORIZED)
            return replace(
                self,
                state=ExecutionState.AUTHORIZED,
                attempt=self.attempt + 1,
                failure_reason=None,
                updated_at=current,
            )
        if decision is RecoveryDecision.CLEANUP:
            return self.cancel("Interrupted execution cleaned up", now=current)
        return self.transition_to(
            ExecutionState.FAILED,
            now=current,
            failure_reason="Interrupted execution abandoned",
        )

    def with_evidence(self, *evidence: EvidenceReference) -> Execution:
        """Return the execution with appended evidence references."""
        return replace(self, evidence=(*self.evidence, *evidence))


@dataclass(frozen=True, slots=True)
class DispatchEnvelope:
    """The versioned platform dispatch contract handed to an adapter."""

    execution_id: UUID
    project_id: UUID
    repository_id: UUID
    association_id: UUID
    workspace_reference: str
    requested_operation: str
    objective: str
    specification_reference: str
    authorized_capabilities: frozenset[str]
    timeout_seconds: int
    approval_requirements: frozenset[str]
    correlation_id: UUID
    tracing_id: UUID
    attempt: int
    expected_response_seconds: int = 300
    schema_version: int = EXECUTION_CONTRACT_VERSION

    @classmethod
    def from_execution(cls, execution: Execution) -> DispatchEnvelope:
        """Build the dispatch envelope from an authorized execution."""
        contract = execution.contract
        return cls(
            execution_id=contract.execution_id,
            project_id=contract.project_id,
            repository_id=contract.repository_id,
            association_id=contract.association_id,
            workspace_reference=contract.workspace_reference,
            requested_operation=contract.requested_operation,
            objective=contract.objective,
            specification_reference=contract.specification_reference,
            authorized_capabilities=contract.authorized_capabilities,
            timeout_seconds=contract.timeout_seconds,
            approval_requirements=contract.approval_requirements,
            correlation_id=contract.correlation_id,
            tracing_id=contract.tracing_id,
            attempt=execution.attempt,
            expected_response_seconds=contract.expected_response_seconds,
            schema_version=contract.schema_version,
        )

    def to_mapping(self) -> dict[str, object]:
        """Return a transport-neutral representation of the dispatch."""
        return {
            "execution_id": str(self.execution_id),
            "project_id": str(self.project_id),
            "repository_id": str(self.repository_id),
            "association_id": str(self.association_id),
            "workspace_reference": self.workspace_reference,
            "requested_operation": self.requested_operation,
            "objective": self.objective,
            "specification_reference": self.specification_reference,
            "authorized_capabilities": sorted(self.authorized_capabilities),
            "timeout_seconds": self.timeout_seconds,
            "approval_requirements": sorted(self.approval_requirements),
            "correlation_id": str(self.correlation_id),
            "tracing_id": str(self.tracing_id),
            "attempt": self.attempt,
            "expected_response_seconds": self.expected_response_seconds,
            "schema_version": self.schema_version,
        }

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> DispatchEnvelope:
        """Reconstruct and validate a received dispatch contract."""
        return cls(
            execution_id=_required_uuid(data, "execution_id"),
            project_id=_required_uuid(data, "project_id"),
            repository_id=_required_uuid(data, "repository_id"),
            association_id=_required_uuid(data, "association_id"),
            workspace_reference=_required_text(data, "workspace_reference"),
            requested_operation=_required_text(data, "requested_operation"),
            objective=_required_text(data, "objective"),
            specification_reference=_required_text(data, "specification_reference"),
            authorized_capabilities=frozenset(_required_text_list(data, "authorized_capabilities")),
            timeout_seconds=_required_positive_int(data, "timeout_seconds"),
            approval_requirements=frozenset(_required_text_list(data, "approval_requirements")),
            correlation_id=_required_uuid(data, "correlation_id"),
            tracing_id=_required_uuid(data, "tracing_id"),
            attempt=_required_positive_int(data, "attempt"),
            expected_response_seconds=_optional_positive_int(
                data, "expected_response_seconds", default=300
            ),
            schema_version=_required_positive_int(data, "schema_version"),
        )


def _required_text(data: Mapping[str, object], name: str) -> str:
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise InvalidExecutionError(f"{name} must be a non-empty string")
    return value


def _required_uuid(data: Mapping[str, object], name: str) -> UUID:
    value = data.get(name)
    if not isinstance(value, str):
        raise InvalidExecutionError(f"{name} must be a UUID string")
    try:
        return UUID(value)
    except ValueError as error:
        raise InvalidExecutionError(f"{name} must be a UUID string") from error


def _required_positive_int(data: Mapping[str, object], name: str) -> int:
    value = data.get(name)
    if not isinstance(value, int) or value < 1:
        raise InvalidExecutionError(f"{name} must be a positive integer")
    return value


def _optional_positive_int(data: Mapping[str, object], name: str, *, default: int) -> int:
    value = data.get(name, default)
    if not isinstance(value, int) or value < 1:
        raise InvalidExecutionError(f"{name} must be a positive integer")
    return value


def _required_text_list(data: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = data.get(name)
    if not isinstance(value, (list, tuple)):
        raise InvalidExecutionError(f"{name} must be a list of strings")
    if not all(isinstance(item, str) and item.strip() for item in value):
        raise InvalidExecutionError(f"{name} must be a list of non-empty strings")
    return tuple(value)


class ApprovalStatus(StrEnum):
    """The governance state of an approval request."""

    PENDING = "pending"
    GRANTED = "granted"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class ApprovalRequest:
    """A runtime approval or clarification request pending a governance decision."""

    execution_id: UUID
    attempt: int
    operation: str
    requested_by: ActorContext
    self_approval_claimed: bool = False
    status: ApprovalStatus = ApprovalStatus.PENDING
    version: int = 1
    id: UUID = field(default_factory=new_uuid7)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    decided_by: ActorContext | None = None
    decided_at: datetime | None = None
    decision_reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.execution_id, UUID):
            raise InvalidExecutionError("approval requires an execution identity")
        if not self.operation.strip():
            raise InvalidExecutionError("approval requires an operation")
        if not isinstance(self.requested_by, ActorContext):
            raise InvalidExecutionError("approval requires a requesting actor context")
        if not isinstance(self.version, int) or self.version < 1:
            raise InvalidExecutionError("approval version must be a positive integer")

    def grant(
        self, actor: ActorContext, reason: str, *, now: datetime | None = None
    ) -> ApprovalRequest:
        """Return the approval granted by an authorized human decision."""
        return self._decide(ApprovalStatus.GRANTED, actor, reason, now)

    def reject(
        self, actor: ActorContext, reason: str, *, now: datetime | None = None
    ) -> ApprovalRequest:
        """Return the approval rejected by an authorized human decision."""
        return self._decide(ApprovalStatus.REJECTED, actor, reason, now)

    def _decide(
        self,
        status: ApprovalStatus,
        actor: ActorContext,
        reason: str,
        now: datetime | None,
    ) -> ApprovalRequest:
        if self.status is not ApprovalStatus.PENDING:
            raise ApprovalAlreadyResolvedError(self.id)
        if not isinstance(actor, ActorContext) or actor.actor_type is not ActorType.HUMAN:
            raise InvalidExecutionError("approval decisions require a human actor context")
        if not reason.strip():
            raise InvalidExecutionError("approval decisions require a reason")
        return replace(
            self,
            status=status,
            decided_by=actor,
            decided_at=now or datetime.now(UTC),
            decision_reason=reason,
        )


@dataclass(frozen=True, slots=True)
class ExecutionSession:
    """A persisted runtime session associated with one execution attempt."""

    execution_id: UUID
    attempt: int
    state: ExecutionState
    runtime_reference: str | None = None
    expected_response_by: datetime | None = None
    last_progress_at: datetime | None = None
    id: UUID = field(default_factory=new_uuid7)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if not isinstance(self.execution_id, UUID):
            raise InvalidExecutionError("session requires an execution identity")
        if self.attempt < 1:
            raise InvalidExecutionError("session attempt must be positive")
        if not isinstance(self.state, ExecutionState):
            raise InvalidExecutionError("session state must be an ExecutionState")
        for name in ("expected_response_by", "last_progress_at"):
            value = getattr(self, name)
            if value is not None and value.tzinfo is None:
                raise InvalidExecutionError(f"session {name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class ExecutionEvent:
    """A persisted platform event or diagnostic runtime event."""

    execution_id: UUID
    attempt: int
    event_type: str
    payload: Mapping[str, object] = field(default_factory=dict)
    diagnostic: bool = False
    sequence: int = 0
    id: UUID = field(default_factory=new_uuid7)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if not isinstance(self.execution_id, UUID):
            raise InvalidExecutionError("event requires an execution identity")
        if not self.event_type.strip():
            raise InvalidExecutionError("event requires an event type")
        if self.sequence < 0:
            raise InvalidExecutionError("event sequence must not be negative")
        if self.occurred_at.tzinfo is None:
            raise InvalidExecutionError("event occurred_at must be timezone-aware")
        object.__setattr__(self, "payload", minimize_event_payload(self.payload))
