"""SQLAlchemy persistence for authoritative execution authorization policy."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from specductor.domain.ids import new_uuid7
from specductor.infrastructure.models import (
    ExecutionActorPermissionModel,
    ExecutionCapabilityPolicyModel,
)


class SqlAlchemyExecutionPolicyStore:
    """Persist project-scoped actor permissions and capability policy."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def actor_has_permission(self, actor_id: str, project_id: UUID, operation: str) -> bool:
        statement = select(ExecutionActorPermissionModel.id).where(
            ExecutionActorPermissionModel.actor_id == actor_id,
            ExecutionActorPermissionModel.project_id == project_id,
            ExecutionActorPermissionModel.operation == operation,
        )
        return self._session.scalar(statement) is not None

    def authorized_capabilities(self, project_id: UUID, operation: str) -> frozenset[str]:
        statement = select(ExecutionCapabilityPolicyModel.capability).where(
            ExecutionCapabilityPolicyModel.project_id == project_id,
            ExecutionCapabilityPolicyModel.operation == operation,
        )
        return frozenset(self._session.scalars(statement))

    def grant_actor_permission(self, actor_id: str, project_id: UUID, operation: str) -> None:
        if self.actor_has_permission(actor_id, project_id, operation):
            return
        self._session.add(
            ExecutionActorPermissionModel(
                id=new_uuid7(),
                actor_id=actor_id,
                project_id=project_id,
                operation=operation,
                created_at=datetime.now(UTC),
            )
        )
        self._session.flush()

    def revoke_actor_permission(self, actor_id: str, project_id: UUID, operation: str) -> None:
        self._session.execute(
            delete(ExecutionActorPermissionModel).where(
                ExecutionActorPermissionModel.actor_id == actor_id,
                ExecutionActorPermissionModel.project_id == project_id,
                ExecutionActorPermissionModel.operation == operation,
            )
        )
        self._session.flush()

    def replace_capability_policy(
        self, project_id: UUID, operation: str, capabilities: frozenset[str]
    ) -> None:
        self._session.execute(
            delete(ExecutionCapabilityPolicyModel).where(
                ExecutionCapabilityPolicyModel.project_id == project_id,
                ExecutionCapabilityPolicyModel.operation == operation,
            )
        )
        now = datetime.now(UTC)
        for capability in sorted(capabilities):
            self._session.add(
                ExecutionCapabilityPolicyModel(
                    project_id=project_id,
                    operation=operation,
                    capability=capability,
                    created_at=now,
                )
            )
        self._session.flush()

    def list_actor_permissions(self, project_id: UUID) -> Sequence[tuple[str, str]]:
        statement = (
            select(
                ExecutionActorPermissionModel.actor_id,
                ExecutionActorPermissionModel.operation,
            )
            .where(ExecutionActorPermissionModel.project_id == project_id)
            .order_by(
                ExecutionActorPermissionModel.actor_id,
                ExecutionActorPermissionModel.operation,
            )
        )
        return [(actor_id, operation) for actor_id, operation in self._session.execute(statement)]

    def list_capability_policy(self, project_id: UUID, operation: str) -> Sequence[str]:
        statement = (
            select(ExecutionCapabilityPolicyModel.capability)
            .where(
                ExecutionCapabilityPolicyModel.project_id == project_id,
                ExecutionCapabilityPolicyModel.operation == operation,
            )
            .order_by(ExecutionCapabilityPolicyModel.capability)
        )
        return list(self._session.scalars(statement))
