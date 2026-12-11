from datetime import datetime
from uuid import UUID, uuid4

import pytest

from specductor.application.audit import AuditQueryService, AuditService
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import (
    ACCOUNTABILITY_ACTION,
    AUDIT_QUERY_ACTION,
    REDACTED,
    AuditEvent,
    AuditIncident,
    AuditOutcome,
    AuditPhase,
    AuditQuery,
)
from specductor.domain.errors import (
    AuditAccessDeniedError,
    AuditWriteError,
    DuplicateAuditEventError,
    InvalidAuditEventError,
)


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


class FakeAuditStore:
    def __init__(self) -> None:
        self.records: dict[tuple[UUID, str, str, str, str], AuditEvent] = {}
        self.fail = False

    def append(self, record: AuditEvent) -> None:
        if self.fail:
            raise RuntimeError("database unavailable")
        if record.operation_key in self.records:
            raise DuplicateAuditEventError(record.operation_key)
        self.records[record.operation_key] = record

    def find_operation(self, record: AuditEvent) -> AuditEvent | None:
        return self.records.get(record.operation_key)

    def get(self, event_id: UUID) -> AuditEvent | None:
        return next((item for item in self.records.values() if item.event_id == event_id), None)

    def query(self, query: AuditQuery) -> list[AuditEvent]:
        return list(self.records.values())

    def dispose_expired(self, before: datetime) -> int:
        return 0


class FakeIncidentRecorder:
    def __init__(self) -> None:
        self.incidents: list[AuditIncident] = []

    def record(self, incident: AuditIncident) -> None:
        self.incidents.append(incident)


class AllowlistPolicy:
    def __init__(self, allowed: set[str]) -> None:
        self._allowed = allowed

    def is_authorized(self, candidate: ActorContext) -> bool:
        return candidate.actor_id in self._allowed


def test_event_requires_an_actor_and_all_required_fields() -> None:
    with pytest.raises(InvalidAuditEventError):
        event(actor=None)
    for name in ("entity_type", "entity_id", "action"):
        with pytest.raises(InvalidAuditEventError):
            event(**{name: "  "})
    with pytest.raises(InvalidAuditEventError):
        event(correlation_id="not-a-uuid")
    with pytest.raises(InvalidAuditEventError):
        event(occurred_at=datetime(2026, 1, 1))


def test_event_redacts_sensitive_metadata() -> None:
    record = event(
        metadata={
            "note": "visible",
            "password": "hunter2",
            "nested": {"access_token": "abc", "keep": 1},
            "items": [{"client_secret": "shh"}],
        }
    )

    assert record.metadata["note"] == "visible"
    assert record.metadata["password"] == REDACTED
    nested = record.metadata["nested"]
    assert isinstance(nested, dict)
    assert nested["access_token"] == REDACTED
    assert nested["keep"] == 1
    items = record.metadata["items"]
    assert isinstance(items, list)
    assert items[0]["client_secret"] == REDACTED


def test_event_redacts_sensitive_values_not_only_keys() -> None:
    record = event(
        metadata={
            "note": "token ghp_abcdefghijklmnopqrstuvwxyz0123456789",
            "keep": "visible",
        }
    )

    assert record.metadata["note"] == REDACTED
    assert record.metadata["keep"] == "visible"


def test_record_is_idempotent_for_a_retried_operation() -> None:
    store = FakeAuditStore()
    service = AuditService(store)
    original = event()

    first = service.record(original)
    retried = service.record(event(correlation_id=original.correlation_id, event_id=uuid4()))

    assert retried.event_id == first.event_id
    assert len(store.records) == 1


def test_record_returns_existing_duplicate_operation() -> None:
    store = FakeAuditStore()
    service = AuditService(store)
    original = event()
    store.records[original.operation_key] = original

    result = service.record(event(correlation_id=original.correlation_id))

    assert result == original


def test_write_failure_raises_and_records_incident() -> None:
    store = FakeAuditStore()
    store.fail = True
    incidents = FakeIncidentRecorder()
    service = AuditService(store, incidents)
    original = event()

    with pytest.raises(AuditWriteError) as excinfo:
        service.record(original)

    assert excinfo.value.event == original
    assert len(incidents.incidents) == 1
    assert incidents.incidents[0].event == original


def test_accountability_failure_is_attributed_to_a_system_actor() -> None:
    store = FakeAuditStore()
    service = AuditService(store)
    correlation_id = uuid4()

    record = service.record_accountability_failure(
        entity_type="project",
        entity_id="project-1",
        attempted_action="project.suspend",
        correlation_id=correlation_id,
    )

    assert record.action == ACCOUNTABILITY_ACTION
    assert record.outcome is AuditOutcome.FAILURE
    assert record.actor.actor_type is ActorType.SYSTEM
    assert record.actor.actor_id
    assert record.correlation_id == correlation_id


def test_async_phases_are_distinct_records() -> None:
    store = FakeAuditStore()
    service = AuditService(store)
    original = event()

    acceptance = service.record_acceptance(original)
    outcome = service.record_outcome(original)

    assert acceptance.phase is AuditPhase.ACCEPTANCE
    assert outcome.phase is AuditPhase.OUTCOME
    assert acceptance.event_id != outcome.event_id
    assert acceptance.correlation_id == outcome.correlation_id == original.correlation_id


def test_authorized_query_returns_records() -> None:
    store = FakeAuditStore()
    service = AuditService(store)
    service.record(event())
    auditor = actor("auditor")
    queries = AuditQueryService(store, service, AllowlistPolicy({"auditor"}))

    assert len(queries.query(auditor, AuditQuery())) == 1


def test_unauthorized_query_is_denied_and_recorded() -> None:
    store = FakeAuditStore()
    service = AuditService(store)
    queries = AuditQueryService(store, service, AllowlistPolicy({"auditor"}))

    with pytest.raises(AuditAccessDeniedError):
        queries.query(actor("intruder"), AuditQuery())

    denials = [record for record in store.records.values() if record.action == AUDIT_QUERY_ACTION]
    assert len(denials) == 1
    assert denials[0].outcome is AuditOutcome.DENIED
    assert denials[0].actor.actor_id == "intruder"
