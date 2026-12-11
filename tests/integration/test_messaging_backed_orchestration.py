from __future__ import annotations

from sqlalchemy.orm import Session, sessionmaker
from tests.orchestration_support import (
    COMMAND_CONSUMER,
    EVENT_CONSUMER,
    PUBLISHER,
    OrchestrationHarness,
    actor,
    build_harness,
    messaging_policy,
    register_project,
    request_execution,
    runtime_event,
)
from tests.support import AllowAllExecutionAuthorizer, RecordingOrchestrationAdapter

from specductor.application.audit import AuditService
from specductor.application.messaging import InboxProcessor, OutboxPublisher
from specductor.application.orchestration import (
    ConsumerUnitOfWork,
    ExecutionCommandConsumer,
    ExecutionEventConsumer,
)
from specductor.domain.audit import AuditOutcome, AuditQuery
from specductor.domain.execution import ExecutionState
from specductor.domain.messaging import MessageKind, new_envelope
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
from specductor.infrastructure.broker import InMemoryBroker
from specductor.infrastructure.execution_repository import SqlAlchemyExecutionStore
from specductor.infrastructure.messaging_repository import SqlAlchemyInboxStore
from specductor.integration.orchestration import OrchestrationPort, RuntimeAcceptance


def publish_command(harness: OrchestrationHarness, broker: InMemoryBroker):
    publisher = OutboxPublisher(
        harness.outbox,
        broker,
        security=messaging_policy(),
        publisher=PUBLISHER,
    )
    report = publisher.publish_pending()
    assert report.published
    return harness.outbox.list_all()[0]


def command_consumer(
    harness: OrchestrationHarness,
    adapter: OrchestrationPort,
    authorizer=None,
) -> ExecutionCommandConsumer:
    return ExecutionCommandConsumer(
        ConsumerUnitOfWork(harness.executions, harness.audit),
        authorizer or harness.authorizer,
        adapter,
    )


def consume_commands(
    harness: OrchestrationHarness,
    broker: InMemoryBroker,
    consumer: ExecutionCommandConsumer,
    *,
    max_attempts: int = 5,
    inbox=None,
) -> None:
    InboxProcessor(
        inbox or harness.inbox,
        broker,
        max_attempts=max_attempts,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume("specductor.execution.commands", "execution-commands", consumer.handle)


def event_consumer(harness: OrchestrationHarness) -> ExecutionEventConsumer:
    return ExecutionEventConsumer(
        ConsumerUnitOfWork(harness.executions, harness.audit),
        harness.service,
    )


def consume_events(
    harness: OrchestrationHarness,
    broker: InMemoryBroker,
    consumer: ExecutionEventConsumer,
    *,
    max_attempts: int = 5,
    inbox=None,
) -> None:
    InboxProcessor(
        inbox or harness.inbox,
        broker,
        max_attempts=max_attempts,
        security=messaging_policy(),
        consumer=EVENT_CONSUMER,
    ).consume("specductor.execution.events", "execution-events", consumer.handle)


def test_command_consumer_dispatches_and_persists_runtime_reference(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    record = publish_command(harness, broker)
    adapter = RecordingOrchestrationAdapter()

    consume_commands(harness, broker, command_consumer(harness, adapter))

    assert len(adapter.dispatched) == 1
    assert adapter.dispatched[0].execution_id == execution.id
    sessions = harness.executions.sessions_for_execution(execution.id)
    assert len(sessions) == 1
    assert sessions[0].runtime_reference == (
        f"recording://executions/{execution.id}/{execution.attempt}"
    )
    assert harness.inbox.contains(record.message_id, "execution-commands")
    assert broker.queue_depth("specductor.execution.commands") == 0


def test_duplicate_command_survives_a_new_service_instance(
    session: Session,
    engine,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    record = publish_command(harness, broker)
    first_adapter = RecordingOrchestrationAdapter()
    consume_commands(harness, broker, command_consumer(harness, first_adapter))
    assert len(first_adapter.dispatched) == 1

    broker.publish(record.message)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as restarted:
        restarted_executions = SqlAlchemyExecutionStore(restarted)
        restarted_inbox = SqlAlchemyInboxStore(restarted)
        restarted_audit = AuditService(SqlAlchemyAuditStore(restarted))
        second_adapter = RecordingOrchestrationAdapter()
        restarted_consumer = ExecutionCommandConsumer(
            ConsumerUnitOfWork(restarted_executions, restarted_audit),
            AllowAllExecutionAuthorizer(),
            second_adapter,
        )
        InboxProcessor(
            restarted_inbox,
            broker,
            security=messaging_policy(),
            consumer=COMMAND_CONSUMER,
        ).consume(
            "specductor.execution.commands",
            "execution-commands",
            restarted_consumer.handle,
        )

        assert second_adapter.dispatched == []
        sessions = restarted_executions.sessions_for_execution(execution.id)
        assert sessions[0].runtime_reference is not None
        assert broker.queue_depth("specductor.execution.commands") == 0


def test_command_consumer_rejects_unauthorized_and_malformed_commands(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    publish_command(harness, broker)
    adapter = RecordingOrchestrationAdapter()
    from specductor.application.authorization import DenyAllExecutionAuthorizer

    consume_commands(
        harness,
        broker,
        command_consumer(harness, adapter, DenyAllExecutionAuthorizer()),
        max_attempts=1,
    )

    assert adapter.dispatched == []
    sessions = harness.executions.sessions_for_execution(execution.id)
    assert sessions[0].runtime_reference is None
    assert harness.inbox.count() == 0
    assert broker.dead_letter_count() == 1

    malformed = new_envelope(
        message_type="execution.requested",
        producer="control-plane",
        payload={"execution_id": str(execution.id)},
        actor_context=actor(),
        kind=MessageKind.COMMAND,
        correlation_id=execution.contract.correlation_id,
        execution_id=execution.id,
        project_id=execution.project_id,
        repository_id=execution.repository_id,
    )
    broker.publish(malformed)
    consume_commands(harness, broker, command_consumer(harness, adapter), max_attempts=1)

    assert adapter.dispatched == []
    assert broker.dead_letter_count() == 2


def test_command_consumer_does_not_record_acceptance_when_adapter_fails(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    publish_command(harness, broker)

    class FailingAdapter:
        def __init__(self) -> None:
            self.calls = 0

        def dispatch(self, envelope) -> RuntimeAcceptance:
            self.calls += 1
            raise RuntimeError("runtime rejected the dispatch")

    adapter = FailingAdapter()
    consume_commands(harness, broker, command_consumer(harness, adapter), max_attempts=1)

    assert adapter.calls == 1
    sessions = harness.executions.sessions_for_execution(execution.id)
    assert sessions[0].runtime_reference is None
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.AUTHORIZED
    assert harness.inbox.count() == 0
    assert broker.dead_letter_count() == 1


def test_event_consumer_rejects_mismatched_attempt_without_transition(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    publish_command(harness, broker)
    consume_commands(harness, broker, command_consumer(harness, RecordingOrchestrationAdapter()))

    mismatched = runtime_event(
        execution,
        "execution.provisioning",
        sequence=1,
        attempt=execution.attempt + 1,
    )
    broker.publish(mismatched)
    consume_events(harness, broker, event_consumer(harness), max_attempts=1)

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.AUTHORIZED
    assert harness.executions.events_for_execution(execution.id) == []
    assert broker.dead_letter_count() == 1


def test_event_consumer_applies_transition_and_audit_atomically(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    command_record = publish_command(harness, broker)
    consume_commands(harness, broker, command_consumer(harness, RecordingOrchestrationAdapter()))

    event = runtime_event(execution, "execution.provisioning", sequence=1)
    broker.publish(event)
    consume_events(harness, broker, event_consumer(harness))

    updated = harness.executions.get_execution(execution.id)
    assert updated is not None
    assert updated.state is ExecutionState.PROVISIONING
    sessions = harness.executions.sessions_for_execution(execution.id)
    assert sessions[0].state is ExecutionState.PROVISIONING
    assert sessions[0].runtime_reference is not None
    events = harness.executions.events_for_execution(execution.id)
    assert [item.event_type for item in events] == ["execution.provisioning"]
    assert harness.inbox.contains(event.message_id, "execution-events")
    assert harness.inbox.contains(command_record.message_id, "execution-commands")
    transitions = SqlAlchemyAuditStore(session).query(
        AuditQuery(action="execution.transition", limit=100)
    )
    assert any(
        item.outcome is AuditOutcome.SUCCESS and item.metadata["to_state"] == "provisioning"
        for item in transitions
    )


def test_event_consumer_rejects_missing_runtime_reference_and_unknown_execution(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()

    before_runtime = runtime_event(execution, "execution.provisioning", sequence=1)
    broker.publish(before_runtime)
    consume_events(harness, broker, event_consumer(harness), max_attempts=1)

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.AUTHORIZED
    assert harness.executions.events_for_execution(execution.id) == []
    assert broker.dead_letter_count() == 1

    unknown = new_envelope(
        message_type="execution.provisioning",
        producer="hermes-adapter",
        payload={"attempt": 1, "sequence": 1},
        actor_context=actor(),
        kind=MessageKind.EVENT,
        correlation_id=execution.contract.correlation_id,
        execution_id=execution.contract.correlation_id,
    )
    broker.publish(unknown)
    consume_events(harness, broker, event_consumer(harness), max_attempts=1)
    assert broker.dead_letter_count() == 2


def test_duplicate_and_delayed_events_do_not_repeat_effects(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    publish_command(harness, broker)
    consume_commands(harness, broker, command_consumer(harness, RecordingOrchestrationAdapter()))

    event = runtime_event(execution, "execution.provisioning", sequence=1)
    broker.publish(event)
    consume_events(harness, broker, event_consumer(harness))
    assert len(harness.executions.events_for_execution(execution.id)) == 1

    broker.publish(event)
    consume_events(harness, broker, event_consumer(harness))
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.PROVISIONING
    assert len(harness.executions.events_for_execution(execution.id)) == 1

    delayed = runtime_event(execution, "execution.completed", sequence=1)
    broker.publish(delayed)
    consume_events(harness, broker, event_consumer(harness))
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.PROVISIONING
    events = harness.executions.events_for_execution(execution.id)
    assert len(events) == 2
    assert any(item.diagnostic and item.event_type == "execution.completed" for item in events)


def test_consumer_unit_of_work_has_no_commit_and_acknowledges_after_commit(
    session: Session,
) -> None:
    harness = build_harness(session)
    unit = ConsumerUnitOfWork(harness.executions, harness.audit)
    assert not hasattr(unit, "commit")
    assert not hasattr(unit, "rollback")

    order: list[str] = []

    class TrackingInbox(SqlAlchemyInboxStore):
        def commit(self) -> None:
            order.append("commit")
            super().commit()

    class TrackingBroker(InMemoryBroker):
        def acknowledge(self, delivery) -> None:
            order.append("ack")
            super().acknowledge(delivery)

    broker = TrackingBroker()
    message = new_envelope(
        message_type="execution.requested",
        producer="control-plane",
        payload={},
        kind=MessageKind.COMMAND,
    )
    broker.publish(message)
    InboxProcessor(
        TrackingInbox(session),
        broker,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume(
        "specductor.execution.commands",
        "ordering",
        lambda _: order.append("handler"),
    )

    assert order == ["handler", "commit", "ack"]
