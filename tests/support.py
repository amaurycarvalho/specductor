"""Shared deterministic test doubles and fixtures for authorization tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.authorization import (
    AuthorizationOutcome,
    ExecutionAuthorizationDecision,
)
from specductor.domain.execution import DispatchEnvelope, PlatformEventType, map_runtime_event
from specductor.domain.ids import new_uuid7
from specductor.integration.orchestration import (
    RuntimeAcceptance,
    RuntimeEvent,
    TranslatedDispatch,
)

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


class RecordingOrchestrationAdapter:
    """A test-only adapter double that records calls without runtime acceptance."""

    def __init__(self) -> None:
        self.translated: list[DispatchEnvelope] = []
        self.dispatched: list[DispatchEnvelope] = []
        self.cancelled: list[tuple[object, int, str | None]] = []
        self.events: list[RuntimeEvent] = []
        self.approvals: list[tuple[object, int, str]] = []
        self.approval_resolutions: list[dict[str, object]] = []
        self.recoveries: list[tuple[object, int]] = []

    def translate_dispatch(self, envelope: DispatchEnvelope) -> TranslatedDispatch:
        self.translated.append(envelope)
        return TranslatedDispatch(
            runtime="recording",
            runtime_version="test-only",
            execution_id=envelope.execution_id,
            attempt=envelope.attempt,
            workspace_reference=envelope.workspace_reference,
            requested_operation=envelope.requested_operation,
            objective=envelope.objective,
            specification_reference=envelope.specification_reference,
            authorized_capabilities=envelope.authorized_capabilities,
            approval_requirements=envelope.approval_requirements,
            correlation_id=envelope.correlation_id,
            tracing_id=envelope.tracing_id,
        )

    def dispatch(self, envelope: DispatchEnvelope) -> RuntimeAcceptance:
        self.dispatched.append(envelope)
        return RuntimeAcceptance(
            runtime="recording",
            runtime_version="test-only",
            execution_id=envelope.execution_id,
            attempt=envelope.attempt,
            runtime_reference=f"recording://executions/{envelope.execution_id}/{envelope.attempt}",
        )

    def cancel(
        self,
        execution_id: object,
        attempt: int,
        runtime_reference: str | None = None,
    ) -> None:
        self.cancelled.append((execution_id, attempt, runtime_reference))

    def request_approval(self, execution_id: object, attempt: int, operation: str) -> None:
        self.approvals.append((execution_id, attempt, operation))

    def resolve_approval(
        self,
        *,
        execution_id: object,
        attempt: int,
        operation: str,
        approval_id: object,
        granted: bool,
        reason: str,
    ) -> None:
        self.approval_resolutions.append(
            {
                "execution_id": execution_id,
                "attempt": attempt,
                "operation": operation,
                "approval_id": approval_id,
                "granted": granted,
                "reason": reason,
            }
        )

    def deliver_event(self, event: RuntimeEvent) -> None:
        self.events.append(event)

    def recover(self, execution_id: object, attempt: int) -> None:
        self.recoveries.append((execution_id, attempt))

    def translate_event(self, event: RuntimeEvent) -> PlatformEventType | None:
        return map_runtime_event(event.name)
