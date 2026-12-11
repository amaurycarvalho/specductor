from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from tests.support import AllowAllExecutionAuthorizer

from specductor.application.audit import AuditService
from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.execution import (
    ExecutionService,
    ReportExecutionEventCommand,
    RequestExecutionCommand,
)
from specductor.application.profile_bootstrap import ensure_initial_profiles
from specductor.application.registration import (
    ProjectRegistrationService,
    RegisterProjectCommand,
    RepositoryInput,
)
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.configuration_profile import (
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    ApprovalConcurrencyConflictError,
    ExecutionConcurrencyConflictError,
    MissingExecutionEventSequenceError,
)
from specductor.domain.execution import (
    ApprovalRequest,
    Execution,
    ExecutionContract,
    ExecutionEvent,
    ExecutionState,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.messaging import InboxRecord
from specductor.infrastructure.audit_repository import SqlAlchemyAuditStore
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


def actor(actor_id: str = "admin-1") -> ActorContext:
    return ActorContext(
        actor_id=actor_id,
        actor_type=ActorType.HUMAN,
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


def register_command(slug: str, external_id: str) -> RegisterProjectCommand:
    return RegisterProjectCommand(
        actor=actor(),
        slug=slug,
        display_name=slug.title(),
        profile_selections=selections(),
        repositories=(RepositoryInput(provider="github", external_id=external_id, locator=slug),),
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


def make_execution(
    project_service: ProjectRegistrationService,
    *,
    slug: str = "concurrency",
    external_id: str = "1",
    state: ExecutionState = ExecutionState.RUNNING,
) -> tuple[object, Execution]:
    project = project_service.register(register_command(slug, external_id))
    association = project_service.require_primary_association(project.id)
    contract = ExecutionContract(
        execution_id=new_uuid7(),
        project_id=project.id,
        repository_id=association.repository_id,
        association_id=association.id,
        workspace_reference="workspace-1",
        specification_reference="spec-1",
        objective="Concurrency test",
        requested_operation="implement-change",
        authorized_capabilities=frozenset({"repo.read"}),
        timeout_seconds=600,
        approval_requirements=frozenset(),
        correlation_id=new_uuid7(),
        requesting_actor=actor(),
    )
    return project, Execution(contract=contract, state=state)


def test_competing_terminal_execution_transitions_commit_once(
    session: Session,
    engine,
    project_service: ProjectRegistrationService,
) -> None:
    _, execution = make_execution(project_service)
    store = SqlAlchemyExecutionStore(session)
    store.add_execution(execution)
    store.commit()

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = Barrier(2)
    outcomes: list[str] = []

    def attempt(target: ExecutionState) -> None:
        with factory() as competing:
            competing_store = SqlAlchemyExecutionStore(competing)
            current = competing_store.get_execution(execution.id)
            assert current is not None
            assert current.version == 1
            moved = current.transition_to(target)
            barrier.wait(timeout=10)
            try:
                competing_store.save_execution(moved)
                competing_store.commit()
                outcomes.append("committed")
            except ExecutionConcurrencyConflictError:
                competing_store.rollback()
                outcomes.append("conflict")

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(attempt, ExecutionState.SUCCEEDED),
            pool.submit(attempt, ExecutionState.FAILED),
        ]
        for future in futures:
            future.result()

    assert sorted(outcomes) == ["committed", "conflict"]

    with factory() as verifier:
        final = SqlAlchemyExecutionStore(verifier).get_execution(execution.id)
        assert final is not None
        assert final.state in {ExecutionState.SUCCEEDED, ExecutionState.FAILED}
        assert final.version == 2


def test_competing_approval_decisions_commit_once(
    session: Session,
    engine,
    project_service: ProjectRegistrationService,
) -> None:
    _, execution = make_execution(project_service, state=ExecutionState.AUTHORIZED)
    executions = SqlAlchemyExecutionStore(session)
    executions.add_execution(execution)
    approvals = SqlAlchemyApprovalStore(session)
    approval = ApprovalRequest(
        execution_id=execution.id,
        attempt=execution.attempt,
        operation="deliver",
        requested_by=actor("requester"),
    )
    approvals.add(approval)
    approvals.commit()

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = Barrier(2)
    outcomes: list[str] = []

    def decide(grant: bool, actor_id: str) -> None:
        with factory() as competing:
            competing_approvals = SqlAlchemyApprovalStore(competing)
            current = competing_approvals.get(approval.id)
            assert current is not None
            assert current.version == 1
            decided = (
                current.grant(actor(actor_id), "grant")
                if grant
                else current.reject(actor(actor_id), "reject")
            )
            barrier.wait(timeout=10)
            try:
                competing_approvals.save(decided)
                competing_approvals.commit()
                outcomes.append("committed")
            except ApprovalConcurrencyConflictError:
                competing_approvals.rollback()
                outcomes.append("conflict")

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(decide, True, "approver-1"),
            pool.submit(decide, False, "approver-2"),
        ]
        for future in futures:
            future.result()

    assert sorted(outcomes) == ["committed", "conflict"]

    with factory() as verifier:
        final = SqlAlchemyApprovalStore(verifier).get(approval.id)
        assert final is not None
        assert final.status.value in {"granted", "rejected"}
        assert final.version == 2


def test_terminal_execution_and_approval_rows_cannot_be_rewritten(
    session: Session,
    project_service: ProjectRegistrationService,
) -> None:
    _, execution = make_execution(project_service)
    executions = SqlAlchemyExecutionStore(session)
    executions.add_execution(execution)
    executions.save_execution(execution.transition_to(ExecutionState.SUCCEEDED))
    executions.commit()

    with pytest.raises(DBAPIError):
        session.execute(
            text("UPDATE execution_requests SET status = 'failed' WHERE id = :id"),
            {"id": execution.id},
        )
    session.rollback()

    _, approval_execution = make_execution(
        project_service, slug="approval-terminal", external_id="2"
    )
    executions.add_execution(approval_execution)
    approvals = SqlAlchemyApprovalStore(session)
    approval = ApprovalRequest(
        execution_id=approval_execution.id,
        attempt=approval_execution.attempt,
        operation="deliver",
        requested_by=actor("requester"),
    )
    approvals.add(approval)
    approvals.save(approval.grant(actor("approver"), "approved"))
    approvals.commit()

    with pytest.raises(DBAPIError):
        session.execute(
            text("UPDATE approval_requests SET status = 'rejected' WHERE id = :id"),
            {"id": approval.id},
        )
    session.rollback()


def test_duplicate_event_sequence_is_rejected(
    session: Session,
    project_service: ProjectRegistrationService,
) -> None:
    _, execution = make_execution(project_service)
    store = SqlAlchemyExecutionStore(session)
    store.add_execution(execution)
    store.add_event(
        ExecutionEvent(
            execution_id=execution.id,
            attempt=execution.attempt,
            event_type="execution.provisioning",
            sequence=1,
        )
    )
    store.commit()

    with pytest.raises(IntegrityError):
        store.add_event(
            ExecutionEvent(
                execution_id=execution.id,
                attempt=execution.attempt,
                event_type="execution.started",
                sequence=1,
            )
        )
    store.rollback()


def test_state_changing_event_requires_ordering(
    session: Session,
    project_service: ProjectRegistrationService,
    audit: AuditService,
) -> None:
    project = project_service.register(register_command("ordering", "3"))
    service = ExecutionService(
        SqlAlchemyExecutionStore(session),
        SqlAlchemyApprovalStore(session),
        SqlAlchemyOutboxStore(session),
        SqlAlchemyInboxStore(session),
        audit,
        project_service,
        AllowAllExecutionAuthorizer(),
    )
    execution = service.request_execution(
        RequestExecutionCommand(
            actor=actor(),
            project_id=project.id,
            requested_operation="implement-change",
            objective="Ordering test",
            workspace_reference="workspace-1",
            specification_reference="spec-1",
            requested_capabilities=frozenset({"repo.read"}),
        )
    )

    with pytest.raises(MissingExecutionEventSequenceError):
        service.report_event(
            ReportExecutionEventCommand(
                actor=actor(),
                message_id=new_uuid7(),
                execution_id=execution.id,
                attempt=execution.attempt,
                event_name="execution.provisioning",
                correlation_id=execution.contract.correlation_id,
                sequence=0,
            )
        )

    current = SqlAlchemyExecutionStore(session).get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.AUTHORIZED


def test_diagnostic_events_without_sequence_use_message_identity(
    session: Session,
    project_service: ProjectRegistrationService,
    audit: AuditService,
) -> None:
    project = project_service.register(register_command("diagnostic", "4"))
    store = SqlAlchemyExecutionStore(session)
    service = ExecutionService(
        store,
        SqlAlchemyApprovalStore(session),
        SqlAlchemyOutboxStore(session),
        SqlAlchemyInboxStore(session),
        audit,
        project_service,
        AllowAllExecutionAuthorizer(),
    )
    execution = service.request_execution(
        RequestExecutionCommand(
            actor=actor(),
            project_id=project.id,
            requested_operation="implement-change",
            objective="Diagnostic test",
            workspace_reference="workspace-1",
            specification_reference="spec-1",
            requested_capabilities=frozenset({"repo.read"}),
        )
    )
    message_id = new_uuid7()

    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=message_id,
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="connection.opened",
            correlation_id=execution.contract.correlation_id,
        )
    )
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=message_id,
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="connection.opened",
            correlation_id=execution.contract.correlation_id,
        )
    )
    service.report_event(
        ReportExecutionEventCommand(
            actor=actor(),
            message_id=new_uuid7(),
            execution_id=execution.id,
            attempt=execution.attempt,
            event_name="connection.opened",
            correlation_id=execution.contract.correlation_id,
        )
    )

    events = store.events_for_execution(execution.id)
    assert len([event for event in events if event.diagnostic]) == 2
    assert all(event.sequence == 0 for event in events if event.diagnostic)


def test_concurrent_duplicate_inbox_record_affects_one_transaction(
    session: Session,
    engine,
) -> None:
    record = InboxRecord(message_id=new_uuid7(), consumer="concurrent")
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = Barrier(2)
    outcomes: list[bool] = []

    def insert() -> None:
        with factory() as competing:
            barrier.wait(timeout=10)
            recorded = SqlAlchemyInboxStore(competing).record(record)
            outcomes.append(recorded)
            competing.commit()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(insert), pool.submit(insert)]
        for future in futures:
            future.result()

    assert sorted(outcomes) == [False, True]
    assert SqlAlchemyInboxStore(session).count() == 1


def test_execution_binding_must_match_canonical_association(
    session: Session,
    project_service: ProjectRegistrationService,
) -> None:
    first = project_service.register(register_command("binding-first", "5"))
    second = project_service.register(register_command("binding-second", "6"))
    first_association = project_service.require_primary_association(first.id)
    second_association = project_service.require_primary_association(second.id)
    store = SqlAlchemyExecutionStore(session)

    mismatches = (
        (first.id, first_association.repository_id, second_association.id),
        (first.id, second_association.repository_id, first_association.id),
        (second.id, first_association.repository_id, first_association.id),
    )
    for project_id, repository_id, association_id in mismatches:
        execution = Execution(
            contract=ExecutionContract(
                execution_id=new_uuid7(),
                project_id=project_id,
                repository_id=repository_id,
                association_id=association_id,
                workspace_reference="workspace-1",
                specification_reference="spec-1",
                objective="Binding test",
                requested_operation="implement-change",
                authorized_capabilities=frozenset({"repo.read"}),
                timeout_seconds=600,
                approval_requirements=frozenset(),
                correlation_id=new_uuid7(),
                requesting_actor=actor(),
            ),
            state=ExecutionState.AUTHORIZED,
        )
        with pytest.raises(DBAPIError):
            store.add_execution(execution)
        store.rollback()

