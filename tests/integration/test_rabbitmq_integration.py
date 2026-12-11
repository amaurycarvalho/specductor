from __future__ import annotations

import contextlib
import json
import os
import time
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pika
import pytest
from sqlalchemy.orm import Session, sessionmaker

from specductor.application.messaging import (
    AllowListMessagingPolicy,
    InboxProcessor,
    OutboxPublisher,
)
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    MESSAGING_PUBLISH_OPERATION,
    ServiceIdentity,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import (
    MessageKind,
    OperationEnvelope,
    OutboxRecord,
    OutboxStatus,
)
from specductor.infrastructure.broker import DEFAULT_RABBITMQ_TOPOLOGY
from specductor.infrastructure.messaging_repository import (
    SqlAlchemyInboxStore,
    SqlAlchemyOutboxStore,
)
from specductor.infrastructure.rabbitmq import RabbitMqBroker

RABBITMQ_URL = os.environ.get("TEST_RABBITMQ_URL")

if RABBITMQ_URL is None and os.environ.get("RABBITMQ_REQUIRE") != "1":
    pytestmark = [
        pytest.mark.rabbitmq,
        pytest.mark.skip(reason="TEST_RABBITMQ_URL is not configured"),
    ]
else:
    pytestmark = pytest.mark.rabbitmq

PUBLISHER = ServiceIdentity(
    service_id="control-plane",
    service_type="control-plane",
    permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
)
CONSUMER = ServiceIdentity(
    service_id="execution-consumer",
    service_type="execution-consumer",
    permitted_operations=frozenset({MESSAGING_CONSUME_OPERATION}),
)


def rabbitmq_url() -> str:
    if RABBITMQ_URL is None:
        pytest.fail("TEST_RABBITMQ_URL is required for the RabbitMQ integration group")
    return RABBITMQ_URL


def messaging_policy() -> AllowListMessagingPolicy:
    return AllowListMessagingPolicy(
        publishers={
            PUBLISHER.service_id: frozenset(
                {"execution.requested", "execution.completed", "audit.event"}
            )
        },
        consumers={
            CONSUMER.service_id: frozenset(
                {"execution.requested", "execution.completed", "execution.failed"}
            )
        },
    )


def event_message(
    message_type: str = "execution.completed",
    *,
    schema_version: int = 1,
) -> OperationEnvelope:
    return OperationEnvelope(
        message_id=new_uuid7(),
        message_type=message_type,
        schema_version=schema_version,
        occurred_at=datetime.now(UTC),
        producer="control-plane",
        payload={"result": "ok"},
        kind=MessageKind.EVENT,
    )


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


def wait_for_depth(broker: RabbitMqBroker, queue: str, expected: int, timeout: float = 8.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if broker.queue_depth(queue) == expected:
            return
        time.sleep(0.1)
    assert broker.queue_depth(queue) == expected


def test_connectivity_topology_and_repeated_initialization(broker: RabbitMqBroker) -> None:
    assert broker.is_available()
    broker.declare_topology()
    broker.declare_topology()
    for queue in DEFAULT_RABBITMQ_TOPOLOGY.queues:
        assert broker.queue_depth(queue.name) == 0


def test_publish_confirm_consume_ack_and_reconnect(broker: RabbitMqBroker) -> None:
    message = event_message()
    broker.publish(message)
    assert broker.queue_depth("specductor.execution.events") == 1

    deliveries = broker.consume("specductor.execution.events")
    assert len(deliveries) == 1
    assert deliveries[0].message.message_id == message.message_id
    assert deliveries[0].attempts == 1

    broker.close()
    assert broker.is_available() is False
    broker.reconnect()
    assert broker.is_available() is True
    assert broker.queue_depth("specductor.execution.events") == 1

    deliveries = broker.consume("specductor.execution.events")
    assert len(deliveries) == 1
    broker.acknowledge(deliveries[0])
    assert broker.queue_depth("specductor.execution.events") == 0


def test_client_restart_redelivers_unacknowledged_message(
    broker: RabbitMqBroker,
) -> None:
    message = event_message()
    broker.publish(message)
    broker.consume("specductor.execution.events")[0]
    broker.close()

    replacement = RabbitMqBroker(
        rabbitmq_url(),
        reconnect_delay_seconds=0.05,
        max_reconnect_attempts=2,
    )
    try:
        wait_for_depth(replacement, "specductor.execution.events", 1)
        redelivered = replacement.consume("specductor.execution.events")[0]
        assert redelivered.message.message_id == message.message_id
        replacement.acknowledge(redelivered)
        assert replacement.queue_depth("specductor.execution.events") == 0
    finally:
        replacement.close()


def test_retry_delay_and_dead_letter_visibility(broker: RabbitMqBroker) -> None:
    message = event_message()
    broker.publish(message)
    delivery = broker.consume("specductor.execution.events")[0]

    broker.reject(delivery, requeue=True)
    assert broker.queue_depth("specductor.execution.events.retry") == 1

    wait_for_depth(broker, "specductor.execution.events", 1)
    retried = broker.consume("specductor.execution.events")[0]
    assert retried.attempts == 2
    broker.reject(retried, requeue=False)
    wait_for_depth(broker, "specductor.dead-letter", 1)
    assert broker.dead_letter_count() == 1


def test_malformed_message_is_dead_lettered(broker: RabbitMqBroker) -> None:
    assert broker._channel is not None  # noqa: SLF001 - deliberate broker-level poison test
    broker._channel.basic_publish(  # noqa: SLF001
        exchange="specductor.events",
        routing_key="execution.completed",
        body=json.dumps({"not": "an envelope"}).encode(),
        properties=pika.BasicProperties(delivery_mode=2),
        mandatory=True,
    )

    assert broker.consume("specductor.execution.events") == []
    wait_for_depth(broker, "specductor.dead-letter", 1)
    assert broker.dead_letter_count() == 1


def test_outbox_atomic_commit_rollback_and_confirmed_publication(
    session: Session,
    broker: RabbitMqBroker,
) -> None:
    outbox = SqlAlchemyOutboxStore(session)
    publisher = OutboxPublisher(
        outbox,
        broker,
        security=messaging_policy(),
        publisher=PUBLISHER,
    )

    rolled_back = OutboxRecord(message=event_message())
    outbox.add(rolled_back)
    outbox.rollback()
    assert outbox.list_all() == []
    assert broker.queue_depth("specductor.execution.events") == 0

    committed = OutboxRecord(message=event_message())
    outbox.add(committed)
    outbox.commit()
    report = publisher.publish_pending()
    assert report.published == (committed.message_id,)
    assert broker.queue_depth("specductor.execution.events") == 1

    duplicate = publisher.publish_pending()
    assert duplicate.published == ()
    assert broker.queue_depth("specductor.execution.events") == 1


def test_outbox_failure_recovery_and_cleanup(
    session: Session,
    broker: RabbitMqBroker,
) -> None:
    outbox = SqlAlchemyOutboxStore(session)
    publisher = OutboxPublisher(
        outbox,
        broker,
        retry_delay_seconds=0,
        security=messaging_policy(),
        publisher=PUBLISHER,
    )
    record = OutboxRecord(message=event_message())
    outbox.add(record)
    outbox.commit()

    broker.close()
    failed = OutboxPublisher(
        outbox,
        broker,
        retry_delay_seconds=0,
        security=messaging_policy(),
        publisher=PUBLISHER,
    ).publish_pending()
    assert failed.failed == (record.message_id,)
    assert outbox.get(record.message_id).status is OutboxStatus.FAILED  # type: ignore[union-attr]

    broker.reconnect()
    recovered = publisher.publish_pending()
    assert recovered.published == (record.message_id,)
    assert outbox.get(record.message_id).status is OutboxStatus.PUBLISHED  # type: ignore[union-attr]

    pending = OutboxRecord(message=event_message())
    outbox.add(pending)
    outbox.commit()
    assert outbox.cleanup_published(datetime.now(UTC) + timedelta(seconds=1)) == 1
    assert outbox.get(pending.message_id) is not None


def test_inbox_new_duplicate_and_failure_before_commit(
    session: Session,
    broker: RabbitMqBroker,
) -> None:
    inbox = SqlAlchemyInboxStore(session)
    message = event_message()
    broker.publish(message)
    calls: list[OperationEnvelope] = []
    processor = InboxProcessor(
        inbox,
        broker,
        security=messaging_policy(),
        consumer=CONSUMER,
        max_attempts=5,
    )

    processor.consume("specductor.execution.events", "rabbitmq-test", calls.append)
    assert len(calls) == 1
    assert inbox.count() == 1
    assert broker.queue_depth("specductor.execution.events") == 0

    broker.publish(message)
    processor.consume("specductor.execution.events", "rabbitmq-test", calls.append)
    assert len(calls) == 1
    assert inbox.count() == 1

    failing = event_message("execution.failed")
    broker.publish(failing)

    def fail(_: OperationEnvelope) -> None:
        raise RuntimeError("transient failure")

    processor.consume("specductor.execution.events", "rabbitmq-test", fail)
    assert inbox.count() == 1
    wait_for_depth(broker, "specductor.execution.events", 1)

    processor.consume("specductor.execution.events", "rabbitmq-test", calls.append)
    assert len(calls) == 2
    assert inbox.count() == 2


def test_unsupported_schema_is_rejected_by_consumer(
    session: Session,
    broker: RabbitMqBroker,
) -> None:
    inbox = SqlAlchemyInboxStore(session)
    message = event_message(schema_version=2)
    broker.publish(message)
    calls: list[OperationEnvelope] = []
    processor = InboxProcessor(
        inbox,
        broker,
        security=messaging_policy(),
        consumer=CONSUMER,
    )

    processor.consume("specductor.execution.events", "rabbitmq-test", calls.append)
    assert calls == []
    assert inbox.contains(message.message_id, "rabbitmq-test:unsupported-schema")
    wait_for_depth(broker, "specductor.dead-letter", 1)
    assert broker.dead_letter_count() == 1


def test_concurrent_outbox_publishers_publish_once(
    engine,
    broker: RabbitMqBroker,
) -> None:
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as setup:
        outbox = SqlAlchemyOutboxStore(setup)
        record = OutboxRecord(message=event_message())
        outbox.add(record)
        outbox.commit()

    barrier = Barrier(2)
    outcomes: list[tuple[object, ...]] = []

    def publish() -> None:
        with factory() as competing:
            competing_outbox = SqlAlchemyOutboxStore(competing)
            barrier.wait(timeout=10)
            report = OutboxPublisher(
                competing_outbox,
                broker,
                security=messaging_policy(),
                publisher=PUBLISHER,
            ).publish_pending()
            outcomes.append(report.published)

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(publish), pool.submit(publish)]
        for future in futures:
            future.result()

    assert sum(1 for published in outcomes if published) == 1
    assert broker.queue_depth("specductor.execution.events") == 1
