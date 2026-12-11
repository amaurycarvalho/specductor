from datetime import UTC, datetime

import pytest

from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.errors import InvalidExecutionError, InvalidExecutionTransitionError
from specductor.domain.execution import (
    DispatchEnvelope,
    Execution,
    ExecutionContract,
    ExecutionState,
    PlatformEventType,
    RecoveryDecision,
    map_runtime_event,
    state_for_event,
)
from specductor.domain.ids import new_uuid7


def actor() -> ActorContext:
    return ActorContext(
        actor_id="admin-1",
        actor_type=ActorType.HUMAN,
        actor_source="control-plane",
        authorization_context="authz-admin",
    )


def contract(**overrides: object) -> ExecutionContract:
    values: dict[str, object] = {
        "execution_id": new_uuid7(),
        "project_id": new_uuid7(),
        "repository_id": new_uuid7(),
        "association_id": new_uuid7(),
        "workspace_reference": "workspace-1",
        "specification_reference": "spec-1",
        "objective": "Implement the change",
        "requested_operation": "implement",
        "authorized_capabilities": frozenset({"repo.read"}),
        "timeout_seconds": 600,
        "approval_requirements": frozenset({"deliver"}),
        "correlation_id": new_uuid7(),
        "requesting_actor": actor(),
    }
    values.update(overrides)
    return ExecutionContract(**values)  # type: ignore[arg-type]


def execution(state: ExecutionState = ExecutionState.RECEIVED) -> Execution:
    return Execution(contract=contract(), state=state)


def test_contract_requires_every_binding() -> None:
    for field in ("project_id", "repository_id", "association_id"):
        with pytest.raises(InvalidExecutionError):
            contract(**{field: None})


def test_dispatch_envelope_contains_only_authorized_capabilities() -> None:
    value = execution(ExecutionState.AUTHORIZED)
    envelope = DispatchEnvelope.from_execution(value)
    assert envelope.authorized_capabilities == frozenset({"repo.read"})
    assert envelope.to_mapping()["authorized_capabilities"] == ["repo.read"]


def test_dispatch_envelope_round_trips_and_rejects_missing_fields() -> None:
    value = execution(ExecutionState.AUTHORIZED)
    envelope = DispatchEnvelope.from_execution(value)

    consumed = DispatchEnvelope.from_mapping(envelope.to_mapping())

    assert consumed == envelope
    mapping = envelope.to_mapping()
    del mapping["attempt"]
    with pytest.raises(InvalidExecutionError):
        DispatchEnvelope.from_mapping(mapping)


def test_state_machine_allows_only_declared_transitions() -> None:
    received = execution()
    authorized = received.transition_to(ExecutionState.AUTHORIZED)
    provisioning = authorized.transition_to(ExecutionState.PROVISIONING)
    running = provisioning.transition_to(ExecutionState.RUNNING)
    succeeded = running.transition_to(ExecutionState.SUCCEEDED)

    assert succeeded.state is ExecutionState.SUCCEEDED
    assert succeeded.is_terminal is True
    with pytest.raises(InvalidExecutionTransitionError):
        succeeded.transition_to(ExecutionState.RUNNING)
    with pytest.raises(InvalidExecutionTransitionError):
        received.transition_to(ExecutionState.RUNNING)


def test_cancellation_records_reason_and_outcome() -> None:
    running = execution(ExecutionState.RUNNING)
    cancelled = running.cancel("operator request")

    assert cancelled.state is ExecutionState.CANCELLED
    assert cancelled.cancellation_reason == "operator request"


def test_interrupted_execution_can_retry_with_a_new_attempt() -> None:
    interrupted = execution(ExecutionState.INTERRUPTED)
    retried = interrupted.resolve_recovery(RecoveryDecision.RETRY)

    assert retried.state is ExecutionState.AUTHORIZED
    assert retried.attempt == interrupted.attempt + 1
    assert interrupted.attempt == 1


def test_interrupted_execution_can_be_cleaned_up_or_abandoned() -> None:
    interrupted = execution(ExecutionState.INTERRUPTED)
    cleaned = interrupted.resolve_recovery(RecoveryDecision.CLEANUP)
    abandoned = interrupted.resolve_recovery(RecoveryDecision.ABANDON)

    assert cleaned.state is ExecutionState.CANCELLED
    assert abandoned.state is ExecutionState.FAILED


def test_runtime_event_mapping_is_stable_and_unmapped_is_none() -> None:
    assert map_runtime_event("execution.completed") is PlatformEventType.COMPLETED
    assert map_runtime_event("connection.opened") is None
    assert map_runtime_event("vendor.unknown.event") is None
    assert state_for_event(PlatformEventType.COMPLETED) is ExecutionState.SUCCEEDED


def test_contract_timestamps_are_timezone_aware() -> None:
    value = execution(ExecutionState.AUTHORIZED)
    assert value.created_at.tzinfo is not None
    assert value.updated_at.tzinfo is not None
    assert value.updated_at.tzinfo == UTC
    assert isinstance(datetime.now(UTC), datetime)
