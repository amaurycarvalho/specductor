from specductor.domain.execution import DispatchEnvelope, PlatformEventType
from specductor.domain.ids import new_uuid7
from specductor.integration.orchestration import (
    HOMOLOGATION,
    PINNED_HERMES_VERSION,
    HermesCandidateAdapter,
    RecordingOrchestrationAdapter,
    RuntimeEvent,
)


def dispatch_envelope() -> DispatchEnvelope:
    return DispatchEnvelope(
        execution_id=new_uuid7(),
        project_id=new_uuid7(),
        repository_id=new_uuid7(),
        association_id=new_uuid7(),
        workspace_reference="workspace-1",
        requested_operation="implement",
        objective="Implement the change",
        specification_reference="spec-1",
        authorized_capabilities=frozenset({"repo.read"}),
        timeout_seconds=600,
        approval_requirements=frozenset({"deliver"}),
        correlation_id=new_uuid7(),
        tracing_id=new_uuid7(),
        attempt=1,
    )


def test_homologation_excludes_unverified_capabilities() -> None:
    assert HOMOLOGATION.version == PINNED_HERMES_VERSION
    assert HOMOLOGATION.verified_capabilities == frozenset()
    assert "protocol.compatibility" in HOMOLOGATION.excluded_capabilities


def test_hermes_adapter_translates_platform_contract_without_broker() -> None:
    adapter = HermesCandidateAdapter()
    envelope = dispatch_envelope()

    result = adapter.dispatch(envelope)
    assert result.accepted is True
    assert str(envelope.execution_id) in result.runtime_reference
    assert not hasattr(adapter, "broker")

    event = RuntimeEvent(
        name="execution.completed",
        execution_id=envelope.execution_id,
        attempt=envelope.attempt,
    )
    assert adapter.translate_event(event) is PlatformEventType.COMPLETED
    assert (
        adapter.translate_event(
            RuntimeEvent(
                name="vendor.unknown",
                execution_id=envelope.execution_id,
                attempt=envelope.attempt,
            )
        )
        is None
    )


def test_adapters_are_replaceable_behind_the_platform_interface() -> None:
    envelope = dispatch_envelope()
    first = RecordingOrchestrationAdapter()
    second = RecordingOrchestrationAdapter()

    first.dispatch(envelope)
    second.dispatch(envelope)

    assert first.dispatched == [envelope]
    assert second.dispatched == [envelope]
    assert envelope.authorized_capabilities == frozenset({"repo.read"})
