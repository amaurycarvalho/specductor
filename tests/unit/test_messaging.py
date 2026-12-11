from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest

from specductor.application.messaging import AllowListMessagingPolicy, DenyAllMessagingPolicy
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.errors import InvalidEnvelopeError
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    MESSAGING_PUBLISH_OPERATION,
    ServiceIdentity,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import (
    MessageKind,
    OperationEnvelope,
    is_supported_schema,
    minimize_event_payload,
    new_envelope,
    schema_major,
)
from specductor.domain.redaction import REDACTED


def actor(actor_type: ActorType = ActorType.HUMAN) -> ActorContext:
    return ActorContext(
        actor_id="user-1",
        actor_type=actor_type,
        actor_source="control-plane",
        authorization_context="authz-1",
    )


def envelope(**overrides: object) -> OperationEnvelope:
    values: dict[str, object] = {
        "message_type": "execution.requested",
        "producer": "control-plane",
        "payload": {"execution_id": "e-1"},
        "actor_context": actor(),
        "kind": MessageKind.COMMAND,
    }
    values.update(overrides)
    return new_envelope(**values)  # type: ignore[arg-type]


def test_envelope_round_trips_actor_context() -> None:
    produced = envelope()
    wire = produced.to_mapping()

    consumed = OperationEnvelope.from_mapping(wire)

    assert consumed.actor_context == produced.actor_context
    assert consumed.message_id == produced.message_id
    assert consumed.kind is MessageKind.COMMAND


def test_received_actor_context_is_not_authentication() -> None:
    consumed = OperationEnvelope.from_mapping(envelope().to_mapping())
    assert consumed.actor_context is not None
    assert not hasattr(consumed.actor_context, "is_authorized")


def test_from_mapping_requires_mandatory_envelope_fields() -> None:
    mapping = envelope().to_mapping()
    del mapping["message_id"]

    with pytest.raises(InvalidEnvelopeError):
        OperationEnvelope.from_mapping(mapping)


def test_payload_rejects_sensitive_data() -> None:
    with pytest.raises(InvalidEnvelopeError):
        envelope(payload={"client_secret": "value"})


def test_unpermitted_payload_fields_are_removed() -> None:
    message = envelope(
        message_type="execution.completed",
        kind=MessageKind.EVENT,
        payload={
            "result": "ok",
            "actor_id": "spoofed",
            "policy_capabilities": ["host.root"],
        },
    )

    assert message.payload == {"result": "ok"}


def test_sensitive_values_are_redacted() -> None:
    message = envelope(
        message_type="execution.completed",
        payload={
            "result": "token ghp_abcdefghijklmnopqrstuvwxyz0123456789",
            "reason": "completed",
        },
    )

    assert message.payload["result"] == REDACTED
    assert message.payload["reason"] == "completed"


def test_event_payload_minimization_drops_unneeded_identity_fields() -> None:
    minimized = minimize_event_payload(
        {
            "attempt": 1,
            "sequence": 2,
            "reason": "done",
            "result": "ok",
            "evidence": [
                {
                    "kind": "artifact",
                    "reference": "artifact-1",
                    "operation": "deliver",
                    "description": "build output",
                    "execution_id": "execution-1",
                    "attempt": 1,
                    "correlation_id": "correlation-1",
                    "runtime_report_id": "report-1",
                    "unneeded": "drop",
                }
            ],
            "unneeded": "drop",
        }
    )

    assert minimized["sequence"] == 2
    assert minimized["reason"] == "done"
    assert minimized["result"] == "ok"
    assert "unneeded" not in minimized
    assert minimized["evidence"] == [
        {
            "kind": "artifact",
            "reference": "artifact-1",
            "operation": "deliver",
            "description": "build output",
        }
    ]


def test_schema_versioning_and_support() -> None:
    assert schema_major(1) == 1
    assert schema_major(1001) == 1
    assert is_supported_schema(1) is True
    assert is_supported_schema(1001) is True
    assert is_supported_schema(2) is False


def test_unsupported_major_schema_is_not_supported() -> None:
    message = OperationEnvelope(
        message_id=new_uuid7(),
        message_type="execution.requested",
        schema_version=2,
        occurred_at=datetime.now(UTC),
        producer="control-plane",
        payload={},
    )
    assert message.supported is False


def test_envelope_carries_conditional_identifiers() -> None:
    execution_id = new_uuid7()
    project_id = new_uuid7()
    repository_id = new_uuid7()
    correlation_id = new_uuid7()
    causation_id = new_uuid7()
    message = envelope(
        execution_id=execution_id,
        project_id=project_id,
        repository_id=repository_id,
        correlation_id=correlation_id,
        causation_id=causation_id,
    )
    mapping = message.to_mapping()
    assert mapping["execution_id"] == str(execution_id)
    assert mapping["project_id"] == str(project_id)
    assert mapping["repository_id"] == str(repository_id)
    assert mapping["correlation_id"] == str(correlation_id)
    assert mapping["causation_id"] == str(causation_id)


def test_envelope_rejects_blank_metadata() -> None:
    with pytest.raises(InvalidEnvelopeError):
        envelope(message_type=" ")


def test_envelope_timestamp_is_timezone_aware() -> None:
    message = OperationEnvelope(
        message_id=new_uuid7(),
        message_type="execution.requested",
        schema_version=1,
        occurred_at=datetime(2026, 12, 11, tzinfo=UTC),
        producer="control-plane",
        payload={},
    )
    assert message.occurred_at.tzinfo is not None
    assert isinstance(message.message_id, UUID)


def test_domain_layer_has_no_broker_dependency() -> None:
    domain = Path(__file__).resolve().parents[2] / "src" / "specductor" / "domain"
    for path in domain.glob("*.py"):
        imports = [
            line.strip().lower()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip().startswith(("import ", "from "))
        ]
        for forbidden in ("rabbitmq", "pika", "amqp"):
            assert not any(forbidden in line for line in imports)


def test_messaging_authorization_uses_service_identity_not_payload_claims() -> None:
    publisher = ServiceIdentity(
        service_id="control-plane",
        service_type="control-plane",
        permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
    )
    message = envelope(
        payload={
            "actor_id": "admin-1",
            "policy_capabilities": ["host.root"],
            "approval": "granted",
        },
        actor_context=actor(),
    )
    policy = AllowListMessagingPolicy(
        {publisher.service_id: frozenset({message.message_type})},
        {},
    )

    assert policy.can_publish(publisher, message)
    intruder = ServiceIdentity(
        service_id="intruder",
        service_type="service",
        permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
    )
    assert not policy.can_publish(intruder, message)

    consumer = ServiceIdentity(
        service_id="consumer",
        service_type="service",
        permitted_operations=frozenset({MESSAGING_CONSUME_OPERATION}),
    )
    assert not policy.can_consume(consumer, message)


def test_messaging_authorization_is_fail_closed_and_least_privilege() -> None:
    publisher = ServiceIdentity(
        service_id="control-plane",
        service_type="control-plane",
        permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
    )
    message = envelope()
    assert not DenyAllMessagingPolicy().can_publish(publisher, message)

    wildcard = AllowListMessagingPolicy(
        {publisher.service_id: frozenset({"*"})},
        {},
    )
    assert not wildcard.can_publish(publisher, message)

    missing_permission = ServiceIdentity(
        service_id=publisher.service_id,
        service_type="control-plane",
        permitted_operations=frozenset(),
    )
    scoped = AllowListMessagingPolicy(
        {publisher.service_id: frozenset({message.message_type})},
        {},
    )
    assert not scoped.can_publish(missing_permission, message)
