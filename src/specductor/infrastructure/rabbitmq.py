"""RabbitMQ implementation of the platform ``MessageBroker`` port.

The adapter is synchronous and uses publisher confirms, durable topology,
manual acknowledgements, bounded retry routing, and dead-letter routing. It is
transport only: PostgreSQL remains authoritative for business state.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from typing import Any

import pika

from specductor.application.ports import BrokerDelivery
from specductor.domain.messaging import OperationEnvelope
from specductor.infrastructure.broker import (
    DEFAULT_RABBITMQ_TOPOLOGY,
    BrokerUnavailableError,
    RabbitMqTopology,
)

RETRY_COUNT_HEADER = "x-retry-count"


class RabbitMqBroker:
    """A real RabbitMQ broker adapter with durable topology and confirms."""

    def __init__(
        self,
        url: str,
        *,
        topology: RabbitMqTopology | None = None,
        connect_timeout_seconds: int = 5,
        max_reconnect_attempts: int = 3,
        reconnect_delay_seconds: float = 1.0,
        max_delivery_attempts: int = 5,
    ) -> None:
        if not url.strip():
            raise ValueError("RabbitMQ URL must be non-empty")
        if max_reconnect_attempts < 1:
            raise ValueError("max_reconnect_attempts must be positive")
        if max_delivery_attempts < 1:
            raise ValueError("max_delivery_attempts must be positive")
        self._url = url
        self._topology = topology or DEFAULT_RABBITMQ_TOPOLOGY
        self._connect_timeout = connect_timeout_seconds
        self._max_reconnect_attempts = max_reconnect_attempts
        self._reconnect_delay = reconnect_delay_seconds
        self._max_delivery_attempts = max_delivery_attempts
        self._connection: pika.BlockingConnection | None = None
        self._channel: pika.adapters.blocking_connection.BlockingChannel | None = None
        self._deliveries: dict[str, tuple[Any, int, str]] = {}
        self._closed = False
        self._connect_with_bounds()

    @property
    def topology(self) -> RabbitMqTopology:
        """Return the declared platform topology."""
        return self._topology

    def publish(self, message: OperationEnvelope) -> None:
        """Publish a durable message and return only after broker confirmation."""
        exchange, routing_key = self._topology.route_for(message)
        self._publish_message(message, exchange, routing_key, {})

    def consume(self, queue: str, limit: int = 1) -> list[BrokerDelivery]:
        """Fetch deliveries with manual acknowledgement and malformed-message safety."""
        self._ensure_connection()
        assert self._channel is not None
        deliveries: list[BrokerDelivery] = []
        for _ in range(limit):
            try:
                method, properties, body = self._channel.basic_get(
                    queue=queue, auto_ack=False
                )
            except (pika.exceptions.AMQPError, OSError) as error:
                self._close()
                raise BrokerUnavailableError("RabbitMQ consume failed") from error
            if method is None:
                break
            delivery_tag = method.delivery_tag
            if delivery_tag is None:
                continue
            try:
                message = self._decode_message(body)
            except Exception:
                self._channel.basic_nack(delivery_tag=delivery_tag, requeue=False)
                continue
            token = str(delivery_tag)
            self._deliveries[token] = (self._channel, delivery_tag, queue)
            deliveries.append(
                BrokerDelivery(
                    message=message,
                    token=token,
                    attempts=_delivery_attempts(properties),
                )
            )
        return deliveries

    def acknowledge(self, delivery: BrokerDelivery) -> None:
        """Acknowledge a pending delivery."""
        entry = self._deliveries.pop(delivery.token, None)
        if entry is None:
            return
        channel, delivery_tag, _ = entry
        try:
            channel.basic_ack(delivery_tag=delivery_tag)
        except (pika.exceptions.AMQPError, OSError) as error:
            self._close()
            raise BrokerUnavailableError("RabbitMQ acknowledgement failed") from error

    def reject(self, delivery: BrokerDelivery, *, requeue: bool) -> None:
        """Retry through the retry queue or dead-letter the delivery."""
        entry = self._deliveries.pop(delivery.token, None)
        if entry is None:
            return
        channel, delivery_tag, _ = entry
        try:
            if requeue and delivery.attempts < self._max_delivery_attempts:
                self._publish_message(
                    delivery.message,
                    self._topology.retry_exchange.name,
                    delivery.message.message_type,
                    {RETRY_COUNT_HEADER: delivery.attempts},
                )
                channel.basic_ack(delivery_tag=delivery_tag)
            else:
                channel.basic_nack(delivery_tag=delivery_tag, requeue=False)
        except (pika.exceptions.AMQPError, OSError) as error:
            self._close()
            raise BrokerUnavailableError("RabbitMQ rejection failed") from error

    def is_available(self) -> bool:
        """Return whether the connection and channel are open."""
        return (
            self._connection is not None
            and self._connection.is_open
            and self._channel is not None
            and self._channel.is_open
        )

    def close(self) -> None:
        """Close the broker connection without deleting durable broker state.

        An explicitly closed adapter remains unavailable until ``reconnect``
        is called, even if the broker itself is reachable.
        """
        self._closed = True
        self._close()

    def reconnect(self) -> None:
        """Reconnect using the bounded connection policy."""
        self._closed = False
        self._close()
        self._connect_with_bounds()

    def declare_topology(self) -> None:
        """Declare the durable topology idempotently."""
        self._ensure_connection()
        assert self._channel is not None
        self._declare_topology(self._channel)

    def queue_depth(self, queue: str) -> int:
        """Return the number of ready messages in a queue."""
        self._ensure_connection()
        assert self._channel is not None
        try:
            declared = self._channel.queue_declare(queue=queue, passive=True)
        except (pika.exceptions.AMQPError, OSError) as error:
            self._close()
            raise BrokerUnavailableError("RabbitMQ queue inspection failed") from error
        return int(declared.method.message_count or 0)

    def dead_letter_count(self) -> int:
        """Return the number of messages waiting in the dead-letter queue."""
        return self.queue_depth("specductor.dead-letter")

    def purge(self, queue: str) -> int:
        """Purge a queue for controlled test cleanup."""
        self._ensure_connection()
        assert self._channel is not None
        try:
            purged = self._channel.queue_purge(queue=queue)
        except (pika.exceptions.AMQPError, OSError) as error:
            self._close()
            raise BrokerUnavailableError("RabbitMQ purge failed") from error
        return int(purged.method.message_count or 0)

    def _publish_message(
        self,
        message: OperationEnvelope,
        exchange: str,
        routing_key: str,
        headers: Mapping[str, object],
    ) -> None:
        self._ensure_connection()
        assert self._channel is not None
        body = json.dumps(message.to_mapping(), separators=(",", ":"), sort_keys=True).encode()
        properties = pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
            message_id=str(message.message_id),
            correlation_id=(
                None if message.correlation_id is None else str(message.correlation_id)
            ),
            type=message.message_type,
            timestamp=int(message.occurred_at.timestamp()),
            headers=dict(headers),
        )
        try:
            self._channel.basic_publish(
                exchange=exchange,
                routing_key=routing_key,
                body=body,
                properties=properties,
                mandatory=True,
            )
        except pika.exceptions.UnroutableError as error:
            raise BrokerUnavailableError("RabbitMQ message was not routable") from error
        except (pika.exceptions.AMQPError, OSError) as error:
            self._close()
            raise BrokerUnavailableError("RabbitMQ publication failed") from error

    def _decode_message(self, body: bytes | None) -> OperationEnvelope:
        if body is None:
            raise ValueError("message body is empty")
        decoded = json.loads(body)
        if not isinstance(decoded, Mapping):
            raise ValueError("message body must be an object")
        return OperationEnvelope.from_mapping(decoded)

    def _declare_topology(
        self, channel: pika.adapters.blocking_connection.BlockingChannel
    ) -> None:
        for exchange in self._topology.exchanges():
            channel.exchange_declare(
                exchange=exchange.name,
                exchange_type=exchange.exchange_type,
                durable=exchange.durable,
            )
        for queue in self._topology.queues:
            channel.queue_declare(
                queue=queue.name,
                durable=queue.durable,
                arguments=dict(queue.arguments),
            )
        for binding in self._topology.bindings:
            channel.queue_bind(
                queue=binding.queue,
                exchange=binding.exchange,
                routing_key=binding.routing_key,
            )

    def _connect_with_bounds(self) -> None:
        last_error: BaseException | None = None
        for attempt in range(self._max_reconnect_attempts):
            try:
                parameters = pika.URLParameters(self._url)
                parameters.blocked_connection_timeout = self._connect_timeout
                connection = pika.BlockingConnection(parameters)
                channel = connection.channel()
                self._declare_topology(channel)
                channel.confirm_delivery()
                self._connection = connection
                self._channel = channel
                return
            except (pika.exceptions.AMQPError, OSError) as error:
                last_error = error
                self._close()
                if attempt + 1 < self._max_reconnect_attempts:
                    time.sleep(self._reconnect_delay)
        raise BrokerUnavailableError("RabbitMQ connection failed") from last_error

    def _ensure_connection(self) -> None:
        if self._closed:
            raise BrokerUnavailableError("RabbitMQ broker is closed")
        if self.is_available():
            return
        self._close()
        self._connect_with_bounds()

    def _close(self) -> None:
        connection = self._connection
        self._connection = None
        self._channel = None
        self._deliveries.clear()
        if connection is not None and connection.is_open:
            try:
                connection.close()
            except (pika.exceptions.AMQPError, OSError):
                return


def _delivery_attempts(properties: pika.BasicProperties | None) -> int:
    headers = {} if properties is None else (properties.headers or {})
    raw = headers.get(RETRY_COUNT_HEADER, 0)
    try:
        return int(raw) + 1
    except (TypeError, ValueError):
        return 1
