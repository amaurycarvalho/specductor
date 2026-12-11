"""SQLAlchemy implementations of execution, session, event, and approval stores."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.errors import (
    ApprovalConcurrencyConflictError,
    ExecutionConcurrencyConflictError,
)
from specductor.domain.execution import (
    ApprovalRequest,
    ApprovalStatus,
    EvidenceReference,
    Execution,
    ExecutionContract,
    ExecutionEvent,
    ExecutionSession,
    ExecutionState,
    is_terminal,
)
from specductor.infrastructure.models import (
    ApprovalRequestModel,
    ExecutionEventModel,
    ExecutionRequestModel,
    ExecutionSessionModel,
)


class SqlAlchemyExecutionStore:
    """Persist execution requests, sessions, and event history."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def add_execution(self, execution: Execution) -> None:
        self._session.add(_to_execution_model(execution))
        self._session.flush()

    def save_execution(self, execution: Execution) -> None:
        statement = (
            update(ExecutionRequestModel)
            .where(
                ExecutionRequestModel.id == execution.id,
                ExecutionRequestModel.version == execution.version,
            )
            .values(
                status=execution.state.value,
                attempt=execution.attempt,
                version=ExecutionRequestModel.version + 1,
                updated_at=execution.updated_at,
                failure_reason=execution.failure_reason,
                cancellation_reason=execution.cancellation_reason,
                cancellation_requested_at=execution.cancellation_requested_at,
                cancellation_observed_at=execution.cancellation_observed_at,
                deadline_at=execution.deadline_at,
                evidence_json=[_evidence_to_mapping(item) for item in execution.evidence],
            )
            .execution_options(synchronize_session="fetch")
        )
        result = self._session.execute(statement)
        if getattr(result, "rowcount", 0) != 1:
            raise ExecutionConcurrencyConflictError(execution.id, execution.version)
        self._session.flush()

    def get_execution(self, execution_id: UUID) -> Execution | None:
        model = self._session.get(ExecutionRequestModel, execution_id)
        return None if model is None else _to_execution_domain(model)

    def list_executions(self, states: Collection[ExecutionState]) -> Sequence[Execution]:
        statement = (
            select(ExecutionRequestModel)
            .where(ExecutionRequestModel.status.in_([state.value for state in states]))
            .order_by(ExecutionRequestModel.created_at, ExecutionRequestModel.id)
        )
        return [_to_execution_domain(model) for model in self._session.scalars(statement)]

    def add_session(self, session: ExecutionSession) -> None:
        self._session.add(_to_session_model(session))
        self._session.flush()

    def save_session(self, session: ExecutionSession) -> None:
        model = self._session.get(ExecutionSessionModel, session.id)
        if model is None:
            raise KeyError(f"execution session not found: {session.id}")
        model.status = session.state.value
        model.runtime_reference = session.runtime_reference
        model.expected_response_by = session.expected_response_by
        model.last_progress_at = session.last_progress_at
        model.updated_at = session.updated_at
        self._session.flush()

    def sessions_for_execution(self, execution_id: UUID) -> Sequence[ExecutionSession]:
        statement = (
            select(ExecutionSessionModel)
            .where(ExecutionSessionModel.execution_id == execution_id)
            .order_by(ExecutionSessionModel.attempt, ExecutionSessionModel.created_at)
        )
        return [_to_session_domain(model) for model in self._session.scalars(statement)]

    def add_event(self, event: ExecutionEvent) -> None:
        self._session.add(_to_event_model(event))
        self._session.flush()

    def events_for_execution(self, execution_id: UUID) -> Sequence[ExecutionEvent]:
        statement = (
            select(ExecutionEventModel)
            .where(ExecutionEventModel.execution_id == execution_id)
            .order_by(
                ExecutionEventModel.attempt,
                ExecutionEventModel.sequence,
                ExecutionEventModel.occurred_at,
            )
        )
        return [_to_event_domain(model) for model in self._session.scalars(statement)]


class SqlAlchemyApprovalStore:
    """Persist governance approval requests and decisions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def add(self, approval: ApprovalRequest) -> None:
        self._session.add(_to_approval_model(approval))
        self._session.flush()

    def save(self, approval: ApprovalRequest) -> None:
        decided = approval.decided_by
        statement = (
            update(ApprovalRequestModel)
            .where(
                ApprovalRequestModel.id == approval.id,
                ApprovalRequestModel.version == approval.version,
            )
            .values(
                status=approval.status.value,
                version=ApprovalRequestModel.version + 1,
                decision_reason=approval.decision_reason,
                decided_at=approval.decided_at,
                decided_by_actor_id=None if decided is None else decided.actor_id,
                decided_by_actor_type=None if decided is None else decided.actor_type.value,
                decided_by_actor_source=None if decided is None else decided.actor_source,
                decided_by_authorization_context=(
                    None if decided is None else decided.authorization_context
                ),
            )
            .execution_options(synchronize_session="fetch")
        )
        result = self._session.execute(statement)
        if getattr(result, "rowcount", 0) != 1:
            raise ApprovalConcurrencyConflictError(approval.id, approval.version)
        self._session.flush()

    def get(self, approval_id: UUID) -> ApprovalRequest | None:
        model = self._session.get(ApprovalRequestModel, approval_id)
        return None if model is None else _to_approval_domain(model)

    def list_for_execution(self, execution_id: UUID) -> Sequence[ApprovalRequest]:
        statement = (
            select(ApprovalRequestModel)
            .where(ApprovalRequestModel.execution_id == execution_id)
            .order_by(ApprovalRequestModel.created_at, ApprovalRequestModel.id)
        )
        return [_to_approval_domain(model) for model in self._session.scalars(statement)]


class SqlAlchemyExecutionStatePort:
    """Read-only execution state adapter consumed by project registration."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def project_has_active_executions(self, project_id: UUID) -> bool:
        terminal = [state.value for state in ExecutionState if is_terminal(state)]
        statement = (
            select(ExecutionRequestModel.id)
            .where(
                ExecutionRequestModel.project_id == project_id,
                ExecutionRequestModel.status.not_in(terminal),
            )
            .limit(1)
        )
        return self._session.scalar(statement) is not None

    def repository_has_active_executions(self, repository_id: UUID) -> bool:
        terminal = [state.value for state in ExecutionState if is_terminal(state)]
        statement = (
            select(ExecutionRequestModel.id)
            .where(
                ExecutionRequestModel.repository_id == repository_id,
                ExecutionRequestModel.status.not_in(terminal),
            )
            .limit(1)
        )
        return self._session.scalar(statement) is not None


def _to_execution_model(execution: Execution) -> ExecutionRequestModel:
    contract = execution.contract
    actor = contract.requesting_actor
    return ExecutionRequestModel(
        id=execution.id,
        project_id=contract.project_id,
        repository_id=contract.repository_id,
        association_id=contract.association_id,
        workspace_reference=contract.workspace_reference,
        specification_reference=contract.specification_reference,
        objective=contract.objective,
        requested_operation=contract.requested_operation,
        authorized_capabilities=sorted(contract.authorized_capabilities),
        approval_requirements=sorted(contract.approval_requirements),
        timeout_seconds=contract.timeout_seconds,
        expected_response_seconds=contract.expected_response_seconds,
        status=execution.state.value,
        attempt=execution.attempt,
        version=execution.version,
        contract_version=contract.schema_version,
        correlation_id=contract.correlation_id,
        tracing_id=contract.tracing_id,
        recovery_policy=contract.recovery_policy,
        status_channel=contract.status_channel,
        actor_id=actor.actor_id,
        actor_type=actor.actor_type.value,
        actor_source=actor.actor_source,
        authorization_context=actor.authorization_context,
        evidence_json=[_evidence_to_mapping(item) for item in execution.evidence],
        failure_reason=execution.failure_reason,
        cancellation_reason=execution.cancellation_reason,
        cancellation_requested_at=execution.cancellation_requested_at,
        cancellation_observed_at=execution.cancellation_observed_at,
        deadline_at=execution.deadline_at,
        created_at=execution.created_at,
        updated_at=execution.updated_at,
    )


def _to_execution_domain(model: ExecutionRequestModel) -> Execution:
    contract = ExecutionContract(
        execution_id=model.id,
        project_id=model.project_id,
        repository_id=model.repository_id,
        association_id=model.association_id,
        workspace_reference=model.workspace_reference,
        specification_reference=model.specification_reference,
        objective=model.objective,
        requested_operation=model.requested_operation,
        authorized_capabilities=frozenset(model.authorized_capabilities or []),
        timeout_seconds=model.timeout_seconds,
        approval_requirements=frozenset(model.approval_requirements or []),
        correlation_id=model.correlation_id,
        requesting_actor=ActorContext(
            actor_id=model.actor_id,
            actor_type=ActorType(model.actor_type),
            actor_source=model.actor_source,
            authorization_context=model.authorization_context,
        ),
        expected_response_seconds=model.expected_response_seconds,
        tracing_id=model.tracing_id,
        schema_version=model.contract_version,
        recovery_policy=model.recovery_policy,
        status_channel=model.status_channel,
    )
    return Execution(
        contract=contract,
        state=ExecutionState(model.status),
        attempt=model.attempt,
        version=model.version,
        created_at=model.created_at,
        updated_at=model.updated_at,
        failure_reason=model.failure_reason,
        cancellation_reason=model.cancellation_reason,
        cancellation_requested_at=model.cancellation_requested_at,
        cancellation_observed_at=model.cancellation_observed_at,
        deadline_at=model.deadline_at,
        evidence=tuple(
            EvidenceReference(
                kind=str(item.get("kind", "")),
                reference=str(item.get("reference", "")),
                execution_id=model.id,
                attempt=model.attempt,
                operation=str(item.get("operation", model.requested_operation)),
                correlation_id=model.correlation_id,
                runtime_report_id=UUID(str(item.get("runtime_report_id", model.id))),
                description=str(item.get("description", "")),
            )
            for item in model.evidence_json or []
        ),
    )


def _to_session_model(session: ExecutionSession) -> ExecutionSessionModel:
    return ExecutionSessionModel(
        id=session.id,
        execution_id=session.execution_id,
        attempt=session.attempt,
        status=session.state.value,
        runtime_reference=session.runtime_reference,
        expected_response_by=session.expected_response_by,
        last_progress_at=session.last_progress_at,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def _to_session_domain(model: ExecutionSessionModel) -> ExecutionSession:
    return ExecutionSession(
        id=model.id,
        execution_id=model.execution_id,
        attempt=model.attempt,
        state=ExecutionState(model.status),
        runtime_reference=model.runtime_reference,
        expected_response_by=model.expected_response_by,
        last_progress_at=model.last_progress_at,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _to_event_model(event: ExecutionEvent) -> ExecutionEventModel:
    return ExecutionEventModel(
        id=event.id,
        execution_id=event.execution_id,
        attempt=event.attempt,
        sequence=event.sequence,
        event_type=event.event_type,
        diagnostic=event.diagnostic,
        payload_json=dict(event.payload),
        occurred_at=event.occurred_at,
    )


def _to_event_domain(model: ExecutionEventModel) -> ExecutionEvent:
    return ExecutionEvent(
        id=model.id,
        execution_id=model.execution_id,
        attempt=model.attempt,
        sequence=model.sequence,
        event_type=model.event_type,
        diagnostic=model.diagnostic,
        payload=model.payload_json or {},
        occurred_at=model.occurred_at,
    )


def _to_approval_model(approval: ApprovalRequest) -> ApprovalRequestModel:
    requester = approval.requested_by
    return ApprovalRequestModel(
        id=approval.id,
        execution_id=approval.execution_id,
        attempt=approval.attempt,
        operation=approval.operation,
        status=approval.status.value,
        version=approval.version,
        self_approval_claimed=approval.self_approval_claimed,
        requested_by_actor_id=requester.actor_id,
        requested_by_actor_type=requester.actor_type.value,
        requested_by_actor_source=requester.actor_source,
        requested_by_authorization_context=requester.authorization_context,
        decided_by_actor_id=None,
        decided_by_actor_type=None,
        decided_by_actor_source=None,
        decided_by_authorization_context=None,
        decision_reason=None,
        created_at=approval.created_at,
        decided_at=None,
    )


def _to_approval_domain(model: ApprovalRequestModel) -> ApprovalRequest:
    requester = ActorContext(
        actor_id=model.requested_by_actor_id,
        actor_type=ActorType(model.requested_by_actor_type),
        actor_source=model.requested_by_actor_source,
        authorization_context=model.requested_by_authorization_context,
    )
    decided_by = (
        None
        if model.decided_by_actor_id is None
        else ActorContext(
            actor_id=model.decided_by_actor_id,
            actor_type=ActorType(model.decided_by_actor_type or "human"),
            actor_source=model.decided_by_actor_source or "control-plane",
            authorization_context=model.decided_by_authorization_context or "decision",
        )
    )
    return ApprovalRequest(
        id=model.id,
        execution_id=model.execution_id,
        attempt=model.attempt,
        operation=model.operation,
        requested_by=requester,
        self_approval_claimed=model.self_approval_claimed,
        status=ApprovalStatus(model.status),
        version=model.version,
        created_at=model.created_at,
        decided_by=decided_by,
        decided_at=model.decided_at,
        decision_reason=model.decision_reason,
    )


def _evidence_to_mapping(evidence: EvidenceReference) -> dict[str, object]:
    return {
        "kind": evidence.kind,
        "reference": evidence.reference,
        "execution_id": str(evidence.execution_id),
        "attempt": evidence.attempt,
        "operation": evidence.operation,
        "correlation_id": str(evidence.correlation_id),
        "runtime_report_id": str(evidence.runtime_report_id),
        "description": evidence.description,
    }
