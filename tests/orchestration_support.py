"""Shared fixtures for messaging-backed orchestration integration tests."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from specductor.application.audit import AuditService
from specductor.application.configuration_profile import ProfileRegistry
from specductor.application.execution import (
    ExecutionService,
    RequestExecutionCommand,
)
from specductor.application.messaging import AllowListMessagingPolicy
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
from specductor.domain.execution import Execution
from specductor.domain.identity import (
    MESSAGING_CONSUME_OPERATION,
    MESSAGING_PUBLISH_OPERATION,
    ServiceIdentity,
)
from specductor.domain.messaging import MessageKind, OperationEnvelope, new_envelope
from specductor.domain.project import Project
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
from tests.support import AllowAllExecutionAuthorizer

SEED_PROFILE_IDS: dict[ProfileType, str] = {
    ProfileType.SPECIFICATION_FRAMEWORK: "spec-driven-default",
    ProfileType.AGENT_ORCHESTRATOR_RUNTIME: "runtime-default",
    ProfileType.EXECUTION_ENVIRONMENT: "sandbox-default",
    ProfileType.AUTHORIZATION_POLICY: "standard-approval",
}

PUBLISHER = ServiceIdentity(
    service_id="control-plane",
    service_type="control-plane",
    permitted_operations=frozenset({MESSAGING_PUBLISH_OPERATION}),
)
COMMAND_CONSUMER = ServiceIdentity(
    service_id="execution-command-consumer",
    service_type="execution-command-consumer",
    permitted_operations=frozenset({MESSAGING_CONSUME_OPERATION}),
)
EVENT_CONSUMER = ServiceIdentity(
    service_id="execution-event-consumer",
    service_type="execution-event-consumer",
    permitted_operations=frozenset({MESSAGING_CONSUME_OPERATION}),
)


@dataclass(frozen=True, slots=True)
class OrchestrationHarness:
    """A session-bound application composition for consumer tests."""

    session: Session
    project_service: ProjectRegistrationService
    service: ExecutionService
    executions: SqlAlchemyExecutionStore
    audit: AuditService
    outbox: SqlAlchemyOutboxStore
    inbox: SqlAlchemyInboxStore
    authorizer: AllowAllExecutionAuthorizer


def build_harness(session: Session) -> OrchestrationHarness:
    registry = ProfileRegistry(SqlAlchemyProfileStore(session))
    ensure_initial_profiles(registry)
    audit = AuditService(SqlAlchemyAuditStore(session))
    project_service = ProjectRegistrationService(SqlAlchemyProjectStore(session), registry, audit)
    executions = SqlAlchemyExecutionStore(session)
    outbox = SqlAlchemyOutboxStore(session)
    inbox = SqlAlchemyInboxStore(session)
    authorizer = AllowAllExecutionAuthorizer()
    service = ExecutionService(
        executions,
        SqlAlchemyApprovalStore(session),
        outbox,
        inbox,
        audit,
        project_service,
        authorizer,
    )
    return OrchestrationHarness(
        session=session,
        project_service=project_service,
        service=service,
        executions=executions,
        audit=audit,
        outbox=outbox,
        inbox=inbox,
        authorizer=authorizer,
    )


def actor(actor_id: str = "admin-1", actor_type: ActorType = ActorType.HUMAN) -> ActorContext:
    return ActorContext(
        actor_id=actor_id,
        actor_type=actor_type,
        actor_source="control-plane",
        authorization_context="authz-admin",
    )


def register_project(
    harness: OrchestrationHarness,
    *,
    slug: str = "acme",
    external_id: str = "1",
) -> Project:
    selections = tuple(
        ConfigurationProfileSelection(
            profile_type=profile_type,
            profile_id=SEED_PROFILE_IDS[profile_type],
            version=1,
        )
        for profile_type in ProfileType
    )
    return harness.project_service.register(
        RegisterProjectCommand(
            actor=actor(),
            slug=slug,
            display_name=slug.title(),
            profile_selections=selections,
            repositories=(
                RepositoryInput(
                    provider="github",
                    external_id=external_id,
                    locator=slug,
                ),
            ),
        )
    )


def request_execution(
    harness: OrchestrationHarness,
    project: Project,
) -> Execution:
    return harness.service.request_execution(
        RequestExecutionCommand(
            actor=actor(),
            project_id=project.id,
            requested_operation="implement-change",
            objective="Implement the requested change",
            workspace_reference="workspace-1",
            specification_reference="spec-1",
            requested_capabilities=frozenset({"repo.read"}),
            timeout_seconds=600,
            approval_requirements=frozenset({"deliver"}),
        )
    )


def messaging_policy() -> AllowListMessagingPolicy:
    return AllowListMessagingPolicy(
        publishers={
            PUBLISHER.service_id: frozenset(
                {
                    "execution.requested",
                    "execution.cancellation.requested",
                    "execution.timeout.requested",
                    "execution.completed",
                    "execution.failed",
                }
            )
        },
        consumers={
            COMMAND_CONSUMER.service_id: frozenset(
                {
                    "execution.requested",
                    "execution.cancellation.requested",
                    "execution.timeout.requested",
                }
            ),
            EVENT_CONSUMER.service_id: frozenset(
                {
                    "execution.provisioning",
                    "execution.started",
                    "execution.completed",
                    "execution.failed",
                    "execution.progressed",
                    "connection.opened",
                }
            ),
        },
    )


def runtime_event(
    execution: Execution,
    message_type: str,
    *,
    sequence: int,
    attempt: int | None = None,
    payload: dict[str, object] | None = None,
    actor_context: ActorContext | None = None,
) -> OperationEnvelope:
    return new_envelope(
        message_type=message_type,
        producer="hermes-adapter",
        payload={
            "attempt": execution.attempt if attempt is None else attempt,
            "sequence": sequence,
            **(payload or {}),
        },
        actor_context=actor_context or execution.contract.requesting_actor,
        kind=MessageKind.EVENT,
        correlation_id=execution.contract.correlation_id,
        execution_id=execution.id,
        project_id=execution.project_id,
        repository_id=execution.repository_id,
    )


def ensure_session_runtime_reference(
    harness: OrchestrationHarness,
    execution: Execution,
    reference: str,
) -> None:
    sessions = harness.executions.sessions_for_execution(execution.id)
    session = next(item for item in sessions if item.attempt == execution.attempt)
    harness.executions.save_session(
        replace(session, runtime_reference=reference, updated_at=datetime.now(UTC))
    )
    harness.executions.commit()
