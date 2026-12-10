import pytest

from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.errors import InvalidActorContextError, InvalidEnvelopeError
from specductor.domain.messaging import OperationEnvelope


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
        "actor": actor(),
        "payload": {"execution_id": "e-1"},
    }
    values.update(overrides)
    return OperationEnvelope(**values)  # type: ignore[arg-type]


def test_attributable_operation_requires_an_actor() -> None:
    with pytest.raises(InvalidActorContextError):
        envelope(actor=None)


def test_from_mapping_rejects_message_without_actor() -> None:
    mapping = envelope().to_mapping()
    del mapping["actor"]
    with pytest.raises(InvalidActorContextError):
        OperationEnvelope.from_mapping(mapping)


def test_system_operation_carries_a_named_system_actor() -> None:
    system_actor = ActorContext(
        actor_id="system-scheduler",
        actor_type=ActorType.SYSTEM,
        actor_source="control-plane",
        authorization_context="authz-1",
    )
    event = envelope(actor=system_actor)
    assert event.actor.actor_type is ActorType.SYSTEM
    assert event.actor.actor_id == "system-scheduler"


def test_origin_actor_propagates_across_asynchronous_envelope() -> None:
    produced = envelope()
    wire = produced.to_mapping()

    consumed = OperationEnvelope.from_mapping(wire)

    assert consumed.actor == produced.actor
    assert consumed.actor.actor_id == produced.actor.actor_id


def test_invalid_actor_type_in_envelope_is_rejected() -> None:
    mapping = envelope().to_mapping()
    actor_mapping = dict(mapping["actor"])  # type: ignore[arg-type]
    actor_mapping["actor_type"] = "robot"
    mapping["actor"] = actor_mapping

    with pytest.raises(InvalidActorContextError):
        OperationEnvelope.from_mapping(mapping)


def test_consumer_persists_the_same_actor_id() -> None:
    recorded: list[ActorContext] = []

    def audit_consumer(message: OperationEnvelope) -> None:
        recorded.append(message.actor)

    origin = envelope()
    audit_consumer(OperationEnvelope.from_mapping(origin.to_mapping()))

    assert [context.actor_id for context in recorded] == [origin.actor.actor_id]


def test_envelope_rejects_blank_metadata() -> None:
    with pytest.raises(InvalidEnvelopeError):
        envelope(message_type=" ")
