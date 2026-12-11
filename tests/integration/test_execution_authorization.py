from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from specductor.application.audit import AuditService
from specductor.application.authorization import (
    ConfiguredPolicyAdministrationAuthorizer,
    ExecutionPolicyAdapter,
    PolicyAdministrationService,
    PolicyGrant,
)
from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.execution import (
    CancelExecutionCommand,
    DecideApprovalCommand,
    ExecutionService,
    ReportExecutionEventCommand,
    RequestApprovalCommand,
    RequestExecutionCommand,
    ResolveRecoveryCommand,
    TimeoutExecutionCommand,
)
from specductor.application.messaging import (
    AllowListMessagingPolicy,
    InboxProcessor,
    OutboxPublisher,
    ReconciliationService,
)
from specductor.application.profile_bootstrap import ensure_initial_profiles
from specductor.application.registration import (
    ProjectRegistrationService,
    RegisterProjectCommand,
    RepositoryInput,
)
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import AuditOutcome, AuditQuery
from specductor.domain.authorization import ExecutionOperation
from specductor.domain.configuration_profile import (
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    CapabilityDeniedError,
    ExecutionAuthorizationDeniedError,
    InvalidExecutionIdentityError,
    PolicyAdministrationDeniedError,
)
from specductor.domain.execution import ExecutionState, RecoveryDecision
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    MESSAGING_PUBLISH_OPERATION,
    ServiceIdentity,
)
from specductor.domain.ids import new_uuid7
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
from specductor.infrastructure.authorization_repository import (
    SqlAlchemyExecutionPolicyStore,
)
from specductor.infrastructure.execution_repository import (
    SqlAlchemyApprovalStore,
    SqlAlchemyExecutionStore,
)
from specductor.infrastructure.messaging_repository import (
    SqlAlchemyInboxStore,
    SqlAlchemyOutboxStore,
)
from specductor.infrastructure.profile_repository import SqlAlchemyProfileStore
from specductor.infrastructure.project_repository import SqlAlchemyProjectStore

SEED_PROFILE_IDS: dict[ProfileType, str] = {
    ProfileType.SPECIFICATION_FRAMEWORK: "spec-driven-default",
    ProfileType.AGENT_ORCHESTRATOR_RUNTIME: "runtime-default",
    ProfileType.EXECUTION_ENVIRONMENT: "sandbox-default",
    ProfileType.AUTHORIZATION_POLICY: "standard-approval",
}


def actor(actor_id: str = "admin-1", actor_type: ActorType = ActorType.HUMAN) -> ActorContext:
    return ActorContext(
        actor_id=actor_id,
        actor_type=actor_type,
        actor_source="control-plane",
        authorization_context="authz-admin",
    )


def selections() -> tuple[ConfigurationProfileSelection, ...]:
    return tuple(
        ConfigurationProfileSelection(
            profile_type=profile_type,
            profile_id=SEED_PROFILE_IDS[profile_type],
            version=1,
        )
        for profile_type in ProfileType
    )


def register_command(slug: str = "acme", external_id: str = "1") -> RegisterProjectCommand:
    return RegisterProjectCommand(
        actor=actor(),
        slug=slug,
        display_name=slug.title(),
        profile_selections=selections(),
        repositories=(RepositoryInput(provider="github", external_id=external_id, locator=slug),),
    )


def request_command(
    project_id,
    *,
    requested_capabilities: frozenset[str] = frozenset({"repo.read"}),
    actor_context: ActorContext | None = None,
) -> RequestExecutionCommand:
    return RequestExecutionCommand(
        actor=actor() if actor_context is None else actor_context,
        project_id=project_id,
        requested_operation="implement-change",
        objective="Implement the requested change",
        workspace_reference="workspace-1",
        specification_reference="spec-1",
        requested_capabilities=requested_capabilities,
        timeout_seconds=600,
        approval_requirements=frozenset({"deliver"}),
    )


@pytest.fixture()
def registry(session: Session) -> ProfileRegistry:
    registry = ProfileRegistry(SqlAlchemyProfileStore(session))
    ensure_initial_profiles(registry)
    return registry


@pytest.fixture()
def audit(session: Session) -> AuditService:
    return AuditService(SqlAlchemyAuditStore(session))


@pytest.fixture()
def project_service(
    session: Session, registry: ProfileRegistry, audit: AuditService
) -> ProjectRegistrationService:
    return ProjectRegistrationService(SqlAlchemyProjectStore(session), registry, audit)


@pytest.fixture()
def executions(session: Session) -> SqlAlchemyExecutionStore:
    return SqlAlchemyExecutionStore(session)


@pytest.fixture()
def approvals(session: Session) -> SqlAlchemyApprovalStore:
    return SqlAlchemyApprovalStore(session)


@pytest.fixture()
def outbox(session: Session) -> SqlAlchemyOutboxStore:
    return SqlAlchemyOutboxStore(session)


@pytest.fixture()
def inbox(session: Session) -> SqlAlchemyInboxStore:
    return SqlAlchemyInboxStore(session)


@pytest.fixture()
def policy_store(session: Session) -> SqlAlchemyExecutionPolicyStore:
    return SqlAlchemyExecutionPolicyStore(session)


@pytest.fixture()
def authorizer(policy_store: SqlAlchemyExecutionPolicyStore) -> ExecutionPolicyAdapter:
    return ExecutionPolicyAdapter(policy_store)


@pytest.fixture()
def policy_admin(
    policy_store: SqlAlchemyExecutionPolicyStore, audit: AuditService
) -> PolicyAdministrationService:
    return PolicyAdministrationService(
        policy_store,
        ConfiguredPolicyAdministrationAuthorizer(frozenset({"admin-1"})),
        audit,
    )


@pytest.fixture()
def service(
    executions: SqlAlchemyExecutionStore,
    approvals: SqlAlchemyApprovalStore,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    audit: AuditService,
    project_service: ProjectRegistrationService,
    authorizer: ExecutionPolicyAdapter,
) -> ExecutionService:
    return ExecutionService(
        executions,
        approvals,
        outbox,
        inbox,
        audit,
        project_service,
        authorizer,
    )


def audit_records(session: Session, action: str):
    return SqlAlchemyAuditStore(session).query(AuditQuery(action=action, limit=1000))


def grant(
    policy_admin: PolicyAdministrationService,
    project_id,
    operation: ExecutionOperation,
    capabilities: frozenset[str] = frozenset(),
) -> None:
    policy_admin.grant_actor(
        actor(),
        project_id,
        operation,
        capabilities,
        target_actor_id="admin-1",
    )


def test_request_denial_is_audited_and_policy_bootstrap_enables_request(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
    policy_admin: PolicyAdministrationService,
) -> None:
    project = project_service.register(register_command())

    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.request_execution(request_command(project.id))
    assert executions.list_executions(set(ExecutionState)) == []

    denials = audit_records(session, "execution.request")
    assert any(
        record.outcome is AuditOutcome.DENIED
        and record.metadata["operation"] == ExecutionOperation.REQUEST.value
        and record.metadata["target"] == str(project.id)
        for record in denials
    )

    policy_admin.bootstrap(
        actor(),
        (
            PolicyGrant(
                project_id=project.id,
                actor_id="admin-1",
                operation=ExecutionOperation.REQUEST,
                capabilities=frozenset({"repo.read"}),
            ),
        ),
    )

    execution = service.request_execution(request_command(project.id))
    assert execution.state is ExecutionState.AUTHORIZED
    assert execution.contract.authorized_capabilities == frozenset({"repo.read"})


def test_cross_project_and_capability_escalation_fail_closed(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    policy_admin: PolicyAdministrationService,
) -> None:
    first = project_service.register(register_command("first", "1"))
    second = project_service.register(register_command("second", "2"))
    grant(
        policy_admin,
        first.id,
        ExecutionOperation.REQUEST,
        frozenset({"repo.read"}),
    )

    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.request_execution(request_command(second.id))

    with pytest.raises(CapabilityDeniedError):
        service.request_execution(
            request_command(first.id, requested_capabilities=frozenset({"host.root"}))
        )

    denials = audit_records(session, "execution.request")
    assert any(
        record.outcome is AuditOutcome.DENIED
        and record.metadata["target"] == str(second.id)
        for record in denials
    )
    assert any(
        record.outcome is AuditOutcome.DENIED
        and record.metadata.get("reason") == "capability denied"
        for record in denials
    )


def test_every_execution_operation_rejects_a_missing_decision(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    authorizer: ExecutionPolicyAdapter,
    policy_admin: PolicyAdministrationService,
    audit: AuditService,
) -> None:
    project = project_service.register(register_command())
    for operation in (
        ExecutionOperation.REQUEST,
        ExecutionOperation.CANCEL,
        ExecutionOperation.TIMEOUT,
        ExecutionOperation.REPORT,
        ExecutionOperation.RECOVERY,
        ExecutionOperation.APPROVAL_REQUEST,
        ExecutionOperation.APPROVAL_DECIDE,
    ):
        grant(policy_admin, project.id, operation, frozenset({"repo.read"}))

    execution = service.request_execution(request_command(project.id))
    intruder = actor("intruder")
    correlation_id = execution.contract.correlation_id

    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.cancel(
            CancelExecutionCommand(
                actor=intruder, execution_id=execution.id, reason="unauthorized"
            )
        )
    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.record_timeout(
            TimeoutExecutionCommand(actor=intruder, execution_id=execution.id)
        )
    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=intruder,
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=execution.attempt,
                event_name="execution.provisioning",
                correlation_id=correlation_id,
            )
        )

    interrupted = executions.get_execution(execution.id)
    assert interrupted is not None
    assert interrupted.state is ExecutionState.AUTHORIZED

    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.resolve_recovery(
            ResolveRecoveryCommand(
                actor=intruder,
                execution_id=execution.id,
                decision=RecoveryDecision.ABANDON,
                reason="unauthorized",
            )
        )
    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.request_approval(
            RequestApprovalCommand(
                actor=intruder,
                execution_id=execution.id,
                attempt=execution.attempt,
                operation="deliver",
            )
        )

    approval = service.request_approval(
        RequestApprovalCommand(
            actor=actor(),
            execution_id=execution.id,
            attempt=execution.attempt,
            operation="deliver",
        )
    )
    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.decide_approval(
            DecideApprovalCommand(
                actor=intruder,
                approval_id=approval.id,
                grant=True,
                reason="unauthorized",
            )
        )

    reconciliation = ReconciliationService(
        executions, outbox, inbox, authorizer=authorizer, audit=audit
    )
    with pytest.raises(ExecutionAuthorizationDeniedError):
        reconciliation.reconcile(intruder, project.id)

    denials = [
        record
        for record in SqlAlchemyAuditStore(session).query(AuditQuery(limit=1000))
        if record.outcome is AuditOutcome.DENIED
    ]
    assert len(denials) >= 7


def test_policy_administration_rejects_ordinary_callers(
    session: Session,
    project_service: ProjectRegistrationService,
    policy_admin: PolicyAdministrationService,
) -> None:
    project = project_service.register(register_command())

    with pytest.raises(PolicyAdministrationDeniedError):
        policy_admin.grant_actor(
            actor("ordinary"),
            project.id,
            ExecutionOperation.REQUEST,
            frozenset({"repo.read"}),
            target_actor_id="ordinary",
        )

    denials = audit_records(session, "policy.admin.grant")
    assert any(record.outcome is AuditOutcome.DENIED for record in denials)


def test_default_messaging_policy_denies_publication_and_consumption(
    project_service: ProjectRegistrationService,
    policy_admin: PolicyAdministrationService,
    service: ExecutionService,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
) -> None:
    from specductor.domain.messaging import new_envelope
    from specductor.infrastructure.broker import InMemoryBroker

    project = project_service.register(register_command())
    grant(policy_admin, project.id, ExecutionOperation.REQUEST, frozenset({"repo.read"}))
    service.request_execution(request_command(project.id))

    broker = InMemoryBroker()
    report = OutboxPublisher(outbox, broker).publish_pending()
    assert report.dead_lettered
    assert outbox.list_all()[0].last_error == "producer is not authorized to publish"

    message = new_envelope(
        message_type="execution.completed",
        producer="untrusted",
        payload={"actor_id": "admin-1", "capability": "host.root"},
    )
    broker.publish(message)
    calls = []
    InboxProcessor(inbox, broker).consume(
        "specductor.execution.events", "test", calls.append
    )
    assert calls == []
    assert inbox.contains(message.message_id, "test:unauthorized")


def test_authenticated_service_identity_is_required_for_scoped_messaging(
    project_service: ProjectRegistrationService,
    policy_admin: PolicyAdministrationService,
    service: ExecutionService,
    outbox: SqlAlchemyOutboxStore,
) -> None:
    from specductor.infrastructure.broker import InMemoryBroker

    project = project_service.register(register_command())
    grant(policy_admin, project.id, ExecutionOperation.REQUEST, frozenset({"repo.read"}))
    service.request_execution(request_command(project.id))

    identity = ServiceIdentity(
        service_id="control-plane",
        service_type="control-plane",
        permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
    )
    policy = AllowListMessagingPolicy(
        {identity.service_id: frozenset({"execution.requested"})},
        {},
    )
    broker = InMemoryBroker()
    report = OutboxPublisher(
        outbox, broker, security=policy, publisher=identity
    ).publish_pending()
    assert report.published

    unauthorized = ServiceIdentity(
        service_id="other",
        service_type="service",
        permitted_operations=frozenset({MESSAGING_CONSUME_OPERATION}),
    )
    assert not policy.can_consume(unauthorized, outbox.list_all()[0].message)
    assert not policy.can_publish(unauthorized, outbox.list_all()[0].message)


def test_actor_context_alone_grants_nothing(
    session: Session,
    project_service: ProjectRegistrationService,
    executions: SqlAlchemyExecutionStore,
    approvals: SqlAlchemyApprovalStore,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    audit: AuditService,
) -> None:
    project = project_service.register(register_command())
    service = ExecutionService(
        executions,
        approvals,
        outbox,
        inbox,
        audit,
        project_service,
    )

    with pytest.raises(ExecutionAuthorizationDeniedError):
        service.request_execution(request_command(project.id))

    denials = audit_records(session, "execution.request")
    assert any(record.outcome is AuditOutcome.DENIED for record in denials)


def test_runtime_report_requires_correlation_and_payload_cannot_grant_authority(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    approvals: SqlAlchemyApprovalStore,
    policy_admin: PolicyAdministrationService,
) -> None:
    project = project_service.register(register_command())
    other = project_service.register(register_command("other", "2"))
    grant(policy_admin, project.id, ExecutionOperation.REQUEST, frozenset({"repo.read"}))
    grant(policy_admin, project.id, ExecutionOperation.REPORT)
    execution = service.request_execution(request_command(project.id))

    with pytest.raises(InvalidExecutionIdentityError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=execution.attempt,
                event_name="execution.provisioning",
                correlation_id=new_uuid7(),
            )
        )

    updated = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
            payload={
                "project_id": str(other.id),
                "policy_capabilities": ["host.root"],
                "approval": "granted",
                "scope": "platform-admin",
            },
        )
    )

    assert updated.state is ExecutionState.PROVISIONING
    assert updated.contract.authorized_capabilities == frozenset({"repo.read"})
    assert not approvals.list_for_execution(execution.id)


def test_decision_validity_window_is_enforced(
    project_service: ProjectRegistrationService,
    policy_admin: PolicyAdministrationService,
    authorizer: ExecutionPolicyAdapter,
) -> None:
    project = project_service.register(register_command())
    grant(policy_admin, project.id, ExecutionOperation.REQUEST, frozenset({"repo.read"}))

    decision = authorizer.authorize(
        actor=actor(),
        project_id=project.id,
        operation=ExecutionOperation.REQUEST,
        target=str(project.id),
        now=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert decision is not None
    assert decision.covers(
        actor(),
        project.id,
        ExecutionOperation.REQUEST,
        str(project.id),
        now=datetime(2026, 1, 1, 0, 1, tzinfo=UTC),
    )
    assert not decision.covers(
        actor(),
        project.id,
        ExecutionOperation.REQUEST,
        str(project.id),
        now=datetime(2026, 1, 1, 0, 10, tzinfo=UTC),
    )
