"""Trusted authorization contracts.

This module is owned by the ``platform-security-governance`` capability. It
defines the trusted decisions the Control Plane authentication and
authorization boundary produces for privileged lookup and governed execution
operations. Application services consume these decisions and never
authenticate an actor, evaluate authorization policy, or treat a
caller-supplied scope, flag, capability, or parameter as privilege.

A decision is supplied by a trusted boundary, not by the caller. The consuming
application layer validates that the decision covers the requested actor,
project, operation, and target before it acts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from specductor.domain.actor import ActorContext

PRIVILEGED_PROJECT_LOOKUP_OPERATION = "project.privileged-lookup"
PRIVILEGED_PROJECT_LOOKUP_SCOPE = "projects:privileged-read"


class ExecutionOperation(StrEnum):
    """Governed execution operations that require a trusted decision."""

    REQUEST = "execution.request"
    CANCEL = "execution.cancel"
    TIMEOUT = "execution.timeout"
    REPORT = "execution.report"
    RECOVERY = "execution.recovery"
    RECONCILE = "execution.reconcile"
    APPROVAL_REQUEST = "execution.approval.request"
    APPROVAL_DECIDE = "execution.approval.decide"
    POLICY_ADMIN = "policy.admin"


class AuthorizationOutcome(StrEnum):
    """The decision outcome produced by the trusted authorization boundary."""

    ALLOW = "allow"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class ExecutionAuthorizationDecision:
    """A trusted decision covering one execution operation."""

    actor_id: str
    project_id: UUID
    operation: str
    target: str
    authorized_capabilities: frozenset[str]
    outcome: AuthorizationOutcome
    issued_at: datetime
    expires_at: datetime
    decision_id: UUID
    correlation_id: UUID

    def __post_init__(self) -> None:
        for name in ("actor_id", "operation", "target"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not isinstance(self.project_id, UUID):
            raise ValueError("project_id must be a UUID")
        if not isinstance(self.decision_id, UUID) or not isinstance(self.correlation_id, UUID):
            raise ValueError("decision and correlation identifiers must be UUIDs")
        if not isinstance(self.outcome, AuthorizationOutcome):
            raise ValueError("outcome must be an AuthorizationOutcome")
        if not isinstance(self.authorized_capabilities, frozenset):
            raise ValueError("authorized_capabilities must be a frozenset")
        if not all(
            isinstance(capability, str) and capability.strip()
            for capability in self.authorized_capabilities
        ):
            raise ValueError("authorized capabilities must be non-empty strings")
        if self.issued_at.tzinfo is None or self.expires_at.tzinfo is None:
            raise ValueError("decision timestamps must be timezone-aware")
        if self.expires_at <= self.issued_at:
            raise ValueError("decision expiry must follow its issue time")

    def is_valid_at(self, now: datetime | None = None) -> bool:
        """Return whether the decision is currently within its validity window."""
        current = now or datetime.now(UTC)
        return self.issued_at <= current < self.expires_at

    def covers(
        self,
        actor: ActorContext,
        project_id: UUID,
        operation: str,
        target: str,
        *,
        now: datetime | None = None,
        requested_capabilities: frozenset[str] = frozenset(),
    ) -> bool:
        """Return whether this decision authorizes the requested operation."""
        return (
            self.outcome is AuthorizationOutcome.ALLOW
            and self.actor_id == actor.actor_id
            and self.project_id == project_id
            and self.operation == operation
            and self.target == target
            and self.is_valid_at(now)
            and requested_capabilities <= self.authorized_capabilities
        )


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
