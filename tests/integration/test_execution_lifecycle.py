from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session
from tests.support import AllowAllExecutionAuthorizer, RecordingOrchestrationAdapter

from specductor.application.audit import AuditService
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
    DurableHandoff,
    InboxProcessor,
    MessagingObservability,
    OutboxPublisher,
    ReconciliationService,
)
from specductor.application.profile_bootstrap import ensure_initial_profiles
from specductor.application.registration import (
    ArchiveProjectCommand,
    CloseAssociationCommand,
    ProjectRegistrationService,
    RegisterProjectCommand,
    RemoveProjectCommand,
    RepositoryInput,
    SuspendProjectCommand,
)
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import AuditEvent, AuditOutcome, AuditPhase, AuditQuery
from specductor.domain.configuration_profile import (
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    ApprovalAlreadyResolvedError,
    ApprovalNotFoundError,
    ApprovalRequiredError,
    ApprovalTargetNotEligibleError,
    CapabilityDeniedError,
    ExecutionNotEligibleError,
    ExecutionNotFoundError,
    InvalidEvidenceError,
    InvalidExecutionIdentityError,
    SelfApprovalError,
)
from specductor.domain.execution import (
    ApprovalStatus,
    Execution,
    ExecutionContract,
    ExecutionSession,
    ExecutionState,
    RecoveryDecision,
)
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    MESSAGING_PUBLISH_OPERATION,
    ServiceIdentity,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import (
    MessageKind,
    OperationEnvelope,
    OutboxRecord,
    OutboxStatus,
    new_envelope,
)
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
from specductor.infrastructure.broker import BrokerUnavailableError, InMemoryBroker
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
    approval_requirements: frozenset[str] = frozenset(),
    correlation_id=None,
) -> RequestExecutionCommand:
    return RequestExecutionCommand(
        actor=actor(),
        project_id=project_id,
        requested_operation="implement-change",
        objective="Implement the requested change",
        workspace_reference="workspace-1",
        specification_reference="spec-1",
        requested_capabilities=requested_capabilities,
        timeout_seconds=600,
        approval_requirements=approval_requirements,
        correlation_id=correlation_id,
    )


def evidence_payload(
    *,
    operation: str = "implement-change",
    reference: str = "evidence-1",
) -> list[dict[str, object]]:
    return [{"kind": "artifact", "reference": reference, "operation": operation}]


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
def broker() -> InMemoryBroker:
    return InMemoryBroker()


@pytest.fixture()
def service(
    executions: SqlAlchemyExecutionStore,
    approvals: SqlAlchemyApprovalStore,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    audit: AuditService,
    project_service: ProjectRegistrationService,
) -> ExecutionService:
    return ExecutionService(
        executions,
        approvals,
        outbox,
        inbox,
        audit,
        project_service,
        AllowAllExecutionAuthorizer(),
    )


def audit_records(session: Session, action: str):
    return SqlAlchemyAuditStore(session).query(AuditQuery(action=action, limit=1000))


PUBLISHER = ServiceIdentity(
    service_id="control-plane",
    service_type="control-plane",
    permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
)
CONSUMER = ServiceIdentity(
    service_id="execution-consumer",
    service_type="execution-consumer",
    permitted_operations=frozenset({MESSAGING_CONSUME_OPERATION}),
)


def messaging_policy() -> AllowListMessagingPolicy:
    return AllowListMessagingPolicy(
        publishers={
            PUBLISHER.service_id: frozenset(
                {
                    "execution.requested",
                    "execution.cancellation.requested",
                    "execution.timeout.requested",
                    "workspace.cleanup.requested",
                }
            )
        },
        consumers={
            CONSUMER.service_id: frozenset(
                {"execution.completed", "execution.failed", "approval.resolved"}
            )
        },
    )


def test_request_execution_persists_contract_outbox_and_audit(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
    outbox: SqlAlchemyOutboxStore,
) -> None:
    project = project_service.register(register_command())
    correlation_id = new_uuid7()

    execution = service.request_execution(
        request_command(project.id, correlation_id=correlation_id)
    )

    assert execution.state is ExecutionState.AUTHORIZED
    persisted = executions.get_execution(execution.id)
    assert persisted is not None
    assert persisted.project_id == project.id
    assert persisted.contract.correlation_id == correlation_id
    assert persisted.contract.requesting_actor == actor()

    records = outbox.list_all()
    assert len(records) == 1
    assert records[0].message.kind is MessageKind.COMMAND
    assert records[0].message.message_type == "execution.requested"
    assert records[0].message.correlation_id == correlation_id
    assert records[0].message.actor_context == actor()

    acceptance = audit_records(session, "execution.acceptance")
    assert acceptance and acceptance[0].actor == actor()
    assert acceptance[0].outcome is AuditOutcome.SUCCESS


def test_request_rejects_extra_capability_and_records_denial(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    project = project_service.register(register_command())

    with pytest.raises(CapabilityDeniedError):
        service.request_execution(
            request_command(
                project.id,
                requested_capabilities=frozenset({"repo.read", "host.root"}),
            )
        )

    denials = audit_records(session, "execution.request")
    assert any(record.outcome is AuditOutcome.DENIED for record in denials)


def test_request_rejects_suspended_and_no_primary_projects(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    suspended = project_service.register(register_command("suspended", "1"))
    project_service.suspend(
        SuspendProjectCommand(actor=actor(), project_id=suspended.id, reason="maintenance")
    )
    with pytest.raises(ExecutionNotEligibleError):
        service.request_execution(request_command(suspended.id))

    no_primary = project_service.register(register_command("no-primary", "2"))
    association = project_service.require_primary_association(no_primary.id)
    project_service.close_association(
        CloseAssociationCommand(actor=actor(), association_id=association.id)
    )
    with pytest.raises(ExecutionNotEligibleError):
        service.request_execution(request_command(no_primary.id))


def test_status_events_transition_and_duplicates_are_idempotent(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    message_id = new_uuid7()

    provisioning = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=message_id,
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
        )
    )
    assert provisioning.state is ExecutionState.PROVISIONING

    duplicate = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=message_id,
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
        )
    )
    assert duplicate.state is ExecutionState.PROVISIONING
    assert len(executions.events_for_execution(execution.id)) == 1

    running = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.started",
            correlation_id=execution.contract.correlation_id,
            sequence=2,
        )
    )
    completed_message_id = new_uuid7()
    completed = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=completed_message_id,
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.completed",
            correlation_id=execution.contract.correlation_id,
            sequence=3,
            payload={"evidence": evidence_payload()},
        )
    )
    assert running.state is ExecutionState.RUNNING
    assert completed.state is ExecutionState.SUCCEEDED
    assert completed.evidence
    assert completed.evidence[0].runtime_report_id == completed_message_id
    assert completed.evidence[0].execution_id == execution.id
    assert completed.evidence[0].correlation_id == execution.contract.correlation_id
    persisted = executions.get_execution(execution.id)
    assert persisted is not None
    assert persisted.evidence == completed.evidence


def test_reports_reject_unknown_execution_and_mismatched_attempt(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))

    with pytest.raises(ExecutionNotFoundError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=new_uuid7(),
                attempt=1,
                event_name="execution.completed",
                correlation_id=new_uuid7(),
            )
        )
    with pytest.raises(InvalidExecutionIdentityError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=99,
                event_name="execution.completed",
                correlation_id=execution.contract.correlation_id,
            )
        )


def test_unmapped_runtime_event_is_diagnostic_without_state_change(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))

    result = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="connection.opened",
            correlation_id=execution.contract.correlation_id,
        )
    )

    assert result.state is ExecutionState.AUTHORIZED
    events = executions.events_for_execution(execution.id)
    assert any(event.diagnostic and event.event_type == "connection.opened" for event in events)


def test_cancellation_and_timeout_produce_outcomes(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))

    cancelled = service.cancel(
        CancelExecutionCommand(actor=actor(), execution_id=execution.id, reason="operator")
    )
    assert cancelled.state is ExecutionState.CANCELLED
    assert cancelled.cancellation_reason == "operator"
    transitions = audit_records(session, "execution.transition")
    assert any(record.metadata.get("to_state") == "cancelled" for record in transitions)

    timed = service.request_execution(request_command(project.id))
    interrupted = service.record_timeout(
        TimeoutExecutionCommand(actor=actor(), execution_id=timed.id)
    )
    assert interrupted.state is ExecutionState.INTERRUPTED


def test_recovery_decisions_are_audited_and_retry_creates_attempt(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    outbox: SqlAlchemyOutboxStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
        )
    )
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.interrupted",
            correlation_id=execution.contract.correlation_id,
            sequence=2,
            payload={"reason": "runtime lost"},
        )
    )

    retried = service.resolve_recovery(
        ResolveRecoveryCommand(
            actor=actor(),
            execution_id=execution.id,
            decision=RecoveryDecision.RETRY,
            reason="authorized retry",
        )
    )

    assert retried.state is ExecutionState.AUTHORIZED
    assert retried.attempt == 2
    records = outbox.list_all()
    assert len(records) == 2
    assert records[-1].message.payload["attempt"] == 2
    recovery = audit_records(session, "execution.recovery")
    assert recovery and recovery[0].metadata["decision"] == "retry"


def test_approval_round_trip_rejects_self_approval(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    approvals: SqlAlchemyApprovalStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    runtime_actor = actor("runtime-1", ActorType.SERVICE)

    approval = service.request_approval(
        RequestApprovalCommand(
            actor=runtime_actor,
            execution_id=execution.id,
            attempt=execution.attempt,
            operation="deliver",
        )
    )
    assert approval.status is ApprovalStatus.PENDING

    with pytest.raises(SelfApprovalError):
        service.decide_approval(
            DecideApprovalCommand(
                actor=runtime_actor,
                approval_id=approval.id,
                grant=True,
                reason="self approval",
            )
        )
    denials = audit_records(session, "execution.approval")
    assert any(
        record.outcome is AuditOutcome.DENIED
        and record.correlation_id == execution.contract.correlation_id
        and record.entity_type == "approval"
        and record.entity_id == str(approval.id)
        for record in denials
    )
    pending = approvals.get(approval.id)
    assert pending is not None
    assert pending.status is ApprovalStatus.PENDING

    decided = service.decide_approval(
        DecideApprovalCommand(
            actor=actor(),
            approval_id=approval.id,
            grant=True,
            reason="reviewed",
        )
    )
    assert decided.status is ApprovalStatus.GRANTED


def test_outbox_publishes_after_confirmation_and_recovers(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    outbox: SqlAlchemyOutboxStore,
    broker: InMemoryBroker,
) -> None:
    project = project_service.register(register_command())
    service.request_execution(request_command(project.id))
    broker.close()

    publisher = OutboxPublisher(
        outbox,
        broker,
        retry_delay_seconds=0,
        security=messaging_policy(),
        publisher=PUBLISHER,
    )
    with pytest.raises(BrokerUnavailableError):
        broker.publish(new_envelope(message_type="x", producer="test", payload={}))
    report = publisher.publish_pending()
    assert report.failed
    failed = outbox.list_all()[0]
    assert failed.status in {OutboxStatus.FAILED, OutboxStatus.PENDING}
    assert failed.attempts == 1

    broker.reconnect()
    retried = publisher.publish_pending()
    assert retried.published
    published = outbox.list_all()[0]
    assert published.status is OutboxStatus.PUBLISHED
    assert published.published_at is not None


def test_inbox_consumer_is_idempotent_and_retries_before_commit(
    broker: InMemoryBroker,
    inbox: SqlAlchemyInboxStore,
) -> None:
    message = new_envelope(
        message_type="execution.completed",
        producer="adapter",
        payload={"result": "ok"},
    )
    broker.publish(message)
    calls: list[OperationEnvelope] = []
    processor = InboxProcessor(inbox, broker, security=messaging_policy(), consumer=CONSUMER)

    processor.consume("specductor.execution.events", "test", calls.append)
    assert len(calls) == 1

    broker.publish(message)
    processor.consume("specductor.execution.events", "test", calls.append)
    assert len(calls) == 1

    failing = new_envelope(
        message_type="execution.failed",
        producer="adapter",
        payload={"reason": "transient"},
    )
    broker.publish(failing)

    def fail(_: OperationEnvelope) -> None:
        raise RuntimeError("transient failure")

    processor.consume("specductor.execution.events", "test", fail)
    assert inbox.count() == 1
    assert broker.queue_depth("specductor.execution.events") == 1

    processor.consume("specductor.execution.events", "test", calls.append)
    assert inbox.count() == 2


def test_reconciliation_and_observability(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    broker: InMemoryBroker,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))

    reconciliation = ReconciliationService(
        executions, outbox, inbox, authorizer=AllowAllExecutionAuthorizer()
    )
    report = reconciliation.reconcile(actor(), project.id)
    assert execution.id in report.undispatched_executions
    assert report.pending_outbox

    future = datetime.now(UTC) + timedelta(hours=2)
    stale = reconciliation.reconcile(actor(), project.id, now=future)
    assert execution.id in stale.stale_executions

    snapshot = MessagingObservability(outbox, inbox, broker).snapshot()
    assert snapshot.broker_available is True
    assert snapshot.outbox_by_status["pending"] == 1


def test_unsupported_schema_is_dead_lettered(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    outbox: SqlAlchemyOutboxStore,
    broker: InMemoryBroker,
) -> None:
    project = project_service.register(register_command())
    service.request_execution(request_command(project.id))
    record = outbox.list_all()[0]
    unsupported = OperationEnvelope(
        message_id=new_uuid7(),
        message_type=record.message.message_type,
        schema_version=2,
        occurred_at=record.message.occurred_at,
        producer=record.message.producer,
        payload=dict(record.message.payload),
        kind=record.message.kind,
    )
    outbox.add(OutboxRecord(message=unsupported, status=OutboxStatus.PENDING))
    outbox.commit()

    report = OutboxPublisher(
        outbox, broker, security=messaging_policy(), publisher=PUBLISHER
    ).publish_pending()
    assert report.dead_lettered
    dead_lettered = outbox.get(unsupported.message_id)
    assert dead_lettered is not None
    assert dead_lettered.status is OutboxStatus.DEAD_LETTERED


def test_archived_and_removed_projects_are_ineligible(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    archived = project_service.register(register_command("archived-project", "10"))
    project_service.archive(ArchiveProjectCommand(actor=actor(), project_id=archived.id))
    with pytest.raises(ExecutionNotEligibleError):
        service.request_execution(request_command(archived.id))

    removed = project_service.register(register_command("removed-project", "11"))
    project_service.remove(
        RemoveProjectCommand(actor=actor(), project_id=removed.id, reason="done", confirmed=True)
    )
    with pytest.raises(ExecutionNotEligibleError):
        service.request_execution(request_command(removed.id))


def test_uncorrelated_approval_request_is_denied_and_audited(
    session: Session,
    service: ExecutionService,
) -> None:
    with pytest.raises(ExecutionNotFoundError):
        service.request_approval(
            RequestApprovalCommand(
                actor=actor("runtime-1", ActorType.SERVICE),
                execution_id=new_uuid7(),
                attempt=1,
                operation="deliver",
            )
        )
    denials = audit_records(session, "execution.approval")
    assert any(record.outcome is AuditOutcome.DENIED for record in denials)


def test_stale_event_is_diagnostic_and_does_not_revert_state(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=2,
        )
    )

    result = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.started",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
        )
    )

    assert result.state is ExecutionState.PROVISIONING
    assert any(
        event.diagnostic and event.payload.get("sequence") == 1
        for event in executions.events_for_execution(execution.id)
    )


def test_session_recovery_uses_persisted_state(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    audit: AuditService,
    executions: SqlAlchemyExecutionStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
        )
    )

    restarted = ExecutionService(
        SqlAlchemyExecutionStore(session),
        SqlAlchemyApprovalStore(session),
        SqlAlchemyOutboxStore(session),
        SqlAlchemyInboxStore(session),
        audit,
        project_service,
        AllowAllExecutionAuthorizer(),
    )
    resumed = restarted.resume_execution(execution.id)
    assert resumed.state is ExecutionState.PROVISIONING
    sessions = executions.sessions_for_execution(execution.id)
    assert sessions[0].state is ExecutionState.PROVISIONING


def test_git_or_delivery_events_cannot_advance_execution_state(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))

    result = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="github.pull_request.merged",
            correlation_id=execution.contract.correlation_id,
        )
    )

    assert result.state is ExecutionState.AUTHORIZED
    assert "merged" not in {state.value for state in ExecutionState}
    assert "delivered" not in {state.value for state in ExecutionState}


def test_outbox_cleanup_removes_published_records(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    outbox: SqlAlchemyOutboxStore,
    broker: InMemoryBroker,
) -> None:
    project = project_service.register(register_command())
    service.request_execution(request_command(project.id))
    OutboxPublisher(
        outbox, broker, security=messaging_policy(), publisher=PUBLISHER
    ).publish_pending()

    removed = outbox.cleanup_published(datetime.now(UTC) + timedelta(seconds=1))
    assert removed == 1
    assert outbox.list_all() == []


def test_messaging_security_policies_deny_unauthorized_producers_and_consumers(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    broker: InMemoryBroker,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    policy = AllowListMessagingPolicy({}, {})

    report = OutboxPublisher(outbox, broker, security=policy, publisher=PUBLISHER).publish_pending()
    assert report.dead_lettered
    assert outbox.list_all()[0].last_error == "producer is not authorized to publish"

    message = new_envelope(
        message_type="execution.completed",
        producer="untrusted",
        payload={"execution_id": str(execution.id)},
    )
    broker.publish(message)
    calls = []
    InboxProcessor(inbox, broker, security=policy, consumer=CONSUMER).consume(
        "specductor.execution.events", "test", calls.append
    )
    assert calls == []
    assert inbox.contains(message.message_id, "test:unauthorized")


def test_message_cannot_grant_an_approval(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    approvals: SqlAlchemyApprovalStore,
    inbox: SqlAlchemyInboxStore,
    broker: InMemoryBroker,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    approval = service.request_approval(
        RequestApprovalCommand(
            actor=actor("runtime-1", ActorType.SERVICE),
            execution_id=execution.id,
            attempt=execution.attempt,
            operation="deliver",
        )
    )
    message = new_envelope(
        message_type="approval.resolved",
        producer="adapter",
        payload={"approval_id": str(approval.id), "decision": "granted"},
    )
    broker.publish(message)
    InboxProcessor(inbox, broker, security=messaging_policy(), consumer=CONSUMER).consume(
        "specductor.execution.events", "test", lambda _: None
    )

    persisted = approvals.get(approval.id)
    assert persisted is not None
    assert persisted.status is ApprovalStatus.PENDING


def test_durable_handoff_enqueues_audit_and_obligations_atomically(
    outbox: SqlAlchemyOutboxStore,
) -> None:
    handoff = DurableHandoff(outbox)
    event = AuditEvent(
        entity_type="execution",
        entity_id="execution-1",
        action="execution.completed",
        actor=actor(),
        correlation_id=new_uuid7(),
        outcome=AuditOutcome.SUCCESS,
        phase=AuditPhase.OUTCOME,
        metadata={"state": "succeeded"},
    )
    audit_record = handoff.enqueue_audit_event(event)
    obligation = handoff.enqueue_obligation(
        message_type="workspace.cleanup.requested",
        payload={"workspace_reference": "workspace-1"},
        producer="control-plane",
        actor_context=actor(),
        correlation_id=event.correlation_id,
        causation_id=event.correlation_id,
        execution_id=None,
        project_id=None,
        repository_id=None,
    )
    outbox.commit()

    records = {record.message_id: record for record in outbox.list_all()}
    assert records[audit_record.message_id].message.message_type == "audit.event"
    assert records[obligation.message_id].message.message_type == "workspace.cleanup.requested"
    assert records[audit_record.message_id].message.correlation_id == event.correlation_id


def test_terminal_completion_requires_correlated_evidence(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
        )
    )
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.started",
            correlation_id=execution.contract.correlation_id,
            sequence=2,
        )
    )

    with pytest.raises(InvalidEvidenceError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=execution.attempt,
                event_name="execution.completed",
                correlation_id=execution.contract.correlation_id,
                sequence=3,
            )
        )
    with pytest.raises(InvalidEvidenceError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=execution.attempt,
                event_name="execution.failed",
                correlation_id=execution.contract.correlation_id,
                sequence=3,
            )
        )
    with pytest.raises(InvalidEvidenceError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=execution.attempt,
                event_name="execution.completed",
                correlation_id=execution.contract.correlation_id,
                sequence=3,
                payload={
                    "evidence": [
                        {"kind": "artifact", "reference": "", "operation": "implement-change"}
                    ]
                },
            )
        )

    current = executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.RUNNING
    assert len(executions.events_for_execution(execution.id)) == 2


def test_failure_and_rejection_record_evidence(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    project = project_service.register(register_command())
    failed_execution = service.request_execution(request_command(project.id))
    failed = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=failed_execution.id,
            attempt=failed_execution.attempt,
            event_name="execution.failed",
            correlation_id=failed_execution.contract.correlation_id,
            sequence=1,
            payload={"reason": "runtime failed", "evidence": evidence_payload()},
        )
    )
    assert failed.state is ExecutionState.FAILED
    assert failed.failure_reason == "runtime failed"
    assert failed.evidence

    rejected_execution = service.request_execution(request_command(project.id))
    rejected = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=rejected_execution.id,
            attempt=rejected_execution.attempt,
            event_name="execution.rejected",
            correlation_id=rejected_execution.contract.correlation_id,
            sequence=1,
            payload={"reason": "runtime refused", "evidence": evidence_payload()},
        )
    )
    assert rejected.state is ExecutionState.FAILED
    assert rejected.failure_reason == "runtime refused"
    assert rejected.evidence


def test_received_execution_transitions_to_failure(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
) -> None:
    project = project_service.register(register_command())
    association = project_service.require_primary_association(project.id)
    contract = ExecutionContract(
        execution_id=new_uuid7(),
        project_id=project.id,
        repository_id=association.repository_id,
        association_id=association.id,
        workspace_reference="workspace-1",
        specification_reference="spec-1",
        objective="Received failure test",
        requested_operation="implement-change",
        authorized_capabilities=frozenset({"repo.read"}),
        timeout_seconds=600,
        approval_requirements=frozenset(),
        correlation_id=new_uuid7(),
        requesting_actor=actor(),
    )
    received = Execution(contract=contract, state=ExecutionState.RECEIVED)
    executions.add_execution(received)
    executions.add_session(
        ExecutionSession(
            execution_id=received.id,
            attempt=received.attempt,
            state=received.state,
        )
    )
    executions.commit()

    failed = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=received.id,
            attempt=received.attempt,
            event_name="execution.failed",
            correlation_id=contract.correlation_id,
            sequence=1,
            payload={"reason": "received failure", "evidence": evidence_payload()},
        )
    )

    assert failed.state is ExecutionState.FAILED
    persisted = executions.get_execution(received.id)
    assert persisted is not None
    assert persisted.state is ExecutionState.FAILED


def test_request_persists_received_before_authorized(
    session: Session,
    project_service: ProjectRegistrationService,
    approvals: SqlAlchemyApprovalStore,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    audit: AuditService,
) -> None:
    class RecordingExecutionStore(SqlAlchemyExecutionStore):
        def __init__(self, session: Session) -> None:
            super().__init__(session)
            self.added_states: list[ExecutionState] = []
            self.saved_states: list[ExecutionState] = []

        def add_execution(self, execution: Execution) -> None:
            self.added_states.append(execution.state)
            super().add_execution(execution)

        def save_execution(self, execution: Execution) -> None:
            self.saved_states.append(execution.state)
            super().save_execution(execution)

    executions = RecordingExecutionStore(session)
    service = ExecutionService(
        executions,
        approvals,
        outbox,
        inbox,
        audit,
        project_service,
        AllowAllExecutionAuthorizer(),
    )
    project = project_service.register(register_command())

    execution = service.request_execution(request_command(project.id))

    assert executions.added_states == [ExecutionState.RECEIVED]
    assert executions.saved_states == [ExecutionState.AUTHORIZED]
    persisted = executions.get_execution(execution.id)
    assert persisted is not None
    assert persisted.state is ExecutionState.AUTHORIZED
    assert persisted.version == 2


def test_completion_requires_a_granted_approval(
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    executions: SqlAlchemyExecutionStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(
        request_command(project.id, approval_requirements=frozenset({"deliver"}))
    )
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.provisioning",
            correlation_id=execution.contract.correlation_id,
            sequence=1,
        )
    )
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.started",
            correlation_id=execution.contract.correlation_id,
            sequence=2,
        )
    )

    with pytest.raises(ApprovalRequiredError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=execution.attempt,
                event_name="execution.completed",
                correlation_id=execution.contract.correlation_id,
                sequence=3,
                payload={"evidence": evidence_payload(operation="deliver")},
            )
        )
    current = executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.RUNNING

    runtime_actor = actor("runtime-1", ActorType.SERVICE)
    approval = service.request_approval(
        RequestApprovalCommand(
            actor=runtime_actor,
            execution_id=execution.id,
            attempt=execution.attempt,
            operation="deliver",
        )
    )
    service.decide_approval(
        DecideApprovalCommand(
            actor=actor(),
            approval_id=approval.id,
            grant=True,
            reason="reviewed",
        )
    )
    completed = service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="execution.completed",
            correlation_id=execution.contract.correlation_id,
            sequence=3,
            payload={"evidence": evidence_payload(operation="deliver")},
        )
    )

    assert completed.state is ExecutionState.SUCCEEDED


def test_authorized_approval_response_uses_persisted_decision(
    session: Session,
    project_service: ProjectRegistrationService,
    executions: SqlAlchemyExecutionStore,
    approvals: SqlAlchemyApprovalStore,
    outbox: SqlAlchemyOutboxStore,
    inbox: SqlAlchemyInboxStore,
    audit: AuditService,
) -> None:
    adapter = RecordingOrchestrationAdapter()
    service = ExecutionService(
        executions,
        approvals,
        outbox,
        inbox,
        audit,
        project_service,
        AllowAllExecutionAuthorizer(),
        adapter,
    )
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    runtime_actor = actor("runtime-1", ActorType.SERVICE)
    approval = service.request_approval(
        RequestApprovalCommand(
            actor=runtime_actor,
            execution_id=execution.id,
            attempt=execution.attempt,
            operation="deliver",
        )
    )

    assert approval.status is ApprovalStatus.PENDING
    assert adapter.approval_resolutions == []

    decided = service.decide_approval(
        DecideApprovalCommand(
            actor=actor(),
            approval_id=approval.id,
            grant=True,
            reason="reviewed",
        )
    )

    assert decided.status is ApprovalStatus.GRANTED
    assert adapter.approval_resolutions == [
        {
            "execution_id": execution.id,
            "attempt": execution.attempt,
            "operation": "deliver",
            "approval_id": approval.id,
            "granted": True,
            "reason": "reviewed",
        }
    ]
    records = audit_records(session, "execution.approval")
    decision_record = next(
        record
        for record in records
        if record.outcome is AuditOutcome.SUCCESS
        and record.metadata.get("approval_outcome") == "granted"
    )
    assert decision_record.correlation_id == execution.contract.correlation_id
    assert decision_record.entity_type == "approval"
    assert decision_record.entity_id == str(approval.id)


def test_approval_replay_and_terminal_decision_are_rejected(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    approvals: SqlAlchemyApprovalStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    runtime_actor = actor("runtime-1", ActorType.SERVICE)
    approval = service.request_approval(
        RequestApprovalCommand(
            actor=runtime_actor,
            execution_id=execution.id,
            attempt=execution.attempt,
            operation="deliver",
        )
    )
    service.decide_approval(
        DecideApprovalCommand(
            actor=actor(),
            approval_id=approval.id,
            grant=True,
            reason="reviewed",
        )
    )

    with pytest.raises(ApprovalAlreadyResolvedError):
        service.decide_approval(
            DecideApprovalCommand(
                actor=actor(),
                approval_id=approval.id,
                grant=False,
                reason="replay",
            )
        )
    persisted = approvals.get(approval.id)
    assert persisted is not None
    assert persisted.status is ApprovalStatus.GRANTED

    terminal_execution = service.request_execution(request_command(project.id))
    terminal_approval = service.request_approval(
        RequestApprovalCommand(
            actor=runtime_actor,
            execution_id=terminal_execution.id,
            attempt=terminal_execution.attempt,
            operation="deliver",
        )
    )
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=terminal_execution.id,
            attempt=terminal_execution.attempt,
            event_name="execution.failed",
            correlation_id=terminal_execution.contract.correlation_id,
            sequence=1,
            payload={"reason": "terminal", "evidence": evidence_payload()},
        )
    )
    with pytest.raises(ApprovalTargetNotEligibleError):
        service.decide_approval(
            DecideApprovalCommand(
                actor=actor(),
                approval_id=terminal_approval.id,
                grant=True,
                reason="terminal decision",
            )
        )
    pending = approvals.get(terminal_approval.id)
    assert pending is not None
    assert pending.status is ApprovalStatus.PENDING

    denials = [
        record
        for record in audit_records(session, "execution.approval")
        if record.outcome is AuditOutcome.DENIED
        and record.correlation_id == execution.contract.correlation_id
    ]
    assert any(record.entity_type == "approval" for record in denials)


def test_fabricated_and_mismatched_approval_decisions_are_rejected(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
    approvals: SqlAlchemyApprovalStore,
) -> None:
    project = project_service.register(register_command())
    execution = service.request_execution(request_command(project.id))
    missing_id = new_uuid7()

    with pytest.raises(ApprovalNotFoundError):
        service.decide_approval(
            DecideApprovalCommand(
                actor=actor(),
                approval_id=missing_id,
                grant=True,
                reason="fabricated",
            )
        )
    missing_records = audit_records(session, "execution.approval")
    assert any(
        record.outcome is AuditOutcome.DENIED
        and record.entity_type == "approval"
        and record.entity_id == str(missing_id)
        for record in missing_records
    )

    runtime_actor = actor("runtime-1", ActorType.SERVICE)
    approval = service.request_approval(
        RequestApprovalCommand(
            actor=runtime_actor,
            execution_id=execution.id,
            attempt=execution.attempt,
            operation="deliver",
        )
    )
    with pytest.raises(InvalidExecutionIdentityError):
        service.decide_approval(
            DecideApprovalCommand(
                actor=actor(),
                approval_id=approval.id,
                grant=True,
                reason="wrong execution",
                execution_id=new_uuid7(),
            )
        )
    pending = approvals.get(approval.id)
    assert pending is not None
    assert pending.status is ApprovalStatus.PENDING
    assert any(
        record.outcome is AuditOutcome.DENIED
        and record.entity_type == "approval"
        and record.entity_id == str(approval.id)
        and record.correlation_id == execution.contract.correlation_id
        for record in audit_records(session, "execution.approval")
    )


def test_eligibility_denial_audit_uses_project_entity(
    session: Session,
    project_service: ProjectRegistrationService,
    service: ExecutionService,
) -> None:
    project = project_service.register(register_command())
    project_service.suspend(
        SuspendProjectCommand(actor=actor(), project_id=project.id, reason="maintenance")
    )
    correlation_id = new_uuid7()

    with pytest.raises(ExecutionNotEligibleError):
        service.request_execution(request_command(project.id, correlation_id=correlation_id))

    records = audit_records(session, "execution.acceptance")
    denial = next(
        record
        for record in records
        if record.correlation_id == correlation_id and record.outcome is AuditOutcome.DENIED
    )
    assert denial.entity_type == "project"
    assert denial.entity_id == str(project.id)
