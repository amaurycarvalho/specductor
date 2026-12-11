"""SQLAlchemy implementations of the Transactional Outbox and Inbox."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from specductor.domain.actor import ActorContext
from specductor.domain.messaging import (
    InboxRecord,
    MessageKind,
    OperationEnvelope,
    OutboxRecord,
    OutboxStatus,
)
from specductor.infrastructure.models import InboxMessageModel, OutboxMessageModel


class SqlAlchemyOutboxStore:
    """Persist durable publication obligations in the caller's transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def add(self, record: OutboxRecord) -> None:
        self._session.add(_to_outbox_model(record))
        self._session.flush()

    def save(self, record: OutboxRecord) -> None:
        model = self._session.get(OutboxMessageModel, record.message_id)
        if model is None:
            raise KeyError(f"outbox message not found: {record.message_id}")
        model.status = record.status.value
        model.attempts = record.attempts
        model.next_attempt_at = record.next_attempt_at
        model.last_error = record.last_error
        model.published_at = record.published_at
        model.updated_at = datetime.now(record.message.occurred_at.tzinfo)
        self._session.flush()

    def get(self, message_id: UUID) -> OutboxRecord | None:
        model = self._session.get(OutboxMessageModel, message_id)
        return None if model is None else _to_outbox_domain(model)

    def pending(self, now: datetime, limit: int = 100) -> Sequence[OutboxRecord]:
        statement = (
            select(OutboxMessageModel)
            .where(
                OutboxMessageModel.status.in_(
                    [OutboxStatus.PENDING.value, OutboxStatus.FAILED.value]
                ),
                (OutboxMessageModel.next_attempt_at.is_(None))
                | (OutboxMessageModel.next_attempt_at <= now),
            )
            .order_by(OutboxMessageModel.created_at, OutboxMessageModel.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return [_to_outbox_domain(model) for model in self._session.scalars(statement)]

    def list_all(self) -> Sequence[OutboxRecord]:
        statement = select(OutboxMessageModel).order_by(
            OutboxMessageModel.created_at, OutboxMessageModel.id
        )
        return [_to_outbox_domain(model) for model in self._session.scalars(statement)]

    def cleanup_published(self, before: datetime) -> int:
        statement = select(OutboxMessageModel).where(
            OutboxMessageModel.status == OutboxStatus.PUBLISHED.value,
            OutboxMessageModel.published_at.is_not(None),
            OutboxMessageModel.published_at < before,
        )
        records = list(self._session.scalars(statement))
        for record in records:
            self._session.delete(record)
        self._session.flush()
        return len(records)


class SqlAlchemyInboxStore:
    """Persist processed message identifiers with their business transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def contains(self, message_id: UUID, consumer: str) -> bool:
        statement = select(InboxMessageModel.message_id).where(
            InboxMessageModel.message_id == message_id,
            InboxMessageModel.consumer == consumer,
        )
        return self._session.scalar(statement) is not None

    def record(self, record: InboxRecord) -> bool:
        statement = (
            insert(InboxMessageModel)
            .values(
                message_id=record.message_id,
                consumer=record.consumer,
                processed_at=record.processed_at,
            )
            .on_conflict_do_nothing(index_elements=["message_id", "consumer"])
            .returning(InboxMessageModel.message_id)
        )
        inserted = self._session.execute(statement).first() is not None
        self._session.flush()
        return inserted

    def count(self) -> int:
        statement = select(InboxMessageModel.message_id)
        return len(list(self._session.scalars(statement)))

    def cleanup_processed(self, before: datetime) -> int:
        statement = delete(InboxMessageModel).where(InboxMessageModel.processed_at < before)
        result = self._session.execute(statement)
        self._session.flush()
        return int(getattr(result, "rowcount", 0) or 0)


def _to_outbox_model(record: OutboxRecord) -> OutboxMessageModel:
    message = record.message
    return OutboxMessageModel(
        id=message.message_id,
        message_type=message.message_type,
        kind=message.kind.value,
        schema_version=message.schema_version,
        producer=message.producer,
        payload_json=dict(message.payload),
        occurred_at=message.occurred_at,
        published_at=record.published_at,
        correlation_id=message.correlation_id,
        causation_id=message.causation_id,
        execution_id=message.execution_id,
        project_id=message.project_id,
        repository_id=message.repository_id,
        actor_json=(None if message.actor_context is None else message.actor_context.to_mapping()),
        status=record.status.value,
        attempts=record.attempts,
        next_attempt_at=record.next_attempt_at,
        last_error=record.last_error,
        created_at=message.occurred_at,
        updated_at=message.occurred_at,
    )


def _to_outbox_domain(model: OutboxMessageModel) -> OutboxRecord:
    actor_context = (
        None if model.actor_json is None else ActorContext.from_mapping(model.actor_json)
    )
    message = OperationEnvelope(
        message_id=model.id,
        message_type=model.message_type,
        kind=MessageKind(model.kind),
        schema_version=model.schema_version,
        occurred_at=model.occurred_at,
        producer=model.producer,
        payload=model.payload_json or {},
        actor_context=actor_context,
        published_at=model.published_at,
        correlation_id=model.correlation_id,
        causation_id=model.causation_id,
        execution_id=model.execution_id,
        project_id=model.project_id,
        repository_id=model.repository_id,
    )
    return OutboxRecord(
        message=message,
        status=OutboxStatus(model.status),
        attempts=model.attempts,
        next_attempt_at=model.next_attempt_at,
        last_error=model.last_error,
        published_at=model.published_at,
    )
