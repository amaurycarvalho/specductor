"""Control Plane execution lifecycle use cases.

The service owns transaction boundaries, validates reports against the persisted
execution and its attempt, records governance and lifecycle decisions through the
audit trail, and enqueues durable Outbox obligations in the same unit of work.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from uuid import UUID

from specductor.application.audit import AuditService
from specductor.application.authorization import DenyAllExecutionAuthorizer
from specductor.application.ports import (
    ApprovalStore,
    ExecutionAuthorizer,
    ExecutionStore,
    InboxStore,
    OutboxStore,
    ProjectEligibilityPort,
)
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import AuditEvent, AuditOutcome
from specductor.domain.authorization import (
    ExecutionAuthorizationDecision,
    ExecutionOperation,
)
from specductor.domain.errors import (
    ApprovalNotFoundError,
    CapabilityDeniedError,
    ExecutionAuthorizationDeniedError,
    ExecutionNotEligibleError,
    ExecutionNotFoundError,
    InvalidActorContextError,
    InvalidExecutionIdentityError,
    MissingExecutionEventSequenceError,
    SelfApprovalError,
)
from specductor.domain.execution import (
    ApprovalRequest,
    DispatchEnvelope,
    Execution,
    ExecutionContract,
    ExecutionEvent,
    ExecutionSession,
    ExecutionState,
    PlatformEventType,
    RecoveryDecision,
    map_runtime_event,
    state_for_event,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import (
    InboxRecord,
    MessageKind,
    OperationEnvelope,
    OutboxRecord,
    new_envelope,
)

EXECUTION_ACCEPTANCE_ACTION = "execution.acceptance"
EXECUTION_TRANSITION_ACTION = "execution.transition"
EXECUTION_APPROVAL_ACTION = "execution.approval"
EXECUTION_RECOVERY_ACTION = "execution.recovery"


def _require_actor(actor: ActorContext) -> ActorContext:
    if not isinstance(actor, ActorContext):
        raise InvalidActorContextError("a valid actor context is required")
    return actor


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class RequestExecutionCommand:
    """Input for requesting a governed execution."""

    actor: ActorContext
    project_id: UUID
    requested_operation: str
    objective: str
    workspace_reference: str
    specification_reference: str
    requested_capabilities: frozenset[str] = frozenset()
    timeout_seconds: int = 3600
    approval_requirements: frozenset[str] = frozenset()
    correlation_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class ReportExecutionEventCommand:
    """Input for reporting a runtime or platform execution event."""

    actor: ActorContext
    message_id: UUID
    execution_id: UUID
    attempt: int
    event_name: str
    correlation_id: UUID
    sequence: int = 0
    payload: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CancelExecutionCommand:
    """Input for cancelling an execution."""

    actor: ActorContext
    execution_id: UUID
    reason: str


@dataclass(frozen=True, slots=True)
class TimeoutExecutionCommand:
    """Input for recording an execution timeout."""

    actor: ActorContext
    execution_id: UUID
    reason: str = "Execution timed out"


@dataclass(frozen=True, slots=True)
class ResolveRecoveryCommand:
    """Input for an authorized retry, cleanup, or abandonment decision."""

    actor: ActorContext
    execution_id: UUID
    decision: RecoveryDecision
    reason: str


@dataclass(frozen=True, slots=True)
class RequestApprovalCommand:
    """Input for a runtime approval or clarification request."""

    actor: ActorContext
    execution_id: UUID
    attempt: int
    operation: str
    self_approval_claimed: bool = False


@dataclass(frozen=True, slots=True)
class DecideApprovalCommand:
    """Input for an authorized human approval decision."""

    actor: ActorContext
    approval_id: UUID
    grant: bool
    reason: str


class ExecutionService:
    """Coordinate execution acceptance, reporting, recovery, and approvals."""

    def __init__(
        self,
        executions: ExecutionStore,
        approvals: ApprovalStore,
        outbox: OutboxStore,
        inbox: InboxStore,
        audit: AuditService,
        eligibility: ProjectEligibilityPort,
        authorizer: ExecutionAuthorizer | None = None,
    ) -> None:
        self._executions = executions
        self._approvals = approvals
        self._outbox = outbox
        self._inbox = inbox
        self._audit = audit
        self._eligibility = eligibility
        self._authorizer = authorizer or DenyAllExecutionAuthorizer()

    def request_execution(self, command: RequestExecutionCommand) -> Execution:
        actor = _require_actor(command.actor)
        correlation_id = command.correlation_id or new_uuid7()
        decision = self._authorize(
            actor=actor,
            project_id=command.project_id,
            operation=ExecutionOperation.REQUEST,
            target=str(command.project_id),
            entity_id=command.project_id,
            audit_action=EXECUTION_ACCEPTANCE_ACTION,
            correlation_id=correlation_id,
            requested_capabilities=command.requested_capabilities,
        )
        eligibility = self._eligibility.execution_eligibility(command.project_id)
        if not eligibility.accepts_new_executions:
            self._audit_decision(
                actor,
                command.project_id,
                EXECUTION_ACCEPTANCE_ACTION,
                AuditOutcome.DENIED,
                correlation_id,
                reason="project ineligible",
                lifecycle=eligibility.lifecycle.value,
                operation=ExecutionOperation.REQUEST.value,
                target=str(command.project_id),
            )
            self._executions.commit()
            raise ExecutionNotEligibleError(
                command.project_id,
                f"lifecycle={eligibility.lifecycle.value}, "
                f"primary={eligibility.has_primary_repository}",
            )

        assert eligibility.primary_repository_id is not None
        assert eligibility.primary_association_id is not None

        contract = ExecutionContract(
            execution_id=new_uuid7(),
            project_id=command.project_id,
            repository_id=eligibility.primary_repository_id,
            association_id=eligibility.primary_association_id,
            workspace_reference=command.workspace_reference,
            specification_reference=command.specification_reference,
            objective=command.objective,
            requested_operation=command.requested_operation,
            authorized_capabilities=command.requested_capabilities
            & decision.authorized_capabilities,
            timeout_seconds=command.timeout_seconds,
            approval_requirements=command.approval_requirements,
            correlation_id=correlation_id,
            requesting_actor=actor,
        )
        execution = Execution(contract=contract)
        execution = execution.transition_to(ExecutionState.AUTHORIZED)
        now = _now()
        message = self._dispatch_message(execution, actor, now)
        try:
            self._executions.add_execution(execution)
            self._executions.add_session(
                ExecutionSession(
                    execution_id=execution.id,
                    attempt=execution.attempt,
                    state=execution.state,
                )
            )
            self._outbox.add(OutboxRecord(message=message))
            self._audit_decision(
                actor,
                execution.id,
                EXECUTION_ACCEPTANCE_ACTION,
                AuditOutcome.SUCCESS,
                correlation_id,
                lifecycle=eligibility.lifecycle.value,
            )
            self._executions.commit()
        except Exception:
            self._executions.rollback()
            raise
        return execution

    def report_event(self, command: ReportExecutionEventCommand) -> Execution:
        actor, execution, platform_event = self._prepare_event(command)
        if self._inbox.contains(command.message_id, "execution-events"):
            return execution

        try:
            updated = self._apply_prepared_event(command, actor, execution, platform_event)
            recorded = self._inbox.record(
                record=_inbox_record(command.message_id, "execution-events")
            )
            if not recorded:
                self._executions.rollback()
                return self._load(execution.id)
            self._executions.commit()
        except Exception:
            self._executions.rollback()
            raise
        return updated

    def apply_event(self, command: ReportExecutionEventCommand) -> Execution:
        """Apply the event without recording Inbox or committing the transaction."""
        actor, execution, platform_event = self._prepare_event(command, commit_denial=False)
        return self._apply_prepared_event(command, actor, execution, platform_event)

    def _prepare_event(
        self,
        command: ReportExecutionEventCommand,
        *,
        commit_denial: bool = True,
    ) -> tuple[ActorContext, Execution, PlatformEventType | None]:
        actor = _require_actor(command.actor)
        execution = self._load(command.execution_id)
        if execution.attempt != command.attempt:
            raise InvalidExecutionIdentityError("attempt does not match the execution")
        if command.correlation_id != execution.contract.correlation_id:
            raise InvalidExecutionIdentityError("correlation does not match the execution")
        self._authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=ExecutionOperation.REPORT,
            target=str(execution.id),
            entity_id=execution.id,
            audit_action=EXECUTION_TRANSITION_ACTION,
            correlation_id=execution.contract.correlation_id,
            commit_denial=commit_denial,
        )
        platform_event = self._resolve_platform_event(command.event_name)
        if platform_event is not None and command.sequence <= 0:
            raise MissingExecutionEventSequenceError(command.event_name)
        return actor, execution, platform_event

    def _apply_prepared_event(
        self,
        command: ReportExecutionEventCommand,
        actor: ActorContext,
        execution: Execution,
        platform_event: PlatformEventType | None,
    ) -> Execution:
        if platform_event is None:
            return self._record_diagnostic(execution, command, command.event_name)

        if self._is_stale(execution, command.sequence):
            return self._record_diagnostic(execution, command, platform_event.value)

        target = state_for_event(platform_event)
        updated = execution.transition_to(
            target,
            now=_now(),
            failure_reason=_failure_reason(platform_event, command.payload),
        )
        self._executions.save_execution(updated)
        self._executions.add_event(
            ExecutionEvent(
                execution_id=execution.id,
                attempt=execution.attempt,
                event_type=platform_event.value,
                payload=dict(command.payload),
                sequence=command.sequence,
            )
        )
        self._sync_session(updated)
        self._audit_decision(
            actor,
            execution.id,
            EXECUTION_TRANSITION_ACTION,
            AuditOutcome.SUCCESS,
            execution.contract.correlation_id,
            from_state=execution.state.value,
            to_state=updated.state.value,
            attempt=updated.attempt,
        )
        return updated

    def resume_execution(self, execution_id: UUID) -> Execution:
        """Reconstruct an execution from persistence after a restart."""
        return self._load(execution_id)

    def cancel(self, command: CancelExecutionCommand) -> Execution:
        actor = _require_actor(command.actor)
        execution = self._load(command.execution_id)
        self._authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=ExecutionOperation.CANCEL,
            target=str(execution.id),
            entity_id=execution.id,
            audit_action=EXECUTION_TRANSITION_ACTION,
            correlation_id=execution.contract.correlation_id,
        )
        updated = execution.cancel(command.reason, now=_now())
        try:
            self._executions.save_execution(updated)
            self._executions.add_event(
                ExecutionEvent(
                    execution_id=execution.id,
                    attempt=execution.attempt,
                    event_type=PlatformEventType.CANCELLED.value,
                    payload={"reason": command.reason},
                )
            )
            self._sync_session(updated)
            self._audit_decision(
                actor,
                execution.id,
                EXECUTION_TRANSITION_ACTION,
                AuditOutcome.SUCCESS,
                execution.contract.correlation_id,
                from_state=execution.state.value,
                to_state=updated.state.value,
                reason=command.reason,
            )
            self._executions.commit()
        except Exception:
            self._executions.rollback()
            raise
        return updated

    def record_timeout(self, command: TimeoutExecutionCommand) -> Execution:
        actor = _require_actor(command.actor)
        execution = self._load(command.execution_id)
        self._authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=ExecutionOperation.TIMEOUT,
            target=str(execution.id),
            entity_id=execution.id,
            audit_action=EXECUTION_TRANSITION_ACTION,
            correlation_id=execution.contract.correlation_id,
        )
        updated = execution.interrupt(command.reason, now=_now())
        try:
            self._executions.save_execution(updated)
            self._executions.add_event(
                ExecutionEvent(
                    execution_id=execution.id,
                    attempt=execution.attempt,
                    event_type=PlatformEventType.TIMED_OUT.value,
                    payload={"reason": command.reason},
                )
            )
            self._sync_session(updated)
            self._audit_decision(
                actor,
                execution.id,
                EXECUTION_TRANSITION_ACTION,
                AuditOutcome.SUCCESS,
                execution.contract.correlation_id,
                from_state=execution.state.value,
                to_state=updated.state.value,
                reason=command.reason,
            )
            self._executions.commit()
        except Exception:
            self._executions.rollback()
            raise
        return updated

    def resolve_recovery(self, command: ResolveRecoveryCommand) -> Execution:
        actor = _require_actor(command.actor)
        execution = self._load(command.execution_id)
        self._authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=ExecutionOperation.RECOVERY,
            target=str(execution.id),
            entity_id=execution.id,
            audit_action=EXECUTION_RECOVERY_ACTION,
            correlation_id=execution.contract.correlation_id,
        )
        updated = execution.resolve_recovery(command.decision, now=_now())
        try:
            self._executions.save_execution(updated)
            self._sync_session(updated)
            if command.decision is RecoveryDecision.RETRY:
                self._outbox.add(
                    OutboxRecord(message=self._dispatch_message(updated, actor, _now()))
                )
            self._audit_decision(
                actor,
                execution.id,
                EXECUTION_RECOVERY_ACTION,
                AuditOutcome.SUCCESS,
                execution.contract.correlation_id,
                decision=command.decision.value,
                reason=command.reason,
                attempt=updated.attempt,
            )
            self._executions.commit()
        except Exception:
            self._executions.rollback()
            raise
        return updated

    def request_approval(self, command: RequestApprovalCommand) -> ApprovalRequest:
        actor = _require_actor(command.actor)
        execution = self._executions.get_execution(command.execution_id)
        if execution is None:
            self._audit_decision(
                actor,
                command.execution_id,
                EXECUTION_APPROVAL_ACTION,
                AuditOutcome.DENIED,
                None,
                reason="uncorrelated approval request",
            )
            self._executions.commit()
            raise ExecutionNotFoundError(command.execution_id)
        if execution.attempt != command.attempt:
            raise InvalidExecutionIdentityError("attempt does not match the execution")
        self._authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=ExecutionOperation.APPROVAL_REQUEST,
            target=str(execution.id),
            entity_id=execution.id,
            audit_action=EXECUTION_APPROVAL_ACTION,
            correlation_id=execution.contract.correlation_id,
        )
        approval = ApprovalRequest(
            execution_id=execution.id,
            attempt=execution.attempt,
            operation=command.operation,
            requested_by=actor,
            self_approval_claimed=command.self_approval_claimed,
        )
        try:
            self._approvals.add(approval)
            self._audit_decision(
                actor,
                execution.id,
                EXECUTION_APPROVAL_ACTION,
                AuditOutcome.SUCCESS,
                execution.contract.correlation_id,
                approval_id=str(approval.id),
                operation=command.operation,
                request_only=True,
            )
            self._executions.commit()
        except Exception:
            self._executions.rollback()
            raise
        return approval

    def decide_approval(self, command: DecideApprovalCommand) -> ApprovalRequest:
        actor = _require_actor(command.actor)
        approval = self._approvals.get(command.approval_id)
        if approval is None:
            raise ApprovalNotFoundError(command.approval_id)
        if actor.actor_id == approval.requested_by.actor_id:
            self._audit_decision(
                actor,
                approval.execution_id,
                EXECUTION_APPROVAL_ACTION,
                AuditOutcome.DENIED,
                None,
                approval_id=str(approval.id),
                reason="self-approval",
            )
            self._executions.commit()
            raise SelfApprovalError(actor.actor_id)
        if actor.actor_type is not ActorType.HUMAN:
            self._record_authorization_denial(
                actor=actor,
                entity_id=approval.execution_id,
                audit_action=EXECUTION_APPROVAL_ACTION,
                correlation_id=None,
                operation=ExecutionOperation.APPROVAL_DECIDE,
                target=str(approval.id),
                reason="approval decision requires a human actor",
            )
            raise InvalidActorContextError("approval decisions require a human actor")

        execution = self._load(approval.execution_id)
        self._authorize(
            actor=actor,
            project_id=execution.project_id,
            operation=ExecutionOperation.APPROVAL_DECIDE,
            target=str(approval.id),
            entity_id=execution.id,
            audit_action=EXECUTION_APPROVAL_ACTION,
            correlation_id=execution.contract.correlation_id,
        )
        decided = (
            approval.grant(actor, command.reason, now=_now())
            if command.grant
            else approval.reject(actor, command.reason, now=_now())
        )
        try:
            self._approvals.save(decided)
            self._audit_decision(
                actor,
                approval.execution_id,
                EXECUTION_APPROVAL_ACTION,
                AuditOutcome.SUCCESS,
                None,
                approval_id=str(approval.id),
                approval_outcome=decided.status.value,
                reason=command.reason,
            )
            self._executions.commit()
        except Exception:
            self._executions.rollback()
            raise
        return decided

    def _record_diagnostic(
        self,
        execution: Execution,
        command: ReportExecutionEventCommand,
        event_type: str,
    ) -> Execution:
        payload = dict(command.payload)
        if command.sequence > 0:
            payload.setdefault("sequence", command.sequence)
        self._executions.add_event(
            ExecutionEvent(
                execution_id=execution.id,
                attempt=execution.attempt,
                event_type=event_type,
                payload=payload,
                diagnostic=True,
                sequence=0,
            )
        )
        return execution

    def _authorize(
        self,
        *,
        actor: ActorContext,
        project_id: UUID,
        operation: ExecutionOperation,
        target: str,
        entity_id: object,
        audit_action: str,
        correlation_id: UUID | None,
        requested_capabilities: frozenset[str] = frozenset(),
        commit_denial: bool = True,
    ) -> ExecutionAuthorizationDecision:
        decision = self._authorizer.authorize(
            actor=actor,
            project_id=project_id,
            operation=operation,
            target=target,
            requested_capabilities=requested_capabilities,
            correlation_id=correlation_id,
        )
        if decision is None or not decision.covers(
            actor, project_id, operation, target, now=_now()
        ):
            self._record_authorization_denial(
                actor=actor,
                entity_id=entity_id,
                audit_action=audit_action,
                correlation_id=correlation_id,
                operation=operation,
                target=target,
                reason="missing or mismatched trusted decision",
                commit=commit_denial,
            )
            raise ExecutionAuthorizationDeniedError(actor.actor_id, operation, target)

        denied = requested_capabilities - decision.authorized_capabilities
        if denied:
            self._record_authorization_denial(
                actor=actor,
                entity_id=entity_id,
                audit_action=audit_action,
                correlation_id=correlation_id,
                operation=operation,
                target=target,
                reason="capability denied",
                capabilities=sorted(denied),
                commit=commit_denial,
            )
            raise CapabilityDeniedError(denied)
        return decision

    def _record_authorization_denial(
        self,
        *,
        actor: ActorContext,
        entity_id: object,
        audit_action: str,
        correlation_id: UUID | None,
        operation: ExecutionOperation,
        target: str,
        reason: str,
        commit: bool = True,
        **metadata: object,
    ) -> None:
        try:
            self._audit_decision(
                actor,
                entity_id,
                operation.value,
                AuditOutcome.DENIED,
                correlation_id,
                audit_action=audit_action,
                operation=operation.value,
                target=target,
                reason=reason,
                **metadata,
            )
            if commit:
                self._executions.commit()
        except Exception:
            if commit:
                self._executions.rollback()
            raise

    def _dispatch_message(
        self, execution: Execution, actor: ActorContext, now: datetime
    ) -> OperationEnvelope:
        envelope = DispatchEnvelope.from_execution(execution)
        return new_envelope(
            message_type="execution.requested",
            producer="control-plane",
            payload=envelope.to_mapping(),
            actor_context=actor,
            kind=MessageKind.COMMAND,
            correlation_id=execution.contract.correlation_id,
            execution_id=execution.id,
            project_id=execution.project_id,
            repository_id=execution.repository_id,
        )

    def _resolve_platform_event(self, name: str) -> PlatformEventType | None:
        try:
            return PlatformEventType(name)
        except ValueError:
            return map_runtime_event(name)

    def _is_stale(self, execution: Execution, sequence: int) -> bool:
        if sequence <= 0:
            return False
        events = self._executions.events_for_execution(execution.id)
        latest = max(
            (event.sequence for event in events if event.attempt == execution.attempt),
            default=0,
        )
        return sequence <= latest

    def _sync_session(self, execution: Execution) -> None:
        sessions = self._executions.sessions_for_execution(execution.id)
        current = next(
            (session for session in sessions if session.attempt == execution.attempt),
            None,
        )
        if current is None:
            self._executions.add_session(
                ExecutionSession(
                    execution_id=execution.id,
                    attempt=execution.attempt,
                    state=execution.state,
                )
            )
        elif current.state is not execution.state:
            self._executions.save_session(
                replace(current, state=execution.state, updated_at=_now())
            )

    def _load(self, execution_id: UUID) -> Execution:
        execution = self._executions.get_execution(execution_id)
        if execution is None:
            raise ExecutionNotFoundError(execution_id)
        return execution

    def _audit_decision(
        self,
        actor: ActorContext,
        entity_id: object,
        action: str,
        outcome: AuditOutcome,
        correlation_id: UUID | None,
        **metadata: object,
    ) -> None:
        self._audit.record(
            AuditEvent(
                entity_type="execution",
                entity_id=str(entity_id),
                action=action,
                actor=actor,
                correlation_id=correlation_id or new_uuid7(),
                outcome=outcome,
                metadata=metadata,
            )
        )


def _failure_reason(event: PlatformEventType, payload: Mapping[str, object]) -> str | None:
    if event in {PlatformEventType.FAILED, PlatformEventType.REJECTED, PlatformEventType.TIMED_OUT}:
        reason = payload.get("reason")
        return reason if isinstance(reason, str) else event.value
    return None


def _inbox_record(message_id: UUID, consumer: str) -> InboxRecord:
    return InboxRecord(message_id=message_id, consumer=consumer)
