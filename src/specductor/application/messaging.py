"""Reliable messaging use cases: Outbox, Inbox, reconciliation, observability."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from specductor.application.audit import AuditService
from specductor.application.authorization import DenyAllExecutionAuthorizer
from specductor.application.execution import TimeoutEvaluationReport
from specductor.application.ports import (
    BrokerDelivery,
    ExecutionAuthorizer,
    ExecutionStore,
    InboxStore,
    MessageBroker,
    OutboxStore,
)
from specductor.domain.actor import ActorContext
from specductor.domain.audit import AuditEvent, AuditOutcome
from specductor.domain.authorization import ExecutionOperation
from specductor.domain.errors import ExecutionAuthorizationDeniedError
from specductor.domain.execution import Execution, ExecutionSession, ExecutionState, is_terminal
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    MESSAGING_PUBLISH_OPERATION,
    ServiceIdentity,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import (
    InboxRecord,
    MessageKind,
    OperationEnvelope,
    OutboxRecord,
    OutboxStatus,
    new_envelope,
)
from specductor.domain.redaction import redact_text


@dataclass(frozen=True, slots=True)
class PublicationReport:
    """The result of one Outbox publication pass."""

    published: tuple[UUID, ...] = ()
    failed: tuple[UUID, ...] = ()
    dead_lettered: tuple[UUID, ...] = ()
    skipped: tuple[UUID, ...] = ()


class MessagingSecurityPolicy(Protocol):
    """Producer and consumer authorization checks for the messaging layer."""

    def can_publish(self, identity: ServiceIdentity | None, message: OperationEnvelope) -> bool:
        """Return whether the authenticated service may publish the message."""

    def can_consume(self, identity: ServiceIdentity | None, message: OperationEnvelope) -> bool:
        """Return whether the authenticated service may process the message."""


class TimeoutEvaluator(Protocol):
    """Control Plane timeout evaluation used by reconciliation."""

    def evaluate_timeouts(
        self,
        actor: ActorContext,
        project_id: UUID,
        now: datetime | None = None,
    ) -> TimeoutEvaluationReport:
        """Evaluate persisted deadlines and record timeout outcomes."""


class DenyAllMessagingPolicy:
    """Fail-closed messaging policy used when no trusted policy is configured."""

    def can_publish(self, identity: ServiceIdentity | None, message: OperationEnvelope) -> bool:
        return False

    def can_consume(self, identity: ServiceIdentity | None, message: OperationEnvelope) -> bool:
        return False


class AllowListMessagingPolicy:
    """A least-privilege allow-list policy for authenticated services.

    Authorization is based on the authenticated :class:`ServiceIdentity` and
    the message type, never on a producer or actor claim inside the envelope.
    Wildcard permissions are intentionally unsupported.
    """

    def __init__(
        self,
        publishers: Mapping[str, frozenset[str]],
        consumers: Mapping[str, frozenset[str]] | None = None,
    ) -> None:
        self._publishers = dict(publishers)
        self._consumers = dict(consumers or {})

    def can_publish(self, identity: ServiceIdentity | None, message: OperationEnvelope) -> bool:
        if identity is None or not identity.allows(MESSAGING_PUBLISH_OPERATION):
            return False
        allowed = self._publishers.get(identity.service_id)
        return allowed is not None and message.message_type in allowed

    def can_consume(self, identity: ServiceIdentity | None, message: OperationEnvelope) -> bool:
        if identity is None or not identity.allows(MESSAGING_CONSUME_OPERATION):
            return False
        allowed = self._consumers.get(identity.service_id)
        return allowed is not None and message.message_type in allowed


TrustedServiceMessagingPolicy = AllowListMessagingPolicy


class OutboxPublisher:
    """Publish committed Outbox records after broker confirmation."""

    def __init__(
        self,
        outbox: OutboxStore,
        broker: MessageBroker,
        *,
        max_attempts: int = 5,
        retry_delay_seconds: int = 1,
        security: MessagingSecurityPolicy | None = None,
        publisher: ServiceIdentity | None = None,
    ) -> None:
        self._outbox = outbox
        self._broker = broker
        self._max_attempts = max_attempts
        self._retry_delay = retry_delay_seconds
        self._security = security or DenyAllMessagingPolicy()
        self._publisher = publisher

    def publish_pending(self, limit: int = 100) -> PublicationReport:
        """Publish pending or retryable records, marking success after confirmation."""
        now = datetime.now(UTC)
        published: list[UUID] = []
        failed: list[UUID] = []
        dead_lettered: list[UUID] = []
        skipped: list[UUID] = []
        for record in self._outbox.pending(now, limit):
            if not record.message.supported:
                updated = replace(
                    record,
                    status=OutboxStatus.DEAD_LETTERED,
                    attempts=record.attempts + 1,
                    last_error="unsupported major schema version",
                )
                self._outbox.save(updated)
                dead_lettered.append(record.message_id)
                continue
            if not self._security.can_publish(self._publisher, record.message):
                updated = replace(
                    record,
                    status=OutboxStatus.DEAD_LETTERED,
                    attempts=record.attempts + 1,
                    last_error="producer is not authorized to publish",
                )
                self._outbox.save(updated)
                dead_lettered.append(record.message_id)
                continue
            try:
                self._broker.publish(record.message)
            except Exception as error:
                attempts = record.attempts + 1
                exhausted = attempts >= self._max_attempts
                updated = replace(
                    record,
                    status=OutboxStatus.DEAD_LETTERED if exhausted else OutboxStatus.FAILED,
                    attempts=attempts,
                    last_error=redact_text(str(error)),
                    next_attempt_at=None
                    if exhausted
                    else now + timedelta(seconds=self._retry_delay * attempts),
                )
                self._outbox.save(updated)
                if exhausted:
                    dead_lettered.append(record.message_id)
                else:
                    failed.append(record.message_id)
            else:
                self._outbox.save(
                    replace(
                        record,
                        status=OutboxStatus.PUBLISHED,
                        attempts=record.attempts + 1,
                        published_at=datetime.now(UTC),
                        next_attempt_at=None,
                    )
                )
                published.append(record.message_id)
        if not (published or failed or dead_lettered or skipped):
            return PublicationReport()
        self._outbox.commit()
        return PublicationReport(
            published=tuple(published),
            failed=tuple(failed),
            dead_lettered=tuple(dead_lettered),
            skipped=tuple(skipped),
        )


class InboxProcessor:
    """Process broker deliveries idempotently with the Transactional Inbox."""

    def __init__(
        self,
        inbox: InboxStore,
        broker: MessageBroker,
        *,
        max_attempts: int = 5,
        security: MessagingSecurityPolicy | None = None,
        consumer: ServiceIdentity | None = None,
    ) -> None:
        self._inbox = inbox
        self._broker = broker
        self._max_attempts = max_attempts
        self._security = security or DenyAllMessagingPolicy()
        self._consumer = consumer

    def consume(
        self,
        queue: str,
        consumer: str,
        handler: Callable[[OperationEnvelope], None],
        *,
        limit: int = 1,
    ) -> Sequence[BrokerDelivery]:
        """Consume deliveries, apply the handler, then acknowledge after commit."""
        processed: list[BrokerDelivery] = []
        for delivery in self._broker.consume(queue, limit):
            message = delivery.message
            if not message.supported:
                self._record_special_delivery(
                    delivery,
                    f"{consumer}:unsupported-schema",
                )
                processed.append(delivery)
                continue
            if not self._security.can_consume(self._consumer, message):
                self._record_special_delivery(
                    delivery,
                    f"{consumer}:unauthorized",
                )
                processed.append(delivery)
                continue
            if self._inbox.contains(message.message_id, consumer):
                self._broker.acknowledge(delivery)
                processed.append(delivery)
                continue
            try:
                handler(message)
                recorded = self._inbox.record(
                    InboxRecord(message_id=message.message_id, consumer=consumer)
                )
                if not recorded:
                    self._inbox.rollback()
                    self._broker.acknowledge(delivery)
                    processed.append(delivery)
                    continue
                self._inbox.commit()
            except Exception:
                self._inbox.rollback()
                exhausted = delivery.attempts >= self._max_attempts
                self._broker.reject(delivery, requeue=not exhausted)
                processed.append(delivery)
                continue
            self._broker.acknowledge(delivery)
            processed.append(delivery)
        return processed

    def _record_special_delivery(
        self,
        delivery: BrokerDelivery,
        consumer: str,
    ) -> None:
        recorded = self._inbox.record(
            InboxRecord(
                message_id=delivery.message.message_id,
                consumer=consumer,
            )
        )
        self._inbox.commit()
        if recorded:
            self._broker.reject(delivery, requeue=False)
        else:
            self._broker.acknowledge(delivery)


DEFAULT_INBOX_RETENTION_SECONDS = 30 * 24 * 60 * 60
MINIMUM_INBOX_RETENTION_SECONDS = 24 * 60 * 60


@dataclass(frozen=True, slots=True)
class InboxRetentionPolicy:
    """Retain replay-protection records longer than any delivery retry window."""

    retention_seconds: int = DEFAULT_INBOX_RETENTION_SECONDS

    def __post_init__(self) -> None:
        if (
            not isinstance(self.retention_seconds, int)
            or self.retention_seconds < MINIMUM_INBOX_RETENTION_SECONDS
        ):
            raise ValueError(
                f"Inbox retention must be at least {MINIMUM_INBOX_RETENTION_SECONDS} seconds"
            )

    def cutoff(self, now: datetime) -> datetime:
        """Return the oldest Inbox processed time that remains protected."""
        return now - timedelta(seconds=self.retention_seconds)


class InboxCleanupService:
    """Remove only Inbox records older than the configured retention window."""

    def __init__(
        self,
        inbox: InboxStore,
        policy: InboxRetentionPolicy | None = None,
    ) -> None:
        self._inbox = inbox
        self._policy = policy or InboxRetentionPolicy()

    def cleanup(self, now: datetime | None = None) -> int:
        """Delete expired Inbox records and return the number removed."""
        cutoff = self._policy.cutoff(now or datetime.now(UTC))
        try:
            removed = self._inbox.cleanup_processed(cutoff)
            self._inbox.commit()
        except Exception:
            self._inbox.rollback()
            raise
        return removed


@dataclass(frozen=True, slots=True)
class ReconciliationReport:
    """The outcome of reconciling persisted state with messaging state."""

    undispatched_executions: tuple[UUID, ...] = ()
    unacknowledged_commands: tuple[UUID, ...] = ()
    stale_executions: tuple[UUID, ...] = ()
    missing_responses: tuple[UUID, ...] = ()
    uncertain_executions: tuple[UUID, ...] = ()
    recovery_required: tuple[UUID, ...] = ()
    retry_required: tuple[UUID, ...] = ()
    manual_intervention: tuple[UUID, ...] = ()
    timed_out: tuple[UUID, ...] = ()
    pending_outbox: tuple[UUID, ...] = ()
    dead_lettered_outbox: tuple[UUID, ...] = ()
    processed_inbox: int = 0


class ReconciliationService:
    """Identify gaps between persisted execution state and messaging state."""

    def __init__(
        self,
        executions: ExecutionStore,
        outbox: OutboxStore,
        inbox: InboxStore,
        *,
        stale_after_seconds: int = 900,
        authorizer: ExecutionAuthorizer | None = None,
        audit: AuditService | None = None,
        timeouts: TimeoutEvaluator | None = None,
    ) -> None:
        self._executions = executions
        self._outbox = outbox
        self._inbox = inbox
        self._stale_after = stale_after_seconds
        self._authorizer = authorizer or DenyAllExecutionAuthorizer()
        self._audit = audit
        self._timeouts = timeouts

    def reconcile(
        self,
        actor: ActorContext,
        project_id: UUID,
        now: datetime | None = None,
    ) -> ReconciliationReport:
        """Report one project's execution, command, and runtime-response gaps."""
        target = str(project_id)
        try:
            decision = self._authorizer.authorize(
                actor=actor,
                project_id=project_id,
                operation=ExecutionOperation.RECONCILE,
                target=target,
            )
        except Exception:
            decision = None
        if decision is None or not decision.covers(
            actor, project_id, ExecutionOperation.RECONCILE, target
        ):
            self._audit_reconciliation_denial(actor, project_id, target)
            raise ExecutionAuthorizationDeniedError(
                actor.actor_id, ExecutionOperation.RECONCILE, target
            )

        current = now or datetime.now(UTC)
        timed_out: tuple[UUID, ...] = ()
        if self._timeouts is not None:
            timed_out = self._timeouts.evaluate_timeouts(actor, project_id, now=current).interrupted

        records = [
            record for record in self._outbox.list_all() if record.message.project_id == project_id
        ]
        pending = tuple(
            record.message_id
            for record in records
            if record.status in {OutboxStatus.PENDING, OutboxStatus.FAILED}
        )
        dead_lettered = tuple(
            record.message_id for record in records if record.status is OutboxStatus.DEAD_LETTERED
        )
        dead_lettered_executions = {
            record.message.execution_id
            for record in records
            if record.status is OutboxStatus.DEAD_LETTERED
            and record.message.execution_id is not None
        }
        published_execution_commands = {
            record.message.execution_id
            for record in records
            if record.message.message_type == "execution.requested"
            and record.status is OutboxStatus.PUBLISHED
            and record.message.execution_id is not None
        }
        executions = [
            execution
            for execution in self._executions.list_executions(set(ExecutionState))
            if execution.project_id == project_id
        ]
        sessions_by_execution = {
            execution.id: self._executions.sessions_for_execution(execution.id)
            for execution in executions
        }
        active_states = {
            state
            for state in ExecutionState
            if not is_terminal(state) and state is not ExecutionState.INTERRUPTED
        }
        undispatched = tuple(
            execution.id
            for execution in executions
            if execution.state is ExecutionState.AUTHORIZED
            and execution.id not in published_execution_commands
        )
        unacknowledged = tuple(
            execution.id
            for execution in executions
            if execution.state is ExecutionState.AUTHORIZED
            and execution.id in published_execution_commands
            and self._expected_response_expired(
                execution,
                sessions_by_execution.get(execution.id, ()),
                current,
            )
            and not self._has_runtime_reference(sessions_by_execution.get(execution.id, ()))
        )
        stale = tuple(
            execution.id
            for execution in executions
            if execution.state in active_states
            and current - execution.updated_at > timedelta(seconds=self._stale_after)
        )
        missing_responses = tuple(
            execution.id
            for execution in executions
            if execution.state in active_states
            and self._expected_response_expired(
                execution,
                sessions_by_execution.get(execution.id, ()),
                current,
            )
        )
        uncertain = tuple(
            execution.id
            for execution in executions
            if (
                execution.cancellation_requested_at is not None
                and execution.cancellation_observed_at is None
                and current - execution.cancellation_requested_at
                > timedelta(seconds=self._stale_after)
            )
            or execution.id in dead_lettered_executions
        )
        recovery_required = tuple(
            execution.id
            for execution in executions
            if execution.state is ExecutionState.INTERRUPTED
        )
        retry_required = tuple(dict.fromkeys((*undispatched, *unacknowledged, *missing_responses)))
        manual_intervention = tuple(dict.fromkeys((*uncertain, *stale, *dead_lettered_executions)))
        return ReconciliationReport(
            undispatched_executions=undispatched,
            unacknowledged_commands=unacknowledged,
            stale_executions=stale,
            missing_responses=missing_responses,
            uncertain_executions=uncertain,
            recovery_required=recovery_required,
            retry_required=retry_required,
            manual_intervention=manual_intervention,
            timed_out=timed_out,
            pending_outbox=pending,
            dead_lettered_outbox=dead_lettered,
            processed_inbox=self._inbox.count(),
        )

    def _expected_response_expired(
        self,
        execution: Execution,
        sessions: Sequence[ExecutionSession],
        current: datetime,
    ) -> bool:
        session = next(
            (item for item in sessions if item.attempt == execution.attempt),
            None,
        )
        return (
            session is None
            and execution.state
            in {ExecutionState.AUTHORIZED, ExecutionState.PROVISIONING, ExecutionState.RUNNING}
        ) or (
            session is not None
            and session.expected_response_by is not None
            and session.expected_response_by <= current
        )

    def _has_runtime_reference(self, sessions: Sequence[ExecutionSession]) -> bool:
        return any(session.runtime_reference is not None for session in sessions)

    def _audit_reconciliation_denial(
        self, actor: ActorContext, project_id: UUID, target: str
    ) -> None:
        if self._audit is None:
            return
        self._audit.record(
            AuditEvent(
                entity_type="execution",
                entity_id=target,
                action=ExecutionOperation.RECONCILE.value,
                actor=actor,
                correlation_id=new_uuid7(),
                outcome=AuditOutcome.DENIED,
                metadata={"operation": ExecutionOperation.RECONCILE.value, "target": target},
            )
        )


class DurableHandoff:
    """Enqueue audit intents and post-commit obligations through the Outbox.

    The caller's unit of work owns the business state change and the Outbox
    record. Publication is at-least-once with idempotent handling; no end-to-end
    exactly-once guarantee is claimed.
    """

    def __init__(self, outbox: OutboxStore) -> None:
        self._outbox = outbox

    def enqueue_audit_event(self, event: AuditEvent) -> OutboxRecord:
        """Commit an audit intent alongside the state change that produced it."""
        record = OutboxRecord(
            message=new_envelope(
                message_type="audit.event",
                producer="audit-trail",
                payload={
                    "entity_type": event.entity_type,
                    "entity_id": event.entity_id,
                    "action": event.action,
                    "outcome": event.outcome.value,
                    "phase": event.phase.value,
                    "occurred_at": event.occurred_at.isoformat(),
                    "metadata": dict(event.metadata),
                },
                actor_context=event.actor,
                kind=MessageKind.EVENT,
                correlation_id=event.correlation_id,
            )
        )
        self._outbox.add(record)
        return record

    def enqueue_obligation(
        self,
        *,
        message_type: str,
        payload: Mapping[str, object],
        producer: str,
        actor_context: ActorContext | None,
        correlation_id: UUID | None,
        causation_id: UUID | None,
        execution_id: UUID | None,
        project_id: UUID | None,
        repository_id: UUID | None,
    ) -> OutboxRecord:
        """Commit a post-commit cleanup or revocation obligation."""
        record = OutboxRecord(
            message=new_envelope(
                message_type=message_type,
                producer=producer,
                payload=payload,
                actor_context=actor_context,
                kind=MessageKind.COMMAND,
                correlation_id=correlation_id,
                causation_id=causation_id,
                execution_id=execution_id,
                project_id=project_id,
                repository_id=repository_id,
            )
        )
        self._outbox.add(record)
        return record


@dataclass(frozen=True, slots=True)
class MessagingSnapshot:
    """Operational observability snapshot for the messaging layer."""

    broker_available: bool
    outbox_by_status: Mapping[str, int] = field(default_factory=dict)
    inbox_processed: int = 0
    dead_letter_volume: int = 0
    retry_count: int = 0


class MessagingObservability:
    """Expose broker, Outbox, Inbox, retry, and dead-letter visibility."""

    def __init__(
        self,
        outbox: OutboxStore,
        inbox: InboxStore,
        broker: MessageBroker,
    ) -> None:
        self._outbox = outbox
        self._inbox = inbox
        self._broker = broker

    def snapshot(self) -> MessagingSnapshot:
        """Return a current operational snapshot without exposing secrets."""
        records = self._outbox.list_all()
        counts: dict[str, int] = {}
        for record in records:
            counts[record.status.value] = counts.get(record.status.value, 0) + 1
        return MessagingSnapshot(
            broker_available=self._broker.is_available(),
            outbox_by_status=counts,
            inbox_processed=self._inbox.count(),
            dead_letter_volume=counts.get(OutboxStatus.DEAD_LETTERED.value, 0),
            retry_count=sum(record.attempts for record in records),
        )
