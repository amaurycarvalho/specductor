"""Trusted execution authorization adapters and policy administration.

The execution application layer consumes the :class:`ExecutionAuthorizer`
port. This module provides the MVP adapter over persisted project-scoped policy
and the explicitly authorized administration path. It does not implement a
second policy engine or accept caller-supplied policy claims.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from specductor.application.audit import AuditService
from specductor.application.ports import (
    ExecutionPolicyStore,
    PolicyAdministrationAuthorizer,
)
from specductor.domain.actor import ActorContext
from specductor.domain.audit import AuditEvent, AuditOutcome
from specductor.domain.authorization import (
    AuthorizationOutcome,
    ExecutionAuthorizationDecision,
    ExecutionOperation,
)
from specductor.domain.errors import PolicyAdministrationDeniedError
from specductor.domain.ids import new_uuid7


class DenyAllExecutionAuthorizer:
    """Fail-closed authorizer used when no trusted policy source is configured."""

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
    ) -> ExecutionAuthorizationDecision | None:
        return None


class ExecutionPolicyAdapter:
    """Return trusted decisions from persisted project-scoped policy data."""

    def __init__(
        self,
        store: ExecutionPolicyStore,
        *,
        decision_ttl_seconds: int = 300,
    ) -> None:
        if decision_ttl_seconds < 1:
            raise ValueError("decision_ttl_seconds must be positive")
        self._store = store
        self._ttl = timedelta(seconds=decision_ttl_seconds)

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
    ) -> ExecutionAuthorizationDecision | None:
        """Return an allow decision when persisted policy covers the operation.

        Caller-supplied capabilities are not used as authority. The application
        layer compares requested capabilities with the decision's trusted set.
        Any policy read failure yields no decision and therefore fails closed.
        """
        current = now or datetime.now(UTC)
        try:
            has_permission = self._store.actor_has_permission(
                actor.actor_id, project_id, operation
            )
            if not has_permission:
                return None
            capabilities = self._store.authorized_capabilities(project_id, operation)
        except Exception:
            return None
        return ExecutionAuthorizationDecision(
            actor_id=actor.actor_id,
            project_id=project_id,
            operation=operation,
            target=target,
            authorized_capabilities=frozenset(capabilities),
            outcome=AuthorizationOutcome.ALLOW,
            issued_at=current,
            expires_at=current + self._ttl,
            decision_id=new_uuid7(),
            correlation_id=correlation_id or new_uuid7(),
        )


class DenyAllPolicyAdministrationAuthorizer:
    """Fail-closed policy administration boundary."""

    def authorize(self, actor: ActorContext, operation: str, project_id: UUID) -> bool:
        return False


class ConfiguredPolicyAdministrationAuthorizer:
    """Trusted configured administrator allow-list for MVP bootstrap.

    This is a concrete trusted boundary, not caller input. A deployment can
    replace it with an external administrative IAM adapter behind the same
    port.
    """

    def __init__(self, administrator_ids: frozenset[str]) -> None:
        self._administrators = administrator_ids

    def authorize(self, actor: ActorContext, operation: str, project_id: UUID) -> bool:
        return actor.actor_id in self._administrators


@dataclass(frozen=True, slots=True)
class PolicyGrant:
    """One project-scoped actor permission and optional capability policy."""

    project_id: UUID
    actor_id: str
    operation: str
    capabilities: frozenset[str] = frozenset()


class PolicyAdministrationService:
    """Administer trusted execution policy through an authorized operation."""

    def __init__(
        self,
        store: ExecutionPolicyStore,
        authorizer: PolicyAdministrationAuthorizer,
        audit: AuditService | None = None,
    ) -> None:
        self._store = store
        self._authorizer = authorizer
        self._audit = audit

    def grant_actor(
        self,
        actor: ActorContext,
        project_id: UUID,
        operation: str,
        capabilities: frozenset[str] | None = None,
        *,
        target_actor_id: str,
    ) -> None:
        """Grant a project-scoped operation permission to a target actor."""
        self._administer(
            actor,
            project_id,
            action="policy.admin.grant",
            apply=lambda: self._grant(
                project_id, target_actor_id, operation, capabilities
            ),
            metadata={"target_actor": target_actor_id, "target_operation": operation},
        )

    def revoke_actor(
        self,
        actor: ActorContext,
        project_id: UUID,
        operation: str,
        *,
        target_actor_id: str,
    ) -> None:
        """Revoke a project-scoped operation permission from a target actor."""
        self._administer(
            actor,
            project_id,
            action="policy.admin.revoke",
            apply=lambda: self._store.revoke_actor_permission(
                target_actor_id, project_id, operation
            ),
            metadata={"target_actor": target_actor_id, "target_operation": operation},
        )

    def set_capability_policy(
        self,
        actor: ActorContext,
        project_id: UUID,
        operation: str,
        capabilities: frozenset[str],
    ) -> None:
        """Replace the capability policy for a project operation."""
        self._administer(
            actor,
            project_id,
            action="policy.admin.capabilities",
            apply=lambda: self._store.replace_capability_policy(
                project_id, operation, capabilities
            ),
            metadata={
                "target_operation": operation,
                "capabilities": sorted(capabilities),
            },
        )

    def bootstrap(self, actor: ActorContext, grants: tuple[PolicyGrant, ...]) -> None:
        """Install initial project-scoped permissions and capability policy."""
        if not grants:
            return
        project_id = grants[0].project_id
        if any(grant.project_id != project_id for grant in grants):
            raise ValueError("a bootstrap operation must target one project")

        def apply() -> None:
            for grant in grants:
                self._grant(
                    grant.project_id,
                    grant.actor_id,
                    grant.operation,
                    grant.capabilities,
                )

        self._administer(
            actor,
            project_id,
            action="policy.admin.bootstrap",
            apply=apply,
            metadata={"grants": len(grants)},
        )

    def _grant(
        self,
        project_id: UUID,
        actor_id: str,
        operation: str,
        capabilities: frozenset[str] | None,
    ) -> None:
        self._store.grant_actor_permission(actor_id, project_id, operation)
        if capabilities is not None:
            self._store.replace_capability_policy(project_id, operation, capabilities)

    def _administer(
        self,
        actor: ActorContext,
        project_id: UUID,
        *,
        action: str,
        apply: Callable[[], None],
        metadata: dict[str, object],
    ) -> None:
        correlation_id = new_uuid7()
        try:
            authorized = self._authorizer.authorize(
                actor, ExecutionOperation.POLICY_ADMIN, project_id
            )
        except Exception:
            authorized = False
        if not authorized:
            self._record(
                actor,
                project_id,
                action,
                AuditOutcome.DENIED,
                correlation_id,
                metadata,
            )
            self._store.commit()
            raise PolicyAdministrationDeniedError(actor.actor_id)
        try:
            apply()
            self._record(
                actor,
                project_id,
                action,
                AuditOutcome.SUCCESS,
                correlation_id,
                metadata,
            )
            self._store.commit()
        except Exception:
            self._store.rollback()
            raise

    def _record(
        self,
        actor: ActorContext,
        project_id: UUID,
        action: str,
        outcome: AuditOutcome,
        correlation_id: UUID,
        metadata: dict[str, object],
    ) -> None:
        if self._audit is None:
            return
        self._audit.record(
            AuditEvent(
                entity_type="policy",
                entity_id=str(project_id),
                action=action,
                actor=actor,
                correlation_id=correlation_id,
                outcome=outcome,
                metadata=metadata,
            )
        )
