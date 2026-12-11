from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker
from tests.orchestration_support import (
    COMMAND_CONSUMER,
    PUBLISHER,
    OrchestrationHarness,
    actor,
    build_harness,
    messaging_policy,
    register_project,
    request_execution,
)
from tests.support import RecordingOrchestrationAdapter

from specductor.application.execution import (
    EXECUTION_CANCELLATION_REQUESTED,
    EXECUTION_TIMEOUT_REQUESTED,
    TIMEOUT_REASON,
    CancelExecutionCommand,
    ReportExecutionEventCommand,
)
from specductor.application.messaging import (
    InboxProcessor,
    OutboxPublisher,
    ReconciliationService,
)
from specductor.application.orchestration import (
    ConsumerUnitOfWork,
    ExecutionCommandConsumer,
    ExecutionTerminationConsumer,
)
from specductor.domain.audit import AuditOutcome, AuditPhase, AuditQuery
from specductor.domain.execution import ExecutionState
from specductor.domain.ids import new_uuid7
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
from specductor.infrastructure.broker import InMemoryBroker
from specductor.integration.orchestration import HermesCandidateAdapter


def publish_pending(harness: OrchestrationHarness, broker: InMemoryBroker) -> None:
    report = OutboxPublisher(
        harness.outbox,
        broker,
        security=messaging_policy(),
        publisher=PUBLISHER,
    ).publish_pending()
    assert report.failed == ()
    assert report.dead_lettered == ()


def command_consumer(
    harness: OrchestrationHarness,
    adapter: RecordingOrchestrationAdapter,
) -> ExecutionCommandConsumer:
    return ExecutionCommandConsumer(
        ConsumerUnitOfWork(harness.executions, harness.audit),
        harness.authorizer,
        adapter,
    )


def termination_consumer(
    harness: OrchestrationHarness,
    adapter,
) -> ExecutionTerminationConsumer:
    return ExecutionTerminationConsumer(
        ConsumerUnitOfWork(harness.executions, harness.audit),
        harness.authorizer,
        adapter,
    )


def consume(
    harness: OrchestrationHarness,
    broker: InMemoryBroker,
    consumer,
    *,
    queue: str = "specductor.execution.commands",
    handler: str = "execution-commands",
    max_attempts: int = 5,
) -> None:
    InboxProcessor(
        harness.inbox,
        broker,
        max_attempts=max_attempts,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume(queue, handler, consumer.handle)


def dispatch_execution(
    harness: OrchestrationHarness,
    broker: InMemoryBroker,
    execution_id,
) -> RecordingOrchestrationAdapter:
    adapter = RecordingOrchestrationAdapter()
    publish_pending(harness, broker)
    consume(harness, broker, command_consumer(harness, adapter))
    return adapter


def cancellation_command(harness: OrchestrationHarness):
    return next(
        record.message
        for record in harness.outbox.list_all()
        if record.message.message_type == EXECUTION_CANCELLATION_REQUESTED
    )


def timeout_command(harness: OrchestrationHarness):
    return next(
        record.message
        for record in harness.outbox.list_all()
        if record.message.message_type == EXECUTION_TIMEOUT_REQUESTED
    )


def test_cancel_enqueues_durable_command_with_identity(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)

    cancelled = harness.service.cancel(
        CancelExecutionCommand(
            actor=actor(),
            execution_id=execution.id,
            reason="operator request",
        )
    )

    assert cancelled.state is ExecutionState.CANCELLED
    assert cancelled.cancellation_requested_at is not None
    assert cancelled.cancellation_observed_at is None
    command = cancellation_command(harness)
    assert command.execution_id == execution.id
    assert command.project_id == execution.project_id
    assert command.repository_id == execution.repository_id
    assert command.correlation_id == execution.contract.correlation_id
    assert command.causation_id is not None
    assert command.payload["attempt"] == execution.attempt
    assert command.payload["reason"] == "operator request"
    assert command.payload["cancellation_id"] == str(command.causation_id)
    events = harness.executions.events_for_execution(execution.id)
    assert [event.event_type for event in events] == [
        "execution.cancellation_requested",
        "execution.cancelled",
    ]
    audits = SqlAlchemyAuditStore(session).query(AuditQuery(action="execution.cancellation"))
    assert any(
        record.phase is AuditPhase.ACCEPTANCE
        and record.outcome is AuditOutcome.SUCCESS
        and record.correlation_id == execution.contract.correlation_id
        for record in audits
    )


def test_termination_consumer_uses_persisted_runtime_reference(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    dispatch_execution(harness, broker, execution.id)
    session_record = harness.executions.sessions_for_execution(execution.id)[0]
    assert session_record.runtime_reference is not None

    harness.service.cancel(
        CancelExecutionCommand(
            actor=actor(),
            execution_id=execution.id,
            reason="operator request",
        )
    )
    publish_pending(harness, broker)
    adapter = RecordingOrchestrationAdapter()
    consume(harness, broker, termination_consumer(harness, adapter))

    assert adapter.cancelled == [
        (execution.id, execution.attempt, session_record.runtime_reference)
    ]
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.cancellation_observed_at is not None
    events = harness.executions.events_for_execution(execution.id)
    assert any(
        event.event_type == "execution.cancellation.dispatched"
        and event.payload["runtime_reference"] == session_record.runtime_reference
        for event in events
    )
    audits = SqlAlchemyAuditStore(session).query(AuditQuery(action="execution.termination"))
    assert any(
        record.outcome is AuditOutcome.SUCCESS and record.metadata["cause"] == "cancellation"
        for record in audits
    )


def test_non_cooperative_runtime_remains_terminal_and_uncertain(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    dispatch_execution(harness, broker, execution.id)
    harness.service.cancel(
        CancelExecutionCommand(
            actor=actor(),
            execution_id=execution.id,
            reason="operator request",
        )
    )
    publish_pending(harness, broker)

    class FailingAdapter:
        def cancel(self, execution_id, attempt, runtime_reference=None) -> None:
            raise RuntimeError("runtime did not acknowledge termination")

    consume(
        harness,
        broker,
        termination_consumer(harness, FailingAdapter()),
        max_attempts=1,
    )

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.CANCELLED
    assert current.cancellation_observed_at is None

    reconciliation = ReconciliationService(
        harness.executions,
        harness.outbox,
        harness.inbox,
        authorizer=harness.authorizer,
    )
    report = reconciliation.reconcile(
        actor(),
        project.id,
        now=datetime.now(UTC) + timedelta(hours=1),
    )
    assert execution.id in report.uncertain_executions
    assert execution.id in report.manual_intervention


def test_fail_closed_hermes_cancellation_preserves_local_outcome(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    dispatch_execution(harness, broker, execution.id)
    harness.service.cancel(
        CancelExecutionCommand(
            actor=actor(),
            execution_id=execution.id,
            reason="operator request",
        )
    )
    publish_pending(harness, broker)

    consume(
        harness,
        broker,
        termination_consumer(harness, HermesCandidateAdapter()),
        max_attempts=1,
    )

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.CANCELLED
    assert current.cancellation_observed_at is None
    assert broker.dead_letter_count() == 1


def test_fail_closed_hermes_timeout_preserves_local_outcome(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    dispatch_execution(harness, broker, execution.id)
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    harness.executions.save_execution(
        replace(current, deadline_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    harness.executions.commit()
    harness.service.evaluate_timeouts(actor(), project.id)
    publish_pending(harness, broker)

    consume(
        harness,
        broker,
        termination_consumer(harness, HermesCandidateAdapter()),
        max_attempts=1,
    )

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.INTERRUPTED
    assert broker.dead_letter_count() == 1


def test_runtime_restart_keeps_persisted_reference_for_termination(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    dispatch_execution(harness, broker, execution.id)
    session_record = harness.executions.sessions_for_execution(execution.id)[0]
    assert session_record.runtime_reference is not None

    broker.close()
    broker.reconnect()
    restarted_adapter = RecordingOrchestrationAdapter()
    harness.service.cancel(
        CancelExecutionCommand(
            actor=actor(),
            execution_id=execution.id,
            reason="operator after runtime restart",
        )
    )
    publish_pending(harness, broker)
    consume(
        harness,
        broker,
        termination_consumer(harness, restarted_adapter),
    )

    assert restarted_adapter.cancelled == [
        (execution.id, execution.attempt, session_record.runtime_reference)
    ]


def test_timeout_evaluation_records_control_plane_outcome(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    harness.executions.save_execution(
        replace(current, deadline_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    harness.executions.commit()

    report = harness.service.evaluate_timeouts(actor(), project.id)

    assert report.expired == (execution.id,)
    assert report.interrupted == (execution.id,)
    updated = harness.executions.get_execution(execution.id)
    assert updated is not None
    assert updated.state is ExecutionState.INTERRUPTED
    assert updated.failure_reason == TIMEOUT_REASON
    command = timeout_command(harness)
    assert command.causation_id is not None
    assert command.payload["attempt"] == execution.attempt
    events = harness.executions.events_for_execution(execution.id)
    assert any(
        event.event_type == "execution.timed_out"
        and event.payload["source"] == "control-plane"
        and event.payload["reason"] == TIMEOUT_REASON
        for event in events
    )


def test_runtime_timeout_claim_is_validated_against_persisted_deadline(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)

    before = harness.service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.timed_out",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
            payload={"reason": "runtime claims timeout"},
        )
    )
    assert before.state is ExecutionState.AUTHORIZED
    events = harness.executions.events_for_execution(execution.id)
    assert any(event.diagnostic and event.event_type == "execution.timed_out" for event in events)
    audits = SqlAlchemyAuditStore(session).query(
        AuditQuery(action="execution.transition", outcome=AuditOutcome.DENIED)
    )
    assert any("deadline" in str(record.metadata) for record in audits)

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    harness.executions.save_execution(
        replace(current, deadline_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    harness.executions.commit()

    after = harness.service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.timed_out",
            correlation_id=execution.contract.correlation_id,
            sequence=2,
            payload={"reason": "runtime claims timeout"},
        )
    )
    assert after.state is ExecutionState.INTERRUPTED
    assert after.failure_reason == TIMEOUT_REASON
    timeout = timeout_command(harness)
    assert timeout.payload["reason"] == TIMEOUT_REASON


def test_missing_response_uses_persisted_expected_window(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    sessions = harness.executions.sessions_for_execution(execution.id)
    assert len(sessions) == 1
    assert sessions[0].expected_response_by is not None
    assert sessions[0].last_progress_at is None

    reconciliation = ReconciliationService(
        harness.executions,
        harness.outbox,
        harness.inbox,
        authorizer=harness.authorizer,
    )
    report = reconciliation.reconcile(
        actor(),
        project.id,
        now=datetime.now(UTC) + timedelta(hours=1),
    )

    assert execution.id in report.missing_responses
    assert execution.id in report.retry_required


def test_reconciliation_distinguishes_unacknowledged_commands(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    publish_pending(harness, broker)

    reconciliation = ReconciliationService(
        harness.executions,
        harness.outbox,
        harness.inbox,
        authorizer=harness.authorizer,
    )
    report = reconciliation.reconcile(
        actor(),
        project.id,
        now=datetime.now(UTC) + timedelta(hours=1),
    )

    assert execution.id in report.unacknowledged_commands
    assert execution.id in report.missing_responses
    assert execution.id not in report.undispatched_executions
    assert execution.id in report.retry_required


def test_reconciliation_reports_timeout_recovery_requirement(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    harness.executions.save_execution(
        replace(current, deadline_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    harness.executions.commit()

    reconciliation = ReconciliationService(
        harness.executions,
        harness.outbox,
        harness.inbox,
        authorizer=harness.authorizer,
        timeouts=harness.service,
    )
    report = reconciliation.reconcile(actor(), project.id)

    assert report.timed_out == (execution.id,)
    assert execution.id in report.recovery_required


def test_control_plane_restart_resumes_status_and_cancellation(
    session: Session,
    engine,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    dispatch_execution(harness, broker, execution.id)
    persisted_session = harness.executions.sessions_for_execution(execution.id)[0]
    assert persisted_session.runtime_reference is not None

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as restarted:
        restarted_harness = build_harness(restarted)
        resumed = restarted_harness.service.resume_execution(execution.id)
        assert resumed.state is ExecutionState.AUTHORIZED
        sessions = restarted_harness.executions.sessions_for_execution(execution.id)
        assert sessions[0].runtime_reference == persisted_session.runtime_reference

        restarted_harness.service.cancel(
            CancelExecutionCommand(
                actor=actor(),
                execution_id=execution.id,
                reason="operator after restart",
            )
        )
        publish_pending(restarted_harness, broker)
        adapter = RecordingOrchestrationAdapter()
        consume(
            restarted_harness,
            broker,
            termination_consumer(restarted_harness, adapter),
        )
        assert adapter.cancelled == [
            (execution.id, execution.attempt, persisted_session.runtime_reference)
        ]
        current = restarted_harness.executions.get_execution(execution.id)
        assert current is not None
        assert current.state is ExecutionState.CANCELLED
        assert current.cancellation_observed_at is not None


def test_termination_consumer_rejects_missing_causation(session: Session) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    harness.service.cancel(
        CancelExecutionCommand(
            actor=actor(),
            execution_id=execution.id,
            reason="operator request",
        )
    )
    command = cancellation_command(harness)
    malformed = replace(command, causation_id=None)
    broker = InMemoryBroker()
    broker.publish(malformed)

    consume(
        harness,
        broker,
        termination_consumer(harness, RecordingOrchestrationAdapter()),
        max_attempts=1,
    )

    assert broker.dead_letter_count() == 1
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.CANCELLED
