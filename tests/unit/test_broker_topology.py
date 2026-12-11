from specductor.domain.messaging import MessageKind, new_envelope
from specductor.infrastructure.broker import (
    DEFAULT_BROKER_CREDENTIALS,
    DEFAULT_RABBITMQ_TOPOLOGY,
    InMemoryBroker,
)


def test_broker_credentials_are_separate_least_privilege_and_internal() -> None:
    components = {credential.component for credential in DEFAULT_BROKER_CREDENTIALS}
    assert len(components) == len(DEFAULT_BROKER_CREDENTIALS)
    assert all(credential.internal_only for credential in DEFAULT_BROKER_CREDENTIALS)
    assert all(
        credential.permissions and credential.permissions != frozenset({"*"})
        for credential in DEFAULT_BROKER_CREDENTIALS
    )


def test_mvp_topology_is_durable_and_dead_lettered() -> None:
    topology = DEFAULT_RABBITMQ_TOPOLOGY
    assert all(exchange.durable for exchange in topology.exchanges())
    assert all(queue.durable for queue in topology.queues)
    assert any(queue.dead_letter_exchange == "specductor.dlx" for queue in topology.queues)
    assert any(queue.name == "specductor.dead-letter" for queue in topology.queues)
    assert topology.retry_exchange.name == "specductor.retry"
    assert any(queue.name.endswith(".retry") for queue in topology.queues)
    assert {
        "specductor.execution.commands",
        "specductor.execution.events",
        "specductor.audit.events",
        "specductor.execution.commands.retry",
        "specductor.execution.cancellation.retry",
        "specductor.execution.timeout.retry",
        "specductor.execution.events.retry",
        "specductor.audit.events.retry",
        "specductor.dead-letter",
    } <= {queue.name for queue in topology.queues}


def test_bindings_cover_every_primary_and_retry_queue() -> None:
    topology = DEFAULT_RABBITMQ_TOPOLOGY
    bound_queues = {binding.queue for binding in topology.bindings}
    assert {queue.name for queue in topology.queues} <= bound_queues
    assert any(
        binding.exchange == "specductor.dlx"
        and binding.queue == "specductor.dead-letter"
        and binding.routing_key == "#"
        for binding in topology.bindings
    )


def test_message_routing_uses_platform_metadata() -> None:
    topology = DEFAULT_RABBITMQ_TOPOLOGY
    command = new_envelope(
        message_type="execution.requested",
        producer="control-plane",
        payload={},
        kind=MessageKind.COMMAND,
    )
    event = new_envelope(
        message_type="execution.completed",
        producer="adapter",
        payload={},
    )
    audit = new_envelope(
        message_type="audit.event",
        producer="audit-trail",
        payload={},
    )

    assert topology.route_for(command) == ("specductor.commands", "execution.requested")
    assert topology.queue_for(command) == "specductor.execution.commands"
    assert topology.retry_queue_for(command) == "specductor.execution.commands.retry"
    cancellation = new_envelope(
        message_type="execution.cancellation.requested",
        producer="control-plane",
        payload={},
        kind=MessageKind.COMMAND,
    )
    timeout = new_envelope(
        message_type="execution.timeout.requested",
        producer="control-plane",
        payload={},
        kind=MessageKind.COMMAND,
    )
    assert topology.queue_for(cancellation) == "specductor.execution.commands"
    assert topology.retry_queue_for(cancellation) == "specductor.execution.cancellation.retry"
    assert topology.queue_for(timeout) == "specductor.execution.commands"
    assert topology.retry_queue_for(timeout) == "specductor.execution.timeout.retry"
    assert topology.route_for(event) == ("specductor.events", "execution.completed")
    assert topology.queue_for(event) == "specductor.execution.events"
    assert topology.retry_queue_for(event) == "specductor.execution.events.retry"
    assert topology.queue_for(audit) == "specductor.audit.events"
    assert topology.retry_queue_for(audit) == "specductor.audit.events.retry"


def test_broker_restart_retains_durable_queues() -> None:
    broker = InMemoryBroker()
    message = new_envelope(
        message_type="execution.completed",
        producer="adapter",
        payload={},
    )
    broker.publish(message)
    broker.close()
    assert broker.is_available() is False
    broker.reconnect()
    assert broker.is_available() is True
    assert broker.queue_depth("specductor.execution.events") == 1
    assert broker.message_ids("specductor.execution.events") == (message.message_id,)
