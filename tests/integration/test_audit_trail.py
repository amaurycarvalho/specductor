from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from specductor.application.audit import AuditQueryService, AuditService
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import (
    ACCOUNTABILITY_ACTION,
    AUDIT_QUERY_ACTION,
    AUDIT_RETENTION_CLASS,
    AuditEvent,
    AuditOutcome,
    AuditPhase,
    AuditQuery,
)
from specductor.domain.errors import AuditAccessDeniedError, DuplicateAuditEventError
from specductor.domain.ids import new_uuid7
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
from specductor.infrastructure.models import AuditRecordModel, ProjectModel


def actor(actor_id: str = "user-1", actor_type: ActorType = ActorType.HUMAN) -> ActorContext:
    return ActorContext(
        actor_id=actor_id,
        actor_type=actor_type,
        actor_source="control-plane",
        authorization_context=f"authz-{actor_id}",
    )


def event(**overrides: object) -> AuditEvent:
    values: dict[str, object] = {
        "entity_type": "project",
        "entity_id": "project-1",
        "action": "project.suspend",
        "actor": actor(),
        "correlation_id": uuid4(),
        "outcome": AuditOutcome.SUCCESS,
    }
    values.update(overrides)
    return AuditEvent(**values)  # type: ignore[arg-type]


class AllowlistPolicy:
    def __init__(self, allowed: set[str]) -> None:
        self._allowed = allowed

    def is_authorized(self, candidate: ActorContext) -> bool:
        return candidate.actor_id in self._allowed


@pytest.fixture()
def store(session: Session) -> SqlAlchemyAuditStore:
    return SqlAlchemyAuditStore(session)


@pytest.fixture()
def service(store: SqlAlchemyAuditStore) -> AuditService:
    return AuditService(store)


def audit_count(session: Session) -> int:
    return int(session.scalar(select(func.count()).select_from(AuditRecordModel)) or 0)


def test_appends_and_reads_the_full_record(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    record = service.record(
        event(metadata={"reason": "policy", "password": "hunter2"})
    )
    session.commit()

    loaded = store.get(record.event_id)

    assert loaded is not None
    assert loaded.entity_type == "project"
    assert loaded.entity_id == "project-1"
    assert loaded.action == "project.suspend"
    assert loaded.actor.actor_id == "user-1"
    assert loaded.outcome is AuditOutcome.SUCCESS
    assert loaded.phase is AuditPhase.OUTCOME
    assert loaded.correlation_id == record.correlation_id
    assert loaded.metadata["reason"] == "policy"
    assert loaded.metadata["password"] == "[REDACTED]"


def test_store_exposes_no_normal_mutation_path(store: SqlAlchemyAuditStore) -> None:
    assert not hasattr(store, "update")
    assert not hasattr(store, "delete")


def test_database_rejects_update_and_delete_of_audit_records(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    record = service.record(event())
    session.commit()

    with pytest.raises(DBAPIError):
        session.execute(update(AuditRecordModel).values(action="tampered"))
    session.rollback()

    with pytest.raises(DBAPIError):
        session.execute(delete(AuditRecordModel))
    session.rollback()

    loaded = store.get(record.event_id)
    assert loaded is not None
    assert loaded.action == "project.suspend"


def test_persists_human_system_and_service_actors(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    for actor_type in ActorType:
        service.record(
            event(
                entity_id=actor_type.value,
                actor=actor(f"{actor_type.value}-actor", actor_type),
                correlation_id=uuid4(),
            )
        )
    session.commit()

    records = store.query(AuditQuery())

    assert {record.actor.actor_type for record in records} == set(ActorType)


def test_retried_operation_does_not_append_a_duplicate(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    original = service.record(event())
    session.commit()

    retried = service.record(event(correlation_id=original.correlation_id, event_id=new_uuid7()))
    session.commit()

    assert retried.event_id == original.event_id
    assert audit_count(session) == 1


def test_store_rejects_duplicate_operation_key(
    session: Session, store: SqlAlchemyAuditStore
) -> None:
    original = event()
    store.append(original)

    with pytest.raises(DuplicateAuditEventError):
        store.append(event(correlation_id=original.correlation_id, event_id=new_uuid7()))

    session.rollback()


def test_records_failed_outcome_and_failure_context(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    record = service.record(
        event(
            outcome=AuditOutcome.FAILURE,
            failure_context="provider timed out",
            metadata={"attempt": 2},
        )
    )
    session.commit()

    loaded = store.get(record.event_id)

    assert loaded is not None
    assert loaded.outcome is AuditOutcome.FAILURE
    assert loaded.failure_context == "provider timed out"


def test_accountability_failure_is_recorded_without_anonymous_origin(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    record = service.record_accountability_failure(
        entity_type="project",
        entity_id="project-1",
        attempted_action="project.suspend",
        correlation_id=uuid4(),
    )
    session.commit()

    loaded = store.get(record.event_id)

    assert loaded is not None
    assert loaded.action == ACCOUNTABILITY_ACTION
    assert loaded.outcome is AuditOutcome.FAILURE
    assert loaded.actor.actor_type is ActorType.SYSTEM
    assert loaded.actor.actor_id


def test_transaction_commits_business_change_and_audit_together(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    project = ProjectModel(id=new_uuid7(), display_name="Acme", lifecycle_state="active")
    session.add(project)
    record = service.record(event(entity_type="project", entity_id=str(project.id)))

    session.commit()

    assert session.scalar(select(func.count()).select_from(ProjectModel)) == 1
    assert store.get(record.event_id) is not None


def test_transaction_rollback_discards_business_change_and_audit(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    project = ProjectModel(id=new_uuid7(), display_name="Acme", lifecycle_state="active")
    session.add(project)
    record = service.record(event(entity_type="project", entity_id=str(project.id)))

    session.rollback()

    assert session.scalar(select(func.count()).select_from(ProjectModel)) == 0
    assert store.get(record.event_id) is None


def test_async_acceptance_and_outcome_are_separate_records(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    original = event()

    service.record_acceptance(original)
    session.commit()
    service.record_outcome(original)
    session.commit()

    records = store.query(AuditQuery(correlation_id=original.correlation_id))

    assert len(records) == 2
    assert {record.phase for record in records} == {
        AuditPhase.ACCEPTANCE,
        AuditPhase.OUTCOME,
    }


def test_preserves_audit_after_entity_removal(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    project = ProjectModel(id=new_uuid7(), display_name="Acme", lifecycle_state="active")
    session.add(project)
    session.commit()
    record = service.record(event(entity_type="project", entity_id=str(project.id)))
    session.commit()

    session.execute(delete(ProjectModel).where(ProjectModel.id == project.id))
    session.commit()

    assert session.scalar(select(func.count()).select_from(ProjectModel)) == 0
    assert store.get(record.event_id) is not None
    remaining = store.query(AuditQuery(entity_type="project", entity_id=str(project.id)))
    assert [item.event_id for item in remaining] == [record.event_id]


def test_authorized_query_returns_records_and_unauthorized_query_is_recorded(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    service.record(event())
    session.commit()
    queries = AuditQueryService(store, service, AllowlistPolicy({"auditor"}))

    assert len(queries.query(actor("auditor"), AuditQuery())) == 1

    with pytest.raises(AuditAccessDeniedError):
        queries.query(actor("intruder"), AuditQuery())
    session.commit()

    denials = store.query(AuditQuery(action=AUDIT_QUERY_ACTION))
    assert len(denials) == 1
    assert denials[0].outcome is AuditOutcome.DENIED
    assert denials[0].actor.actor_id == "intruder"


def test_retention_disposition_removes_only_expired_records(
    session: Session, store: SqlAlchemyAuditStore, service: AuditService
) -> None:
    now = datetime.now(UTC)
    service.record(
        event(entity_id="old", occurred_at=now - timedelta(days=100), correlation_id=uuid4())
    )
    service.record(event(entity_id="recent", occurred_at=now, correlation_id=uuid4()))
    session.commit()

    removed = store.dispose_expired(before=now - timedelta(days=30))
    session.commit()

    assert removed == 1
    assert [record.entity_id for record in store.query(AuditQuery())] == ["recent"]


def test_audit_records_are_separate_from_logs(session: Session) -> None:
    assert AUDIT_RETENTION_CLASS == AuditRecordModel.__tablename__ == "audit_records"
    tables = set(
        session.execute(
            text("select tablename from pg_tables where schemaname = 'public'")
        ).scalars()
    )
    assert "audit_records" in tables
    assert {"application_logs", "execution_logs"}.isdisjoint(tables)
