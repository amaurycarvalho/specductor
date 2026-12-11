import pytest
from tests.support import RecordingOrchestrationAdapter

from specductor.domain.errors import UnsupportedRuntimeCapabilityError
from specductor.domain.execution import DispatchEnvelope, PlatformEventType
from specductor.domain.ids import new_uuid7
from specductor.integration import orchestration
from specductor.integration.orchestration import (
    APPROVAL_CAPABILITY,
    CANCELLATION_CAPABILITY,
    DISPATCH_CAPABILITY,
    EVENT_DELIVERY_CAPABILITY,
    HOMOLOGATION,
    PINNED_HERMES_VERSION,
    RECOVERY_CAPABILITY,
    HermesCandidateAdapter,
    HomologationCapability,
    HomologationEvidence,
    RuntimeCapabilityGate,
    RuntimeEvent,
    TranslatedDispatch,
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


def runtime_event(envelope: DispatchEnvelope, name: str = "execution.completed") -> RuntimeEvent:
    return RuntimeEvent(
        name=name,
        execution_id=envelope.execution_id,
        attempt=envelope.attempt,
    )


def unverified_evidence() -> HomologationEvidence:
    return HomologationEvidence(runtime="hermes-agent", version=PINNED_HERMES_VERSION)


def test_homologation_excludes_unverified_capabilities() -> None:
    assert HOMOLOGATION.version == PINNED_HERMES_VERSION
    assert HOMOLOGATION.verified_capabilities == frozenset(
        {
            DISPATCH_CAPABILITY,
            "protocol.compatibility",
            "authentication",
            CANCELLATION_CAPABILITY,
            EVENT_DELIVERY_CAPABILITY,
        }
    )
    assert "session.behavior" in HOMOLOGATION.excluded_capabilities
    assert APPROVAL_CAPABILITY in HOMOLOGATION.excluded_capabilities
    assert RECOVERY_CAPABILITY in HOMOLOGATION.excluded_capabilities


def test_unverified_dispatch_fails_closed_without_acceptance_or_reference() -> None:
    adapter = HermesCandidateAdapter(homologation=unverified_evidence())
    envelope = dispatch_envelope()

    with pytest.raises(UnsupportedRuntimeCapabilityError) as error:
        adapter.dispatch(envelope)

    assert error.value.capability == DISPATCH_CAPABILITY
    assert error.value.runtime_version == PINNED_HERMES_VERSION
    assert error.value.diagnostic_context == {
        "runtime": "hermes-agent",
        "runtime_version": PINNED_HERMES_VERSION,
        "capability": DISPATCH_CAPABILITY,
    }
    assert not hasattr(error.value, "runtime_reference")
    assert not hasattr(adapter, "broker")


def test_translation_only_path_does_not_claim_runtime_acceptance() -> None:
    adapter = HermesCandidateAdapter()
    envelope = dispatch_envelope()

    translated = adapter.translate_dispatch(envelope)

    assert isinstance(translated, TranslatedDispatch)
    assert translated.execution_id == envelope.execution_id
    assert translated.authorized_capabilities == envelope.authorized_capabilities
    assert not hasattr(translated, "accepted")
    assert not hasattr(translated, "runtime_reference")


def test_unverified_runtime_controls_fail_closed() -> None:
    adapter = HermesCandidateAdapter(homologation=unverified_evidence())
    envelope = dispatch_envelope()
    event = runtime_event(envelope)

    for capability, call in (
        (CANCELLATION_CAPABILITY, lambda: adapter.cancel(envelope.execution_id, 1)),
        (
            APPROVAL_CAPABILITY,
            lambda: adapter.request_approval(envelope.execution_id, 1, "deliver"),
        ),
        (
            APPROVAL_CAPABILITY,
            lambda: adapter.resolve_approval(
                execution_id=envelope.execution_id,
                attempt=envelope.attempt,
                operation="deliver",
                approval_id=new_uuid7(),
                granted=True,
                reason="reviewed",
            ),
        ),
        (EVENT_DELIVERY_CAPABILITY, lambda: adapter.deliver_event(event)),
        (RECOVERY_CAPABILITY, lambda: adapter.recover(envelope.execution_id, 1)),
    ):
        with pytest.raises(UnsupportedRuntimeCapabilityError) as error:
            call()
        assert error.value.capability == capability


def test_event_translation_remains_available_without_delivery_capability() -> None:
    adapter = HermesCandidateAdapter()
    envelope = dispatch_envelope()

    assert (
        adapter.translate_event(runtime_event(envelope, "execution.completed"))
        is PlatformEventType.COMPLETED
    )
    assert adapter.translate_event(runtime_event(envelope, "vendor.unknown")) is None


def test_capability_gate_requires_recorded_evidence_for_enabled_capability() -> None:
    with pytest.raises(ValueError):
        HomologationCapability(DISPATCH_CAPABILITY, True, "")

    evidence = HomologationEvidence(
        runtime="hermes-agent",
        version=PINNED_HERMES_VERSION,
        capabilities=(
            HomologationCapability(
                DISPATCH_CAPABILITY,
                True,
                "Runtime dispatch response recorded for the pinned version.",
            ),
        ),
    )
    gate = RuntimeCapabilityGate(evidence, PINNED_HERMES_VERSION)
    assert gate.is_enabled(DISPATCH_CAPABILITY)
    assert not gate.is_enabled(CANCELLATION_CAPABILITY)

    mismatched = RuntimeCapabilityGate(evidence, "other-version")
    assert mismatched.enabled_capabilities == frozenset()


def test_verified_capability_records_require_unique_names() -> None:
    with pytest.raises(ValueError):
        HomologationEvidence(
            runtime="hermes-agent",
            version=PINNED_HERMES_VERSION,
            capabilities=(
                HomologationCapability(DISPATCH_CAPABILITY, False),
                HomologationCapability(DISPATCH_CAPABILITY, False),
            ),
        )


def test_recording_adapter_is_confined_to_tests() -> None:
    assert not hasattr(orchestration, "RecordingOrchestrationAdapter")
    adapter = RecordingOrchestrationAdapter()
    envelope = dispatch_envelope()
    translated = adapter.translate_dispatch(envelope)
    adapter.dispatch(envelope)

    assert translated.execution_id == envelope.execution_id
    assert adapter.translated == [envelope]
    assert adapter.dispatched == [envelope]
    assert not hasattr(translated, "accepted")
    assert not hasattr(translated, "runtime_reference")
