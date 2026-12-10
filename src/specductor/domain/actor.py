"""Actor identity contract.

Defines the minimum actor context that identifies the initiator of a Control
Plane operation. Actor identification answers "who initiated this operation" and
never "what is allowed": the context grants no capability, permission, or
approval. The Control Plane evaluates authorization policy separately after it
has the actor context and may deny an operation even for a privileged-looking
actor.

This contract validates structure only. Deserializing an actor context is not
authentication and is never proof of identity, trust, or authorization.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from specductor.domain.errors import InvalidActorContextError

_ACTOR_FIELDS = ("actor_id", "actor_type", "actor_source", "authorization_context")


class ActorType(StrEnum):
    """The supported origins of a Control Plane operation."""

    HUMAN = "human"
    SYSTEM = "system"
    SERVICE = "service"

    @classmethod
    def parse(cls, value: object) -> ActorType:
        """Return the actor type for a raw value, rejecting unknown values."""
        if isinstance(value, ActorType):
            return value
        if not isinstance(value, str):
            raise InvalidActorContextError("actor_type must be a string")
        try:
            return cls(value)
        except ValueError as error:
            allowed = ", ".join(member.value for member in cls)
            raise InvalidActorContextError(
                f"invalid actor_type {value!r}; expected one of: {allowed}"
            ) from error


@dataclass(frozen=True, slots=True)
class ActorContext:
    """The durable identity of the initiator of a Control Plane operation."""

    actor_id: str
    actor_type: ActorType
    actor_source: str
    authorization_context: str

    def __post_init__(self) -> None:
        for name in ("actor_id", "actor_source", "authorization_context"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise InvalidActorContextError(f"{name} must be a non-empty string")
        if not isinstance(self.actor_type, ActorType):
            raise InvalidActorContextError("actor_type must be an ActorType")

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> ActorContext:
        """Reconstruct an actor context from external data.

        This performs structural validation only and does not authenticate the
        actor.
        """
        missing = [name for name in _ACTOR_FIELDS if name not in data]
        if missing:
            raise InvalidActorContextError(
                f"missing required actor field(s): {', '.join(missing)}"
            )

        text_fields: dict[str, str] = {}
        for name in ("actor_id", "actor_source", "authorization_context"):
            raw = data[name]
            if not isinstance(raw, str):
                raise InvalidActorContextError(f"{name} must be a string")
            text_fields[name] = raw

        return cls(
            actor_id=text_fields["actor_id"],
            actor_type=ActorType.parse(data["actor_type"]),
            actor_source=text_fields["actor_source"],
            authorization_context=text_fields["authorization_context"],
        )

    def to_mapping(self) -> dict[str, str]:
        """Return a transport-neutral representation of the actor context."""
        return {
            "actor_id": self.actor_id,
            "actor_type": self.actor_type.value,
            "actor_source": self.actor_source,
            "authorization_context": self.authorization_context,
        }
