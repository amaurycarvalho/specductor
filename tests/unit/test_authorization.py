from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from specductor.application.authorization import (
    ConfiguredPolicyAdministrationAuthorizer,
    ExecutionPolicyAdapter,
    PolicyAdministrationService,
)
from specductor.application.ports import ExecutionPolicyStore
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.authorization import (
    AuthorizationOutcome,
    ExecutionAuthorizationDecision,
    ExecutionOperation,
)
from specductor.domain.errors import PolicyAdministrationDeniedError
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    MESSAGING_PUBLISH_OPERATION,
    RuntimeReport,
    ServiceIdentity,
)
from specductor.domain.ids import new_uuid7


def actor(actor_id: str = "admin-1", actor_type: ActorType = ActorType.HUMAN) -> ActorContext:
    return ActorContext(
        actor_id=actor_id,
        actor_type=actor_type,
        actor_source="control-plane",
        authorization_context="authz-admin",
    )


def decision(
    *,
    actor_id: str = "admin-1",
    project_id: UUID | None = None,
    operation: str = ExecutionOperation.REQUEST,
    target: str = "target-1",
    capabilities: frozenset[str] = frozenset({"repo.read"}),
    outcome: AuthorizationOutcome = AuthorizationOutcome.ALLOW,
    issued_at: datetime | None = None,
    expires_at: datetime | None = None,
) -> ExecutionAuthorizationDecision:
    current = datetime.now(UTC)
    return ExecutionAuthorizationDecision(
        actor_id=actor_id,
        project_id=project_id or new_uuid7(),
        operation=operation,
        target=target,
        authorized_capabilities=capabilities,
        outcome=outcome,
        issued_at=issued_at or current,
        expires_at=expires_at or current + timedelta(minutes=5),
        decision_id=new_uuid7(),
        correlation_id=new_uuid7(),
    )


class FakePolicyStore:
    def __init__(
        self,
        *,
        permission: bool = True,
        capabilities: frozenset[str] = frozenset({"repo.read"}),
        fail: bool = False,
    ) -> None:
        self.permission = permission
        self.capabilities = capabilities
        self.fail = fail
        self.grants: list[tuple[str, UUID, str]] = []
        self.policies: list[tuple[UUID, str, frozenset[str]]] = []
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        return None

    def actor_has_permission(self, actor_id: str, project_id: UUID, operation: str) -> bool:
        if self.fail:
            raise RuntimeError("policy unavailable")
        return self.permission

    def authorized_capabilities(self, project_id: UUID, operation: str) -> frozenset[str]:
        if self.fail:
            raise RuntimeError("policy unavailable")
        return self.capabilities

    def grant_actor_permission(self, actor_id: str, project_id: UUID, operation: str) -> None:
        self.grants.append((actor_id, project_id, operation))

    def revoke_actor_permission(self, actor_id: str, project_id: UUID, operation: str) -> None:
        return None

    def replace_capability_policy(
        self, project_id: UUID, operation: str, capabilities: frozenset[str]
    ) -> None:
        self.policies.append((project_id, operation, capabilities))

    def list_actor_permissions(self, project_id: UUID) -> list[tuple[str, str]]:
        return []

    def list_capability_policy(self, project_id: UUID, operation: str) -> list[str]:
        return []


def test_decision_rejects_invalid_fields_and_expired_windows() -> None:
    with pytest.raises(ValueError):
        decision(actor_id="")
    instant = datetime.now(UTC)
    with pytest.raises(ValueError):
        decision(issued_at=instant, expires_at=instant)
    with pytest.raises(ValueError):
        ExecutionAuthorizationDecision(
            actor_id="admin-1",
            project_id=new_uuid7(),
            operation=ExecutionOperation.REQUEST,
            target="target",
            authorized_capabilities=frozenset({""}),
            outcome=AuthorizationOutcome.ALLOW,
            issued_at=datetime.now(UTC),
            expires_at=datetime.now(UTC) + timedelta(minutes=1),
            decision_id=new_uuid7(),
            correlation_id=new_uuid7(),
        )


def test_decision_covers_only_the_exact_actor_project_operation_and_target() -> None:
    project_id = new_uuid7()
    value = decision(project_id=project_id)
    subject = actor()

    assert value.covers(subject, project_id, ExecutionOperation.REQUEST, "target-1")
    assert not value.covers(actor("other"), project_id, ExecutionOperation.REQUEST, "target-1")
    assert not value.covers(subject, new_uuid7(), ExecutionOperation.REQUEST, "target-1")
    assert not value.covers(subject, project_id, ExecutionOperation.CANCEL, "target-1")
    assert not value.covers(subject, project_id, ExecutionOperation.REQUEST, "target-2")
    assert not value.covers(
        subject,
        project_id,
        ExecutionOperation.REQUEST,
        "target-1",
        requested_capabilities=frozenset({"host.root"}),
    )
    expired = decision(
        project_id=project_id,
        issued_at=datetime.now(UTC) - timedelta(minutes=10),
        expires_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    assert not expired.covers(subject, project_id, ExecutionOperation.REQUEST, "target-1")


def test_policy_adapter_uses_persisted_policy_and_ignores_requested_claims() -> None:
    store = FakePolicyStore(capabilities=frozenset({"repo.read"}))
    adapter = ExecutionPolicyAdapter(store)
    project_id = new_uuid7()

    value = adapter.authorize(
        actor=actor(),
        project_id=project_id,
        operation=ExecutionOperation.REQUEST,
        target=str(project_id),
        requested_capabilities=frozenset({"host.root"}),
    )

    assert value is not None
    assert value.authorized_capabilities == frozenset({"repo.read"})
    assert not value.covers(
        actor(),
        project_id,
        ExecutionOperation.REQUEST,
        str(project_id),
        requested_capabilities=frozenset({"host.root"}),
    )


def test_policy_adapter_fails_closed_when_policy_is_missing_or_unavailable() -> None:
    project_id = new_uuid7()
    adapter = ExecutionPolicyAdapter(FakePolicyStore(permission=False))
    assert (
        adapter.authorize(
            actor=actor(),
            project_id=project_id,
            operation=ExecutionOperation.REQUEST,
            target=str(project_id),
        )
        is None
    )

    unavailable = ExecutionPolicyAdapter(FakePolicyStore(fail=True))
    assert (
        unavailable.authorize(
            actor=actor(),
            project_id=project_id,
            operation=ExecutionOperation.REQUEST,
            target=str(project_id),
        )
        is None
    )


def test_policy_administration_requires_authorized_admin() -> None:
    store = FakePolicyStore()
    service = PolicyAdministrationService(
        store,
        ConfiguredPolicyAdministrationAuthorizer(frozenset({"admin-1"})),
    )
    project_id = new_uuid7()

    with pytest.raises(PolicyAdministrationDeniedError):
        service.grant_actor(
            actor("ordinary"),
            project_id,
            ExecutionOperation.REQUEST,
            target_actor_id="ordinary",
        )
    assert store.grants == []

    service.grant_actor(
        actor("admin-1"),
        project_id,
        ExecutionOperation.REQUEST,
        frozenset({"repo.read"}),
        target_actor_id="operator",
    )
    assert store.grants == [("operator", project_id, ExecutionOperation.REQUEST)]
    assert store.policies == [
        (project_id, ExecutionOperation.REQUEST, frozenset({"repo.read"}))
    ]


def test_service_identity_and_runtime_report_are_not_actor_authorization() -> None:
    identity = ServiceIdentity(
        service_id="control-plane",
        service_type="control-plane",
        permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
    )
    assert isinstance(identity.service_id, str)
    assert not isinstance(identity, ActorContext)
    assert identity.allows(MESSAGING_PUBLISH_OPERATION)
    assert not identity.allows(MESSAGING_CONSUME_OPERATION)

    report = RuntimeReport(
        producer="runtime-1",
        execution_id=new_uuid7(),
        attempt=1,
        correlation_id=new_uuid7(),
        payload={"actor_id": "admin-1", "capabilities": ["host.root"]},
    )
    assert report.payload["actor_id"] == "admin-1"
    assert not isinstance(report, ActorContext)
    assert not isinstance(report, ExecutionAuthorizationDecision)


def test_execution_policy_store_port_is_structural() -> None:
    store: ExecutionPolicyStore = FakePolicyStore()
    assert store.actor_has_permission("admin-1", new_uuid7(), ExecutionOperation.REQUEST)
