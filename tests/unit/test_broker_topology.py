from specductor.domain.messaging import new_envelope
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
