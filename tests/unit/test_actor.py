from pathlib import Path

import pytest

from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.errors import InvalidActorContextError

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "misc" / "actor-identity.md"


def actor(**overrides: object) -> ActorContext:
    values: dict[str, object] = {
        "actor_id": "user-1",
        "actor_type": ActorType.HUMAN,
        "actor_source": "control-plane",
        "authorization_context": "authz-1",
    }
    values.update(overrides)
    return ActorContext(**values)  # type: ignore[arg-type]


def test_actor_context_requires_every_field() -> None:
    complete = actor().to_mapping()
    for name in ("actor_id", "actor_type", "actor_source", "authorization_context"):
        incomplete = dict(complete)
        del incomplete[name]
        with pytest.raises(InvalidActorContextError):
            ActorContext.from_mapping(incomplete)


def test_actor_context_rejects_blank_or_non_text_fields() -> None:
    for name in ("actor_id", "actor_source", "authorization_context"):
        with pytest.raises(InvalidActorContextError):
            actor(**{name: "   "})
        with pytest.raises(InvalidActorContextError):
            actor(**{name: 123})


def test_actor_types_are_the_supported_set() -> None:
    assert {member.value for member in ActorType} == {"human", "system", "service"}

    for actor_type in ActorType:
        context = ActorContext.from_mapping(actor(actor_type=actor_type).to_mapping())
        assert context.actor_type is actor_type


def test_unknown_actor_type_is_rejected() -> None:
    with pytest.raises(InvalidActorContextError):
        ActorContext.from_mapping(
            {
                "actor_id": "user-1",
                "actor_type": "robot",
                "actor_source": "control-plane",
                "authorization_context": "authz-1",
            }
        )

    with pytest.raises(InvalidActorContextError):
        ActorType.parse(object())


def test_actor_context_mapping_round_trips() -> None:
    context = actor()
    reconstructed = ActorContext.from_mapping(context.to_mapping())
    assert reconstructed == context
    assert reconstructed.actor_id == context.actor_id


def test_identity_is_not_authorization() -> None:
    privileged = actor(actor_type=ActorType.SYSTEM, actor_id="system-reconciler")
    for field in ("permissions", "capabilities", "is_authorized", "approval"):
        assert not hasattr(privileged, field)


def test_documentation_states_identification_is_not_authorization() -> None:
    text = DOCS.read_text(encoding="utf-8")
    assert "Identification is not authorization" in text
    assert "never answers \"what is allowed\"" in text
    assert "The Control Plane evaluates authorization policy separately" in text
