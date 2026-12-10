"""SQLAlchemy implementation of the append-only audit store."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import (
    AuditEvent,
    AuditOutcome,
    AuditPhase,
    AuditQuery,
)
from specductor.domain.errors import DuplicateAuditEventError, InvalidAuditEventError
from specductor.infrastructure.models import AuditRecordModel

_OPERATION_CONSTRAINT = "uq_audit_records_operation"
_RETENTION_SETTING = "specductor.audit_retention"


class SqlAlchemyAuditStore:
    """Append and query audit records through a synchronous SQLAlchemy session.

    The store never commits. Audit records are written inside the caller's
    transaction so a required audit record commits or rolls back together with
    the business change it describes.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: AuditEvent) -> None:
        try:
            with self._session.begin_nested():
                self._session.add(_to_model(event))
        except IntegrityError as exc:
            if _constraint_name(exc) == _OPERATION_CONSTRAINT:
                raise DuplicateAuditEventError(
                    f"audit operation already recorded: {event.operation_key!r}"
                ) from exc
            raise

    def find_operation(self, event: AuditEvent) -> AuditEvent | None:
        statement = select(AuditRecordModel).where(
            AuditRecordModel.correlation_id == event.correlation_id,
            AuditRecordModel.action == event.action,
            AuditRecordModel.phase == event.phase.value,
            AuditRecordModel.entity_type == event.entity_type,
            AuditRecordModel.entity_id == event.entity_id,
        )
        model = self._session.scalar(statement)
        return None if model is None else _to_domain(model)

    def get(self, event_id: UUID) -> AuditEvent | None:
        model = self._session.get(AuditRecordModel, event_id)
        return None if model is None else _to_domain(model)

    def query(self, query: AuditQuery) -> Sequence[AuditEvent]:
        statement = select(AuditRecordModel)
        if query.entity_type is not None:
            statement = statement.where(AuditRecordModel.entity_type == query.entity_type)
        if query.entity_id is not None:
            statement = statement.where(AuditRecordModel.entity_id == query.entity_id)
        if query.correlation_id is not None:
            statement = statement.where(AuditRecordModel.correlation_id == query.correlation_id)
        if query.action is not None:
            statement = statement.where(AuditRecordModel.action == query.action)
        if query.outcome is not None:
            statement = statement.where(AuditRecordModel.outcome == query.outcome.value)
        if query.since is not None:
            statement = statement.where(AuditRecordModel.occurred_at >= query.since)
        if query.until is not None:
            statement = statement.where(AuditRecordModel.occurred_at <= query.until)
        statement = statement.order_by(AuditRecordModel.occurred_at, AuditRecordModel.id).limit(
            query.limit
        )
        return [_to_domain(model) for model in self._session.scalars(statement)]

    def dispose_expired(self, before: datetime) -> int:
        """Delete expired audit records as an explicit retention disposition."""
        if before.tzinfo is None:
            raise InvalidAuditEventError("retention cutoff must be timezone-aware")
        self._session.execute(
            text("SELECT set_config(:name, 'on', true)"), {"name": _RETENTION_SETTING}
        )
        result = self._session.execute(
            delete(AuditRecordModel).where(AuditRecordModel.occurred_at < before)
        )
        return int(result.rowcount)  # type: ignore[attr-defined]


def _to_model(event: AuditEvent) -> AuditRecordModel:
    return AuditRecordModel(
        id=event.event_id,
        entity_type=event.entity_type,
        entity_id=event.entity_id,
        action=event.action,
        actor_id=event.actor.actor_id,
        actor_type=event.actor.actor_type.value,
        actor_source=event.actor.actor_source,
        authorization_context=event.actor.authorization_context,
        occurred_at=event.occurred_at,
        outcome=event.outcome.value,
        phase=event.phase.value,
        correlation_id=event.correlation_id,
        failure_context=event.failure_context,
        metadata_json=dict(event.metadata),
    )


def _to_domain(model: AuditRecordModel) -> AuditEvent:
    return AuditEvent(
        event_id=model.id,
        entity_type=model.entity_type,
        entity_id=model.entity_id,
        action=model.action,
        actor=ActorContext(
            actor_id=model.actor_id,
            actor_type=ActorType(model.actor_type),
            actor_source=model.actor_source,
            authorization_context=model.authorization_context,
        ),
        occurred_at=model.occurred_at,
        outcome=AuditOutcome(model.outcome),
        phase=AuditPhase(model.phase),
        correlation_id=model.correlation_id,
        failure_context=model.failure_context,
        metadata=model.metadata_json or {},
    )


def _constraint_name(exc: IntegrityError) -> str | None:
    diagnostic = getattr(exc.orig, "diag", None)
    name = getattr(diagnostic, "constraint_name", None)
    return name if isinstance(name, str) else None
