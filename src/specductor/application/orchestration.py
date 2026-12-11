"""Messaging-backed orchestration consumers and their transaction contract.

The consumers in this module own application-level message handling only. They
validate platform envelopes, revalidate authorization, invoke the orchestration
adapter, and change persisted execution state. They never commit independently:
the Inbox processor supplies the transaction boundary and acknowledges the
broker delivery only after that transaction commits.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from specductor.application.audit import AuditService
from specductor.application.execution import (
    EXECUTION_CANCELLATION_REQUESTED,
    EXECUTION_TIMEOUT_REQUESTED,
    ReportExecutionEventCommand,
)
from specductor.application.ports import ExecutionAuthorizer, ExecutionStore
from specductor.domain.actor import ActorContext
from specductor.domain.audit import AuditEvent, AuditOutcome, AuditPhase
from specductor.domain.authorization import ExecutionOperation
from specductor.domain.errors import (
    ExecutionAuthorizationDeniedError,
    ExecutionNotFoundError,
    InvalidActorContextError,
    InvalidEnvelopeError,
    InvalidExecutionIdentityError,
)
from specductor.domain.execution import (
    DispatchEnvelope,
    Execution,
    ExecutionEvent,
    ExecutionSession,
    ExecutionState,
)
from specductor.domain.messaging import MessageKind, OperationEnvelope
from specductor.integration.orchestration import OrchestrationPort, RuntimeAcceptance

EXECUTION_REQUESTED = "execution.requested"
EXECUTION_DISPATCH_ACTION = "execution.dispatch"
EXECUTION_TERMINATION_ACTION = "execution.termination"


class ConsumerUnitOfWork:
    """Handler-facing persistence operations without a commit method.

    The Inbox processor owns the transaction and calls commit only after the
    handler and the Inbox record have both succeeded. A handler receiving this
    object cannot independently commit the business changes.
    """

    __slots__ = ("_audit", "_executions")

    def __init__(self, executions: ExecutionStore, audit: AuditService) -> None:
        self._executions = executions
        self._audit = audit

    def get_execution(self, execution_id: UUID) -> Execution | None:
        return self._executions.get_execution(execution_id)

    def save_execution(self, execution: Execution) -> None:
        self._executions.save_execution(execution)

    def add_session(self, session: ExecutionSession) -> None:
        self._executions.add_session(session)

    def save_session(self, session: ExecutionSession) -> None:
        self._executions.save_session(session)

    def sessions_for_execution(self, execution_id: UUID) -> Sequence[ExecutionSession]:
        return self._executions.sessions_for_execution(execution_id)

    def add_event(self, event: ExecutionEvent) -> None:
        self._executions.add_event(event)

    def events_for_execution(self, execution_id: UUID) -> Sequence[ExecutionEvent]:
        return self._executions.events_for_execution(execution_id)

    def record_audit(self, event: AuditEvent) -> None:
        self._audit.record(event)


class EventApplier(Protocol):
    """Application boundary that applies an event without committing."""

    def apply_event(self, command: ReportExecutionEventCommand) -> Execution:
        """Apply the event in the caller's unit of work."""


class ExecutionCommandConsumer:
    """Handle a dispatched execution command through the orchestration adapter."""

    def __init__(
        self,
        unit_of_work: ConsumerUnitOfWork,
        authorizer: ExecutionAuthorizer,
        adapter: OrchestrationPort,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer
        self._adapter = adapter

    def handle(self, message: OperationEnvelope) -> Execution:
        """Validate, reauthorize, dispatch, and persist the runtime reference."""
        if message.kind is not MessageKind.COMMAND:
            raise InvalidEnvelopeError("execution command consumer requires a command")
        if message.message_type != EXECUTION_REQUESTED:
            raise InvalidEnvelopeError(
                f"unsupported execution command type: {message.message_type}"
            )
        if not message.supported:
            raise InvalidEnvelopeError("unsupported command schema version")
        actor = message.actor_context
        if not isinstance(actor, ActorContext):
            raise InvalidActorContextError("execution command requires an actor context")

        dispatch = DispatchEnvelope.from_mapping(message.payload)
        if message.execution_id is not None and message.execution_id != dispatch.execution_id:
            raise InvalidExecutionIdentityError("command execution identity does not match")
        if message.project_id is not None and message.project_id != dispatch.project_id:
            raise InvalidExecutionIdentityError("command project identity does not match")
        if message.repository_id is not None and message.repository_id != dispatch.repository_id:
            raise InvalidExecutionIdentityError("command repository identity does not match")
        if message.correlation_id is not None and message.correlation_id != dispatch.correlation_id:
            raise InvalidExecutionIdentityError("command correlation does not match")

        execution = self._unit_of_work.get_execution(dispatch.execution_id)
        if execution is None:
            raise ExecutionNotFoundError(dispatch.execution_id)
        self._validate_binding(execution, dispatch)

        session = self._current_session(execution)
        if session.runtime_reference is not None:
            return execution

        self._revalidate(actor, execution)
        acceptance = self._adapter.dispatch(dispatch)
        self._validate_acceptance(acceptance, execution)

        now = datetime.now(UTC)
        self._unit_of_work.save_session(
            replace(
                session,
                runtime_reference=acceptance.runtime_reference,
                expected_response_by=now
                + timedelta(seconds=execution.contract.expected_response_seconds),
                updated_at=now,
            )
        )
        self._unit_of_work.record_audit(
            AuditEvent(
                entity_type="execution",
                entity_id=str(execution.id),
                action=EXECUTION_DISPATCH_ACTION,
                actor=actor,
                correlation_id=execution.contract.correlation_id,
                outcome=AuditOutcome.SUCCESS,
                metadata={
                    "operation": ExecutionOperation.REQUEST.value,
                    "attempt": execution.attempt,
                    "runtime": acceptance.runtime,
                    "runtime_version": acceptance.runtime_version,
                },
            )
        )
        return execution

    def _validate_binding(self, execution: Execution, dispatch: DispatchEnvelope) -> None:
        contract = execution.contract
        if dispatch.attempt != execution.attempt:
            raise InvalidExecutionIdentityError("command attempt does not match the execution")
        if dispatch.correlation_id != contract.correlation_id:
            raise InvalidExecutionIdentityError("command correlation does not match the execution")
        if dispatch.project_id != contract.project_id:
            raise InvalidExecutionIdentityError("command project does not match the execution")
        if dispatch.repository_id != contract.repository_id:
            raise InvalidExecutionIdentityError("command repository does not match the execution")
        if dispatch.association_id != contract.association_id:
            raise InvalidExecutionIdentityError("command association does not match the execution")

    def _current_session(self, execution: Execution) -> ExecutionSession:
        sessions = self._unit_of_work.sessions_for_execution(execution.id)
        session = next(
            (item for item in sessions if item.attempt == execution.attempt),
            None,
        )
        if session is None:
            now = datetime.now(UTC)
            session = ExecutionSession(
                execution_id=execution.id,
                attempt=execution.attempt,
                state=execution.state,
                expected_response_by=now
                + timedelta(seconds=execution.contract.expected_response_seconds),
            )
            self._unit_of_work.add_session(session)
        return session

    def _revalidate(
        self,
        actor: ActorContext,
        execution: Execution,
        *,
        operation: ExecutionOperation = ExecutionOperation.REQUEST,
        target: str | None = None,
        requested_capabilities: frozenset[str] | None = None,
    ) -> None:
        resolved_target = target or str(execution.project_id)
        capabilities = (
            execution.contract.authorized_capabilities
            if requested_capabilities is None
            else requested_capabilities
        )
        decision = self._authorizer.authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=operation,
            target=resolved_target,
            requested_capabilities=capabilities,
            correlation_id=execution.contract.correlation_id,
        )
        if decision is None or not decision.covers(
            actor,
            execution.project_id,
            operation,
            resolved_target,
            requested_capabilities=capabilities,
        ):
            raise ExecutionAuthorizationDeniedError(actor.actor_id, operation, resolved_target)

    def _validate_acceptance(self, acceptance: RuntimeAcceptance, execution: Execution) -> None:
        if acceptance.execution_id != execution.id:
            raise InvalidExecutionIdentityError("runtime acceptance execution does not match")
        if acceptance.attempt != execution.attempt:
            raise InvalidExecutionIdentityError("runtime acceptance attempt does not match")


class ExecutionTerminationConsumer:
    """Invoke runtime stop control for persisted cancellation or timeout commands."""

    def __init__(
        self,
        unit_of_work: ConsumerUnitOfWork,
        authorizer: ExecutionAuthorizer,
        adapter: OrchestrationPort,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer
        self._adapter = adapter

    def handle(self, message: OperationEnvelope) -> Execution:
        """Validate the termination command and invoke the runtime stop control."""
        if message.kind is not MessageKind.COMMAND:
            raise InvalidEnvelopeError("execution termination consumer requires a command")
        if message.message_type not in {
            EXECUTION_CANCELLATION_REQUESTED,
            EXECUTION_TIMEOUT_REQUESTED,
        }:
            raise InvalidEnvelopeError(
                f"unsupported execution termination command: {message.message_type}"
            )
        if not message.supported:
            raise InvalidEnvelopeError("unsupported command schema version")
        if message.execution_id is None:
            raise InvalidEnvelopeError("termination command requires an execution identity")
        if message.causation_id is None:
            raise InvalidEnvelopeError("termination command requires a causation identity")
        actor = message.actor_context
        if not isinstance(actor, ActorContext):
            raise InvalidActorContextError("termination command requires an actor context")

        execution = self._unit_of_work.get_execution(message.execution_id)
        if execution is None:
            raise ExecutionNotFoundError(message.execution_id)
        attempt = _payload_int(message.payload, "attempt")
        if attempt < 1 or attempt != execution.attempt:
            raise InvalidExecutionIdentityError("command attempt does not match the execution")
        if (
            message.correlation_id is not None
            and message.correlation_id != execution.contract.correlation_id
        ):
            raise InvalidExecutionIdentityError("command correlation does not match the execution")
        if message.project_id is not None and message.project_id != execution.project_id:
            raise InvalidExecutionIdentityError("command project does not match the execution")
        if message.repository_id is not None and message.repository_id != execution.repository_id:
            raise InvalidExecutionIdentityError("command repository does not match the execution")

        cancellation = message.message_type == EXECUTION_CANCELLATION_REQUESTED
        operation = ExecutionOperation.CANCEL if cancellation else ExecutionOperation.TIMEOUT
        self._revalidate(actor, execution, operation=operation)
        session = self._current_session(execution)
        runtime_reference = session.runtime_reference
        now = datetime.now(UTC)
        reason_value = message.payload.get("reason")
        reason = reason_value if isinstance(reason_value, str) else operation.value
        if runtime_reference is not None:
            self._adapter.cancel(
                execution.id,
                execution.attempt,
                runtime_reference=runtime_reference,
            )
        updated = execution
        if cancellation and execution.state is ExecutionState.CANCELLED:
            updated = replace(
                execution,
                cancellation_observed_at=now,
                updated_at=now,
            )
            self._unit_of_work.save_execution(updated)
        self._unit_of_work.add_event(
            ExecutionEvent(
                execution_id=execution.id,
                attempt=execution.attempt,
                event_type=(
                    "execution.cancellation.dispatched"
                    if cancellation
                    else "execution.timeout.dispatched"
                ),
                payload={
                    "reason": reason,
                    "cause": "cancellation" if cancellation else "timeout",
                    "runtime_reference": runtime_reference,
                },
            )
        )
        self._unit_of_work.record_audit(
            AuditEvent(
                entity_type="execution",
                entity_id=str(execution.id),
                action=EXECUTION_TERMINATION_ACTION,
                actor=actor,
                correlation_id=execution.contract.correlation_id,
                outcome=AuditOutcome.SUCCESS,
                phase=AuditPhase.OUTCOME,
                metadata={
                    "operation": operation.value,
                    "attempt": execution.attempt,
                    "cause": "cancellation" if cancellation else "timeout",
                    "runtime_reference": runtime_reference,
                },
            )
        )
        return updated

    def _revalidate(
        self,
        actor: ActorContext,
        execution: Execution,
        *,
        operation: ExecutionOperation,
    ) -> None:
        target = str(execution.id)
        decision = self._authorizer.authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=operation,
            target=target,
            correlation_id=execution.contract.correlation_id,
        )
        if decision is None or not decision.covers(
            actor,
            execution.project_id,
            operation,
            target,
        ):
            raise ExecutionAuthorizationDeniedError(actor.actor_id, operation, target)

    def _current_session(self, execution: Execution) -> ExecutionSession:
        sessions = self._unit_of_work.sessions_for_execution(execution.id)
        session = next(
            (item for item in sessions if item.attempt == execution.attempt),
            None,
        )
        if session is None:
            raise InvalidExecutionIdentityError("execution session is missing")
        return session


class ExecutionEventConsumer:
    """Carry a runtime event through the Inbox into the execution transition."""

    def __init__(
        self,
        unit_of_work: ConsumerUnitOfWork,
        applier: EventApplier,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._applier = applier

    def handle(self, message: OperationEnvelope) -> Execution:
        """Validate the runtime event and apply it in the Inbox transaction."""
        if message.kind is not MessageKind.EVENT:
            raise InvalidEnvelopeError("execution event consumer requires an event")
        if not message.supported:
            raise InvalidEnvelopeError("unsupported event schema version")
        if message.execution_id is None:
            raise InvalidEnvelopeError("execution event requires an execution identity")
        if message.correlation_id is None:
            raise InvalidEnvelopeError("execution event requires a correlation identity")

        execution = self._unit_of_work.get_execution(message.execution_id)
        if execution is None:
            raise ExecutionNotFoundError(message.execution_id)

        attempt = _payload_int(message.payload, "attempt")
        if attempt != execution.attempt:
            raise InvalidExecutionIdentityError("event attempt does not match the execution")
        if message.correlation_id != execution.contract.correlation_id:
            raise InvalidExecutionIdentityError("event correlation does not match the execution")
        if not self._has_runtime_reference(execution):
            raise InvalidExecutionIdentityError("runtime reference is missing")

        actor = message.actor_context or execution.contract.requesting_actor
        sequence = _payload_int(message.payload, "sequence", default=0)
        return self._applier.apply_event(
            ReportExecutionEventCommand(
                actor=actor,
                message_id=message.message_id,
                execution_id=execution.id,
                attempt=attempt,
                event_name=message.message_type,
                correlation_id=message.correlation_id,
                sequence=sequence,
                payload=dict(message.payload),
            )
        )

    def _has_runtime_reference(self, execution: Execution) -> bool:
        return any(
            session.attempt == execution.attempt and session.runtime_reference is not None
            for session in self._unit_of_work.sessions_for_execution(execution.id)
        )


def _payload_int(payload: Mapping[str, object], name: str, *, default: int | None = None) -> int:
    value = payload.get(name, default)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise InvalidEnvelopeError(f"event payload {name} must be a non-negative integer")
    return value
