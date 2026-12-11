from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from specductor.application.audit import AuditService
from specductor.application.messaging import (
    AllowListMessagingPolicy,
    InboxCleanupService,
    InboxProcessor,
    InboxRetentionPolicy,
)
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import AuditEvent, AuditOutcome, AuditQuery
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    ServiceIdentity,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import InboxRecord, MessageKind, OperationEnvelope, new_envelope
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
from specductor.infrastructure.broker import InMemoryBroker
from specductor.infrastructure.messaging_repository import SqlAlchemyInboxStore


def actor() -> ActorContext:
    return ActorContext(
        actor_id="messaging-admin",
        actor_type=ActorType.SYSTEM,
        actor_source="control-plane",
        authorization_context="authz-messaging",
    )


def consumer() -> ServiceIdentity:
    return ServiceIdentity(
        service_id="execution-consumer",
        service_type="execution-consumer",
        permitted_operations=frozenset({MESSAGING_CONSUME_OPERATION}),
    )


def policy() -> AllowListMessagingPolicy:
    return AllowListMessagingPolicy(
        {},
        {consumer().service_id: frozenset({"execution.completed"})},
    )


def unsupported_message() -> OperationEnvelope:
    return OperationEnvelope(
        message_id=new_uuid7(),
        message_type="execution.completed",
        schema_version=2,
        occurred_at=datetime.now(UTC),
        producer="adapter",
        payload={"result": "ignored"},
        kind=MessageKind.EVENT,
    )


def unauthorized_message() -> OperationEnvelope:
    return new_envelope(
        message_type="execution.failed",
        producer="adapter",
        payload={"reason": "not authorized for this consumer"},
    )


def test_duplicate_supported_delivery_is_idempotent(
    session: Session,
) -> None:
    broker = InMemoryBroker()
    inbox = SqlAlchemyInboxStore(session)
    processor = InboxProcessor(inbox, broker, security=policy(), consumer=consumer())
    message = new_envelope(
        message_type="execution.completed",
        producer="adapter",
        payload={"result": "ok"},
    )
    calls: list[OperationEnvelope] = []
    broker.publish(message)

    processor.consume("specductor.execution.events", "events", calls.append)
    broker.publish(message)
    processor.consume("specductor.execution.events", "events", calls.append)

    assert [item.message_id for item in calls] == [message.message_id]
    assert inbox.count() == 1


def test_duplicate_unsupported_delivery_is_idempotent(
    session: Session,
) -> None:
    broker = InMemoryBroker()
    inbox = SqlAlchemyInboxStore(session)
    processor = InboxProcessor(inbox, broker, security=policy(), consumer=consumer())
    message = unsupported_message()
    calls: list[OperationEnvelope] = []
    broker.publish(message)

    processor.consume("specductor.execution.events", "events", calls.append)
    broker.publish(message)
    processor.consume("specductor.execution.events", "events", calls.append)

    assert calls == []
    assert inbox.count() == 1
    assert broker.dead_letter_count() == 1
    assert inbox.contains(message.message_id, "events:unsupported-schema")


def test_duplicate_unauthorized_delivery_is_idempotent_and_not_processed(
    session: Session,
) -> None:
    broker = InMemoryBroker()
    inbox = SqlAlchemyInboxStore(session)
    processor = InboxProcessor(inbox, broker, security=policy(), consumer=consumer())
    message = unauthorized_message()
    calls: list[OperationEnvelope] = []
    broker.publish(message)

    processor.consume("specductor.execution.events", "events", calls.append)
    broker.publish(message)
    processor.consume("specductor.execution.events", "events", calls.append)

    assert calls == []
    assert inbox.count() == 1
    assert broker.dead_letter_count() == 1
    assert inbox.contains(message.message_id, "events:unauthorized")


def test_inbox_cleanup_respects_retention_boundary_and_preserves_evidence(
    session: Session,
) -> None:
    inbox = SqlAlchemyInboxStore(session)
    audit_store = SqlAlchemyAuditStore(session)
    audit = AuditService(audit_store)
    now = datetime.now(UTC)
    old_id = new_uuid7()
    boundary_id = new_uuid7()
    fresh_id = new_uuid7()
    inbox.record(
        InboxRecord(
            message_id=old_id,
            consumer="events",
            processed_at=now - timedelta(days=2),
        )
    )
    inbox.record(
        InboxRecord(
            message_id=boundary_id,
            consumer="events",
            processed_at=now - timedelta(days=1),
        )
    )
    inbox.record(
        InboxRecord(
            message_id=fresh_id,
            consumer="events",
            processed_at=now - timedelta(hours=1),
        )
    )
    audit.record(
        AuditEvent(
            entity_type="execution",
            entity_id=str(new_uuid7()),
            action="execution.transition",
            actor=actor(),
            correlation_id=new_uuid7(),
            outcome=AuditOutcome.SUCCESS,
        )
    )
    session.commit()

    removed = InboxCleanupService(
        inbox,
        InboxRetentionPolicy(retention_seconds=24 * 60 * 60),
    ).cleanup(now=now)

    assert removed == 1
    assert not inbox.contains(old_id, "events")
    assert inbox.contains(boundary_id, "events")
    assert inbox.contains(fresh_id, "events")
    assert len(audit_store.query(AuditQuery(action="execution.transition"))) == 1


def test_inbox_retention_policy_rejects_too_short_window() -> None:
    with pytest.raises(ValueError):
        InboxRetentionPolicy(retention_seconds=60)
