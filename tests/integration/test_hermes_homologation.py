from __future__ import annotations

import os
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from tests.orchestration_support import (
    COMMAND_CONSUMER,
    PUBLISHER,
    actor,
    build_harness,
    messaging_policy,
    register_project,
)

from specductor.application.execution import RequestExecutionCommand
from specductor.application.messaging import InboxProcessor, OutboxPublisher
from specductor.application.orchestration import (
    ConsumerUnitOfWork,
    ExecutionCommandConsumer,
    ExecutionTerminationConsumer,
)
from specductor.domain.execution import ExecutionState
from specductor.infrastructure.broker import InMemoryBroker
from specductor.integration.orchestration import (
    CANCELLATION_CAPABILITY,
    COMPATIBILITY_CAPABILITY,
    DISPATCH_CAPABILITY,
    EVENT_DELIVERY_CAPABILITY,
    HOMOLOGATION,
    PINNED_HERMES_VERSION,
    RECOVERY_CAPABILITY,
    HermesApiAdapter,
    HermesApiError,
    HomologationCapability,
    HomologationEvidence,
)

HERMES_URL = os.environ.get("TEST_HERMES_URL")
HERMES_API_KEY = os.environ.get("TEST_HERMES_API_KEY")
HERMES_PROVIDER_KEY = next(
    (
        value
        for name in (
            "DEEPSEEK_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "OPENROUTER_API_KEY",
            "TEST_HERMES_PROVIDER_KEY",
        )
        if (value := os.environ.get(name))
    ),
    None,
)

if (HERMES_URL is None or HERMES_API_KEY is None or HERMES_PROVIDER_KEY is None) and os.environ.get(
    "HERMES_REQUIRE"
) != "1":
    pytestmark = [
        pytest.mark.hermes,
        pytest.mark.skip(
            reason="TEST_HERMES_URL, TEST_HERMES_API_KEY, or provider key is not configured"
        ),
    ]
else:
    pytestmark = pytest.mark.hermes


def require_env() -> tuple[str, str]:
    if HERMES_URL is None or HERMES_API_KEY is None or HERMES_PROVIDER_KEY is None:
        pytest.fail("Hermes homologation environment is incomplete")
    return HERMES_URL, HERMES_API_KEY


def runtime_evidence() -> HomologationEvidence:
    exercised = (
        COMPATIBILITY_CAPABILITY,
        "authentication",
        "session.behavior",
        DISPATCH_CAPABILITY,
        CANCELLATION_CAPABILITY,
        EVENT_DELIVERY_CAPABILITY,
        RECOVERY_CAPABILITY,
    )
    return HomologationEvidence(
        runtime="hermes-agent",
        version=PINNED_HERMES_VERSION,
        capabilities=tuple(
            HomologationCapability(name, True, "exercised by actual-runtime homologation test")
            for name in exercised
        ),
    )


@pytest.fixture()
def adapter() -> HermesApiAdapter:
    url, key = require_env()
    value = HermesApiAdapter(
        url,
        key,
        homologation=runtime_evidence(),
        timeout_seconds=60.0,
    )
    try:
        yield value
    finally:
        value.close()


def test_runtime_communication_authentication_readiness_and_capabilities(
    adapter: HermesApiAdapter,
) -> None:
    health = adapter.health()
    assert health.get("status") == "ok"

    readiness = adapter.readiness()
    assert readiness.get("status") not in {"", "starting", "not_ready", "failed", "error"}
    assert isinstance(readiness.get("readiness"), dict)

    capabilities = adapter.capabilities()
    assert capabilities.get("object") == "hermes.api_server.capabilities"
    assert capabilities.get("platform") == "hermes-agent"
    features = adapter.capability_features()
    for feature in ("run_submission", "run_status", "run_events_sse", "run_stop"):
        assert features.get(feature) is True


def test_bad_credentials_are_rejected(adapter: HermesApiAdapter) -> None:
    url, _ = require_env()
    bad = HermesApiAdapter(url, "wrong-key-for-homologation", homologation=runtime_evidence())
    try:
        with pytest.raises(HermesApiError) as error:
            bad.capabilities()
        assert error.value.status_code == 401
    finally:
        bad.close()


def dispatch_envelope() -> object:
    from specductor.domain.execution import DispatchEnvelope
    from specductor.domain.ids import new_uuid7

    return DispatchEnvelope(
        execution_id=new_uuid7(),
        project_id=new_uuid7(),
        repository_id=new_uuid7(),
        association_id=new_uuid7(),
        workspace_reference="homologation-workspace",
        requested_operation="homologation-cancellation",
        objective="Use the terminal to run `sleep 5`, then report that it finished.",
        specification_reference="homologation-spec",
        authorized_capabilities=frozenset(),
        timeout_seconds=120,
        approval_requirements=frozenset(),
        correlation_id=new_uuid7(),
        tracing_id=new_uuid7(),
        attempt=1,
    )


def test_dispatch_status_events_and_cancellation(adapter: HermesApiAdapter) -> None:
    from specductor.domain.execution import PlatformEventType
    from specductor.integration.orchestration import RuntimeEvent

    envelope = dispatch_envelope()
    acceptance = adapter.dispatch(envelope)
    assert acceptance.runtime_reference.startswith("run_")
    assert acceptance.execution_id == envelope.execution_id
    assert acceptance.attempt == envelope.attempt

    deadline = time.monotonic() + 120
    event_names: list[str] = []
    for event in adapter.stream_events(acceptance.runtime_reference):
        name = event.get("event")
        if isinstance(name, str):
            event_names.append(name)
            mapped = adapter.translate_event(
                RuntimeEvent(
                    name=name,
                    execution_id=envelope.execution_id,
                    attempt=envelope.attempt,
                )
            )
            if name in {"run.completed", "run.failed", "run.cancelled", "run.interrupted"}:
                assert mapped in {
                    PlatformEventType.COMPLETED,
                    PlatformEventType.FAILED,
                    PlatformEventType.CANCELLED,
                    PlatformEventType.INTERRUPTED,
                }
        if time.monotonic() > deadline:
            break
    assert event_names

    status = adapter.get_run(acceptance.runtime_reference)
    assert status.get("run_id") == acceptance.runtime_reference
    assert status.get("status") in {
        "queued",
        "running",
        "waiting_for_approval",
        "stopping",
        "completed",
        "failed",
        "cancelled",
        "interrupted",
    }
    if status.get("status") not in {"completed", "failed", "cancelled", "interrupted"}:
        adapter.cancel(envelope.execution_id, envelope.attempt, acceptance.runtime_reference)


def test_dispatch_idempotency_and_connection_failure(adapter: HermesApiAdapter) -> None:
    envelope = dispatch_envelope()
    first = adapter.dispatch(envelope)
    second = adapter.dispatch(envelope)
    assert first.runtime_reference == second.runtime_reference

    unreachable = HermesApiAdapter(
        "http://127.0.0.1:9",
        "test-api-key",
        homologation=runtime_evidence(),
        timeout_seconds=1.0,
    )
    try:
        with pytest.raises(HermesApiError) as error:
            unreachable.capabilities()
        assert error.value.retryable is True
    finally:
        unreachable.close()


def test_successful_run_completes_with_configured_model(adapter: HermesApiAdapter) -> None:
    from specductor.domain.execution import DispatchEnvelope
    from specductor.domain.ids import new_uuid7

    envelope = DispatchEnvelope(
        execution_id=new_uuid7(),
        project_id=new_uuid7(),
        repository_id=new_uuid7(),
        association_id=new_uuid7(),
        workspace_reference="homologation-workspace",
        requested_operation="homologation-success",
        objective="Reply with exactly the word HERMES and nothing else.",
        specification_reference="homologation-spec",
        authorized_capabilities=frozenset(),
        timeout_seconds=120,
        approval_requirements=frozenset(),
        correlation_id=new_uuid7(),
        tracing_id=new_uuid7(),
        attempt=1,
    )
    acceptance = adapter.dispatch(envelope)
    deadline = time.monotonic() + 120
    status = adapter.get_run(acceptance.runtime_reference)
    while (
        status.get("status")
        not in {
            "completed",
            "failed",
            "cancelled",
            "interrupted",
        }
        and time.monotonic() < deadline
    ):
        time.sleep(1)
        status = adapter.get_run(acceptance.runtime_reference)
    assert status.get("status") == "completed"
    assert "HERMES" in str(status.get("output", ""))


def test_cancellation_is_observed_when_runtime_is_active(adapter: HermesApiAdapter) -> None:
    from specductor.domain.execution import DispatchEnvelope
    from specductor.domain.ids import new_uuid7

    envelope = DispatchEnvelope(
        execution_id=new_uuid7(),
        project_id=new_uuid7(),
        repository_id=new_uuid7(),
        association_id=new_uuid7(),
        workspace_reference="homologation-workspace",
        requested_operation="homologation-stop",
        objective="Use the terminal to run the command `sleep 30`, then report that it finished.",
        specification_reference="homologation-spec",
        authorized_capabilities=frozenset(),
        timeout_seconds=120,
        approval_requirements=frozenset(),
        correlation_id=new_uuid7(),
        tracing_id=new_uuid7(),
        attempt=1,
    )
    acceptance = adapter.dispatch(envelope)
    try:
        adapter.cancel(envelope.execution_id, envelope.attempt, acceptance.runtime_reference)
    except HermesApiError as error:
        if error.code != "run_not_active":
            raise
    deadline = time.monotonic() + 45
    status = adapter.get_run(acceptance.runtime_reference)
    while (
        status.get("status")
        not in {
            "completed",
            "failed",
            "cancelled",
            "interrupted",
        }
        and time.monotonic() < deadline
    ):
        time.sleep(1)
        status = adapter.get_run(acceptance.runtime_reference)
    assert status.get("status") in {
        "cancelled",
        "interrupted",
    }


def test_approvals_remain_unverified() -> None:
    assert "approvals" not in HOMOLOGATION.verified_capabilities
    assert "approvals" in HOMOLOGATION.excluded_capabilities


def _publish_pending(harness, broker: InMemoryBroker) -> None:
    report = OutboxPublisher(
        harness.outbox,
        broker,
        security=messaging_policy(),
        publisher=PUBLISHER,
    ).publish_pending()
    assert report.published


def _consume_commands(harness, broker: InMemoryBroker, consumer) -> None:
    InboxProcessor(
        harness.inbox,
        broker,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume(
        "specductor.execution.commands",
        "execution-commands",
        consumer.handle,
    )


def test_control_plane_timeout_stops_real_runtime(
    adapter: HermesApiAdapter,
    session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = harness.service.request_execution(
        RequestExecutionCommand(
            actor=actor(),
            project_id=project.id,
            requested_operation="homologation-timeout",
            objective=(
                "Use the terminal to run the command `sleep 60`. "
                "Do nothing else until it finishes, then reply DONE."
            ),
            workspace_reference="homologation-workspace",
            specification_reference="homologation-spec",
            requested_capabilities=frozenset(),
            timeout_seconds=300,
            approval_requirements=frozenset(),
        )
    )
    broker = InMemoryBroker()
    _publish_pending(harness, broker)
    _consume_commands(
        harness,
        broker,
        ExecutionCommandConsumer(
            ConsumerUnitOfWork(harness.executions, harness.audit),
            harness.authorizer,
            adapter,
        ),
    )
    sessions = harness.executions.sessions_for_execution(execution.id)
    runtime_reference = sessions[0].runtime_reference
    assert runtime_reference is not None
    assert adapter.get_run(runtime_reference).get("status") in {
        "queued",
        "running",
        "waiting_for_approval",
    }

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    harness.executions.save_execution(
        replace(current, deadline_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    harness.executions.commit()
    timeout_report = harness.service.evaluate_timeouts(actor(), project.id)
    assert execution.id in timeout_report.interrupted

    _publish_pending(harness, broker)
    _consume_commands(
        harness,
        broker,
        ExecutionTerminationConsumer(
            ConsumerUnitOfWork(harness.executions, harness.audit),
            harness.authorizer,
            adapter,
        ),
    )

    deadline = time.monotonic() + 60
    status = adapter.get_run(runtime_reference)
    while (
        status.get("status")
        not in {
            "completed",
            "failed",
            "cancelled",
            "interrupted",
        }
        and time.monotonic() < deadline
    ):
        time.sleep(1)
        status = adapter.get_run(runtime_reference)
    assert status.get("status") in {"cancelled", "interrupted"}

    persisted = harness.executions.get_execution(execution.id)
    assert persisted is not None
    assert persisted.state is ExecutionState.INTERRUPTED
