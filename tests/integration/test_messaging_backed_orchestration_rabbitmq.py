from __future__ import annotations

import contextlib
import os

import pytest
from sqlalchemy.orm import Session
from tests.orchestration_support import (
    COMMAND_CONSUMER,
    EVENT_CONSUMER,
    PUBLISHER,
    actor,
    build_harness,
    messaging_policy,
    register_project,
    request_execution,
    runtime_event,
)
from tests.support import RecordingOrchestrationAdapter

from specductor.application.execution import CancelExecutionCommand
from specductor.application.messaging import InboxProcessor, OutboxPublisher
from specductor.application.orchestration import (
    ConsumerUnitOfWork,
    ExecutionCommandConsumer,
    ExecutionEventConsumer,
    ExecutionTerminationConsumer,
)
from specductor.domain.execution import ExecutionState
from specductor.infrastructure.broker import DEFAULT_RABBITMQ_TOPOLOGY
from specductor.infrastructure.rabbitmq import RabbitMqBroker

RABBITMQ_URL = os.environ.get("TEST_RABBITMQ_URL")

if RABBITMQ_URL is None and os.environ.get("RABBITMQ_REQUIRE") != "1":
    pytestmark = [
        pytest.mark.rabbitmq,
        pytest.mark.skip(reason="TEST_RABBITMQ_URL is not configured"),
    ]
else:
    pytestmark = pytest.mark.rabbitmq


def rabbitmq_url() -> str:
    if RABBITMQ_URL is None:
        pytest.fail("TEST_RABBITMQ_URL is required for the RabbitMQ integration group")
    return RABBITMQ_URL


@pytest.fixture()
def broker() -> RabbitMqBroker:
    broker = RabbitMqBroker(
        rabbitmq_url(),
        reconnect_delay_seconds=0.05,
        max_reconnect_attempts=2,
    )
    for queue in DEFAULT_RABBITMQ_TOPOLOGY.queues:
        broker.purge(queue.name)
    try:
        yield broker
    finally:
        for queue in DEFAULT_RABBITMQ_TOPOLOGY.queues:
            with contextlib.suppress(Exception):
                broker.purge(queue.name)
        broker.close()


def test_dispatch_and_event_path_through_real_rabbitmq(
    session: Session,
    broker: RabbitMqBroker,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)

    published = OutboxPublisher(
        harness.outbox,
        broker,
        security=messaging_policy(),
        publisher=PUBLISHER,
    ).publish_pending()
    assert published.published == (harness.outbox.list_all()[0].message_id,)

    adapter = RecordingOrchestrationAdapter()
    command_consumer = ExecutionCommandConsumer(
        ConsumerUnitOfWork(harness.executions, harness.audit),
        harness.authorizer,
        adapter,
    )
    InboxProcessor(
        harness.inbox,
        broker,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume(
        "specductor.execution.commands",
        "execution-commands",
        command_consumer.handle,
    )

    assert len(adapter.dispatched) == 1
    sessions = harness.executions.sessions_for_execution(execution.id)
    assert sessions[0].runtime_reference is not None
    assert broker.queue_depth("specductor.execution.commands") == 0

    event = runtime_event(execution, "execution.provisioning", sequence=1)
    broker.publish(event)
    event_consumer = ExecutionEventConsumer(
        ConsumerUnitOfWork(harness.executions, harness.audit),
        harness.service,
    )
    InboxProcessor(
        harness.inbox,
        broker,
        security=messaging_policy(),
        consumer=EVENT_CONSUMER,
    ).consume(
        "specductor.execution.events",
        "execution-events",
        event_consumer.handle,
    )

    updated = harness.executions.get_execution(execution.id)
    assert updated is not None
    assert updated.state is ExecutionState.PROVISIONING
    assert harness.inbox.contains(event.message_id, "execution-events")
    assert broker.queue_depth("specductor.execution.events") == 0


def test_cancellation_command_through_real_rabbitmq(
    session: Session,
    broker: RabbitMqBroker,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    publisher = OutboxPublisher(
        harness.outbox,
        broker,
        security=messaging_policy(),
        publisher=PUBLISHER,
    )
    assert publisher.publish_pending().published

    dispatch_adapter = RecordingOrchestrationAdapter()
    InboxProcessor(
        harness.inbox,
        broker,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume(
        "specductor.execution.commands",
        "execution-commands",
        ExecutionCommandConsumer(
            ConsumerUnitOfWork(harness.executions, harness.audit),
            harness.authorizer,
            dispatch_adapter,
        ).handle,
    )
    persisted_session = harness.executions.sessions_for_execution(execution.id)[0]
    assert persisted_session.runtime_reference is not None

    harness.service.cancel(
        CancelExecutionCommand(
            actor=actor(),
            execution_id=execution.id,
            reason="operator request",
        )
    )
    assert publisher.publish_pending().published

    cancellation_adapter = RecordingOrchestrationAdapter()
    InboxProcessor(
        harness.inbox,
        broker,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume(
        "specductor.execution.commands",
        "execution-commands",
        ExecutionTerminationConsumer(
            ConsumerUnitOfWork(harness.executions, harness.audit),
            harness.authorizer,
            cancellation_adapter,
        ).handle,
    )

    assert cancellation_adapter.cancelled == [
        (execution.id, execution.attempt, persisted_session.runtime_reference)
    ]
    assert broker.queue_depth("specductor.execution.commands") == 0
    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.CANCELLED
    assert current.cancellation_observed_at is not None
