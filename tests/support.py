"""Shared deterministic test doubles and fixtures for authorization tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.authorization import (
    AuthorizationOutcome,
    ExecutionAuthorizationDecision,
)
from specductor.domain.ids import new_uuid7

ALLOWED_CAPABILITIES = frozenset({"repo.read"})


class AllowAllExecutionAuthorizer:
    """Deterministic authorizer for tests that are not exercising policy denial."""

    def __init__(self, capabilities: frozenset[str] = ALLOWED_CAPABILITIES) -> None:
        self.capabilities = capabilities
        self.calls: list[dict[str, object]] = []

    def authorize(
        self,
        *,
        actor: ActorContext,
        project_id: UUID,
        operation: str,
        target: str,
        requested_capabilities: frozenset[str] = frozenset(),
        correlation_id: UUID | None = None,
        now: datetime | None = None,
    ) -> ExecutionAuthorizationDecision:
        current = now or datetime.now(UTC)
        self.calls.append(
            {
                "actor": actor,
                "project_id": project_id,
                "operation": operation,
                "target": target,
                "requested_capabilities": requested_capabilities,
            }
        )
        return ExecutionAuthorizationDecision(
            actor_id=actor.actor_id,
            project_id=project_id,
            operation=operation,
            target=target,
            authorized_capabilities=self.capabilities,
            outcome=AuthorizationOutcome.ALLOW,
            issued_at=current,
            expires_at=current + timedelta(minutes=5),
            decision_id=new_uuid7(),
            correlation_id=correlation_id or new_uuid7(),
        )
