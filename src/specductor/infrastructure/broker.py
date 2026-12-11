"""Broker abstraction, RabbitMQ topology metadata, and an in-memory broker.

RabbitMQ-specific exchange, queue, routing, and durability details remain in the
infrastructure layer. Application code depends only on the ``MessageBroker``
port. The in-memory broker is a deterministic test double with the same durable
queue and acknowledgement semantics needed by the Outbox and Inbox.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from uuid import UUID

from specductor.application.ports import BrokerDelivery
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import MessageKind, OperationEnvelope


@dataclass(frozen=True, slots=True)
class ExchangeSpec:
    """A durable topic exchange declaration."""

    name: str
    durable: bool = True
    exchange_type: str = "topic"


@dataclass(frozen=True, slots=True)
class QueueSpec:
    """A durable queue declaration with bounded retry and dead-letter routing."""

    name: str
    durable: bool = True
    arguments: tuple[tuple[str, object], ...] = ()

    @property
    def dead_letter_exchange(self) -> str | None:
        """Return the configured dead-letter exchange, if any."""
        for key, value in self.arguments:
            if key == "x-dead-letter-exchange" and isinstance(value, str):
                return value
        return None


@dataclass(frozen=True, slots=True)
class BindingSpec:
    """A queue binding on a durable exchange."""

    exchange: str
    queue: str
    routing_key: str


@dataclass(frozen=True, slots=True)
class RabbitMqTopology:
    """The durable platform topology used by the real and in-memory brokers."""

    commands_exchange: ExchangeSpec = ExchangeSpec("specductor.commands")
    events_exchange: ExchangeSpec = ExchangeSpec("specductor.events")
    retry_exchange: ExchangeSpec = ExchangeSpec("specductor.retry")
    dead_letter_exchange: ExchangeSpec = ExchangeSpec("specductor.dlx")
    queues: tuple[QueueSpec, ...] = (
        QueueSpec(
            "specductor.execution.commands",
            arguments=(
                ("x-dead-letter-exchange", "specductor.dlx"),
                ("x-max-delivery-attempts", 5),
            ),
        ),
        QueueSpec(
            "specductor.execution.events",
            arguments=(
                ("x-dead-letter-exchange", "specductor.dlx"),
                ("x-max-delivery-attempts", 5),
            ),
        ),
        QueueSpec(
            "specductor.audit.events",
            arguments=(("x-dead-letter-exchange", "specductor.dlx"),),
        ),
        QueueSpec(
            "specductor.execution.commands.retry",
            arguments=(
                ("x-message-ttl", 1000),
                ("x-dead-letter-exchange", "specductor.commands"),
                ("x-dead-letter-routing-key", "execution.requested"),
            ),
        ),
        QueueSpec(
            "specductor.execution.cancellation.retry",
            arguments=(
                ("x-message-ttl", 1000),
                ("x-dead-letter-exchange", "specductor.commands"),
                ("x-dead-letter-routing-key", "execution.cancellation.requested"),
            ),
        ),
        QueueSpec(
            "specductor.execution.timeout.retry",
            arguments=(
                ("x-message-ttl", 1000),
                ("x-dead-letter-exchange", "specductor.commands"),
                ("x-dead-letter-routing-key", "execution.timeout.requested"),
            ),
        ),
        QueueSpec(
            "specductor.execution.events.retry",
            arguments=(
                ("x-message-ttl", 1000),
                ("x-dead-letter-exchange", "specductor.events"),
                ("x-dead-letter-routing-key", "execution.completed"),
            ),
        ),
        QueueSpec(
            "specductor.audit.events.retry",
            arguments=(
                ("x-message-ttl", 1000),
                ("x-dead-letter-exchange", "specductor.events"),
                ("x-dead-letter-routing-key", "audit.event"),
            ),
        ),
        QueueSpec("specductor.dead-letter"),
    )
    bindings: tuple[BindingSpec, ...] = (
        BindingSpec("specductor.commands", "specductor.execution.commands", "execution.requested"),
        BindingSpec(
            "specductor.commands",
            "specductor.execution.commands",
            "execution.cancellation.requested",
        ),
        BindingSpec(
            "specductor.commands",
            "specductor.execution.commands",
            "execution.timeout.requested",
        ),
        BindingSpec(
            "specductor.commands",
            "specductor.execution.commands",
            "workspace.cleanup.requested",
        ),
        BindingSpec("specductor.events", "specductor.execution.events", "execution.*"),
        BindingSpec("specductor.events", "specductor.audit.events", "audit.*"),
        BindingSpec(
            "specductor.retry",
            "specductor.execution.commands.retry",
            "execution.requested",
        ),
        BindingSpec(
            "specductor.retry",
            "specductor.execution.cancellation.retry",
            "execution.cancellation.requested",
        ),
        BindingSpec(
            "specductor.retry",
            "specductor.execution.timeout.retry",
            "execution.timeout.requested",
        ),
        BindingSpec("specductor.retry", "specductor.execution.events.retry", "execution.*"),
        BindingSpec("specductor.retry", "specductor.audit.events.retry", "audit.*"),
        BindingSpec("specductor.dlx", "specductor.dead-letter", "#"),
    )

    def exchanges(self) -> tuple[ExchangeSpec, ...]:
        """Return every declared exchange."""
        return (
            self.commands_exchange,
            self.events_exchange,
            self.retry_exchange,
            self.dead_letter_exchange,
        )

    def route_for(self, message: OperationEnvelope) -> tuple[str, str]:
        """Return the exchange and routing key for a message."""
        if message.kind is MessageKind.COMMAND:
            return self.commands_exchange.name, message.message_type
        return self.events_exchange.name, message.message_type

    def queue_for(self, message: OperationEnvelope) -> str:
        """Return the primary durable queue for a message."""
        if message.message_type.startswith("audit."):
            return "specductor.audit.events"
        if message.kind is MessageKind.COMMAND:
            return "specductor.execution.commands"
        return "specductor.execution.events"

    def retry_queue_for(self, message: OperationEnvelope) -> str:
        """Return the retry queue for a message."""
        if message.message_type.startswith("audit."):
            return "specductor.audit.events.retry"
        if message.message_type == "execution.cancellation.requested":
            return "specductor.execution.cancellation.retry"
        if message.message_type == "execution.timeout.requested":
            return "specductor.execution.timeout.retry"
        if message.kind is MessageKind.COMMAND:
            return "specductor.execution.commands.retry"
        return "specductor.execution.events.retry"


DEFAULT_RABBITMQ_TOPOLOGY = RabbitMqTopology()


@dataclass(frozen=True, slots=True)
class BrokerCredential:
    """A least-privilege broker credential description; never a secret value."""

    component: str
    username: str
    permissions: frozenset[str]
    internal_only: bool = True


DEFAULT_BROKER_CREDENTIALS = (
    BrokerCredential("control-plane", "cp-messaging", frozenset({"commands:write", "events:read"})),
    BrokerCredential(
        "hermes-adapter", "hermes-adapter", frozenset({"commands:read", "events:write"})
    ),
    BrokerCredential("provisioner", "provisioner", frozenset({"commands:read", "events:write"})),
    BrokerCredential("audit-worker", "audit-worker", frozenset({"audit:read"})),
)


class BrokerUnavailableError(RuntimeError):
    """Raised when a publish or consume is attempted while the broker is down."""


@dataclass
class _QueuedMessage:
    message: OperationEnvelope
    attempts: int = 0


class InMemoryBroker:
    """A deterministic broker double with durable queues and dead-lettering."""

    def __init__(self, topology: RabbitMqTopology | None = None) -> None:
        self.topology = topology or DEFAULT_RABBITMQ_TOPOLOGY
        self._available = True
        self._queues: dict[str, deque[_QueuedMessage]] = {
            queue.name: deque() for queue in self.topology.queues
        }
        self._in_flight: dict[str, tuple[str, _QueuedMessage]] = {}
        self._dead_letters: deque[OperationEnvelope] = deque()

    def publish(self, message: OperationEnvelope) -> None:
        """Publish a durable message to the queue chosen by message type."""
        if not self._available:
            raise BrokerUnavailableError("broker is unavailable")
        queue = self._queue_for(message)
        self._queues.setdefault(queue, deque()).append(_QueuedMessage(message=message))

    def consume(self, queue: str, limit: int = 1) -> list[BrokerDelivery]:
        """Return pending deliveries and hold them in flight until acknowledged."""
        if not self._available:
            raise BrokerUnavailableError("broker is unavailable")
        pending = self._queues.setdefault(queue, deque())
        deliveries: list[BrokerDelivery] = []
        for _ in range(limit):
            if not pending:
                break
            queued = pending.popleft()
            queued.attempts += 1
            token = str(new_uuid7())
            self._in_flight[token] = (queue, queued)
            deliveries.append(
                BrokerDelivery(
                    message=queued.message,
                    token=token,
                    attempts=queued.attempts,
                )
            )
        return deliveries

    def acknowledge(self, delivery: BrokerDelivery) -> None:
        """Acknowledge and remove an in-flight delivery."""
        self._in_flight.pop(delivery.token, None)

    def reject(self, delivery: BrokerDelivery, *, requeue: bool) -> None:
        """Reject a delivery, requeueing it or moving it to the dead-letter queue."""
        entry = self._in_flight.pop(delivery.token, None)
        if entry is None:
            return
        queue, queued = entry
        if requeue:
            self._queues.setdefault(queue, deque()).appendleft(queued)
        else:
            self._dead_letters.append(queued.message)

    def is_available(self) -> bool:
        """Return whether the broker is reachable."""
        return self._available

    def close(self) -> None:
        """Mark the broker unavailable without deleting durable messages."""
        self._available = False

    def reconnect(self) -> None:
        """Restore broker availability while retaining durable queues."""
        self._available = True

    def queue_depth(self, queue: str) -> int:
        """Return the number of pending messages in a queue."""
        return len(self._queues.get(queue, ()))

    def dead_letter_count(self) -> int:
        """Return the number of dead-lettered messages."""
        return len(self._dead_letters)

    def dead_letters(self) -> tuple[OperationEnvelope, ...]:
        """Return dead-lettered messages for operator inspection."""
        return tuple(self._dead_letters)

    def in_flight_count(self) -> int:
        """Return the number of unacknowledged deliveries."""
        return len(self._in_flight)

    def message_ids(self, queue: str) -> tuple[UUID, ...]:
        """Return the message identifiers currently waiting in a queue."""
        return tuple(item.message.message_id for item in self._queues.get(queue, ()))

    def _queue_for(self, message: OperationEnvelope) -> str:
        return self.topology.queue_for(message)
