import pika
import pytest

from specductor.infrastructure.rabbitmq import (
    RETRY_COUNT_HEADER,
    RabbitMqBroker,
    _delivery_attempts,
)


def test_broker_rejects_empty_url_and_invalid_bounds() -> None:
    with pytest.raises(ValueError):
        RabbitMqBroker("")
    with pytest.raises(ValueError):
        RabbitMqBroker("amqp://example", max_reconnect_attempts=0)
    with pytest.raises(ValueError):
        RabbitMqBroker("amqp://example", max_delivery_attempts=0)


def test_delivery_attempts_uses_retry_header_and_fails_safe() -> None:
    assert _delivery_attempts(None) == 1
    assert _delivery_attempts(pika.BasicProperties(headers={})) == 1
    assert _delivery_attempts(pika.BasicProperties(headers={RETRY_COUNT_HEADER: 3})) == 4
    assert _delivery_attempts(pika.BasicProperties(headers={RETRY_COUNT_HEADER: "bad"})) == 1
