"""Reliable messaging use cases: Outbox, Inbox, reconciliation, observability."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from specductor.application.audit import AuditService
from specductor.application.authorization import DenyAllExecutionAuthorizer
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
from specductor.domain.execution import ExecutionState, is_terminal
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


@dataclass(frozen=True, slots=True)
class PublicationReport:
    """The result of one Outbox publication pass."""

    published: tuple[UUID, ...] = ()
    failed: tuple[UUID, ...] = ()
    dead_lettered: tuple[UUID, ...] = ()
    skipped: tuple[UUID, ...] = ()


class MessagingSecurityPolicy(Protocol):
    """Producer and consumer authorization checks for the messaging layer."""

    def can_publish(
        self, identity: ServiceIdentity | None, message: OperationEnvelope
    ) -> bool:
        """Return whether the authenticated service may publish the message."""

    def can_consume(
        self, identity: ServiceIdentity | None, message: OperationEnvelope
    ) -> bool:
        """Return whether the authenticated service may process the message."""


class DenyAllMessagingPolicy:
    """Fail-closed messaging policy used when no trusted policy is configured."""

    def can_publish(
        self, identity: ServiceIdentity | None, message: OperationEnvelope
    ) -> bool:
        return False

    def can_consume(
        self, identity: ServiceIdentity | None, message: OperationEnvelope
    ) -> bool:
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

    def can_publish(
        self, identity: ServiceIdentity | None, message: OperationEnvelope
    ) -> bool:
        if identity is None or not identity.allows(MESSAGING_PUBLISH_OPERATION):
            return False
        allowed = self._publishers.get(identity.service_id)
        return allowed is not None and message.message_type in allowed

    def can_consume(
        self, identity: ServiceIdentity | None, message: OperationEnvelope
    ) -> bool:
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
                    last_error=str(error),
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
                self._inbox.record(
                    InboxRecord(
                        message_id=message.message_id,
                        consumer=f"{consumer}:unsupported-schema",
                    )
                )
                self._inbox.commit()
                self._broker.reject(delivery, requeue=False)
                processed.append(delivery)
                continue
            if not self._security.can_consume(self._consumer, message):
                self._inbox.record(
                    InboxRecord(
                        message_id=message.message_id,
                        consumer=f"{consumer}:unauthorized",
                    )
                )
                self._inbox.commit()
                self._broker.reject(delivery, requeue=False)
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


@dataclass(frozen=True, slots=True)
class ReconciliationReport:
    """The outcome of reconciling persisted state with messaging state."""

    undispatched_executions: tuple[UUID, ...] = ()
    stale_executions: tuple[UUID, ...] = ()
    missing_responses: tuple[UUID, ...] = ()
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
    ) -> None:
        self._executions = executions
        self._outbox = outbox
        self._inbox = inbox
        self._stale_after = stale_after_seconds
        self._authorizer = authorizer or DenyAllExecutionAuthorizer()
        self._audit = audit

    def reconcile(
        self,
        actor: ActorContext,
        project_id: UUID,
        now: datetime | None = None,
    ) -> ReconciliationReport:
        """Report one project's undispatched, stale, and missing-response state."""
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
        records = [
            record
            for record in self._outbox.list_all()
            if record.message.project_id == project_id
        ]
        pending = tuple(
            record.message_id
            for record in records
            if record.status in {OutboxStatus.PENDING, OutboxStatus.FAILED}
        )
        dead_lettered = tuple(
            record.message_id for record in records if record.status is OutboxStatus.DEAD_LETTERED
        )
        dispatched: set[UUID] = {
            record.message.execution_id
            for record in records
            if record.message.execution_id is not None and record.status is OutboxStatus.PUBLISHED
        }
        authorized = [
            execution
            for execution in self._executions.list_executions({ExecutionState.AUTHORIZED})
            if execution.project_id == project_id
        ]
        undispatched = tuple(
            execution.id for execution in authorized if execution.id not in dispatched
        )
        active_states = {
            state
            for state in ExecutionState
            if not is_terminal(state) and state is not ExecutionState.INTERRUPTED
        }
        stale = tuple(
            execution.id
            for execution in self._executions.list_executions(active_states)
            if execution.project_id == project_id
            and current - execution.updated_at > timedelta(seconds=self._stale_after)
        )
        missing_responses = tuple(
            execution.id
            for execution in self._executions.list_executions(
                {ExecutionState.PROVISIONING, ExecutionState.RUNNING}
            )
            if execution.project_id == project_id
            and not self._executions.sessions_for_execution(execution.id)
        )
        return ReconciliationReport(
            undispatched_executions=undispatched,
            stale_executions=stale,
            missing_responses=missing_responses,
            pending_outbox=pending,
            dead_lettered_outbox=dead_lettered,
            processed_inbox=self._inbox.count(),
        )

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
