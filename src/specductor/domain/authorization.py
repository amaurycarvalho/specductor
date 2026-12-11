"""Privileged authorization contract for project lookup.

This contract is owned by the ``platform-security-governance`` capability. It
describes the trusted decision the Control Plane authentication and
authorization boundary produces for privileged administrative and audit lookup.
Project registration consumes the decision and never authenticates an actor,
evaluates authorization policy, or treats a caller-supplied scope, flag, or
parameter as privilege.

A decision is supplied by a trusted boundary, not by the caller. The project
registration application layer validates that the decision covers the requested
actor, operation, and privileged scope before it invokes a privileged repository
operation.
"""

from __future__ import annotations

from dataclasses import dataclass

from specductor.domain.actor import ActorContext

PRIVILEGED_PROJECT_LOOKUP_OPERATION = "project.privileged-lookup"
PRIVILEGED_PROJECT_LOOKUP_SCOPE = "projects:privileged-read"


@dataclass(frozen=True, slots=True)
class PrivilegedAuthorizationDecision:
    """A trusted decision that an actor may perform a privileged operation."""

    actor_id: str
    operation: str
    scope: str

    def __post_init__(self) -> None:
        for name in ("actor_id", "operation", "scope"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")

    def covers(self, actor: ActorContext, operation: str, scope: str) -> bool:
        """Return whether this decision authorizes the requested privileged operation."""
        return (
            self.actor_id == actor.actor_id and self.operation == operation and self.scope == scope
        )
