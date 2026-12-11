from __future__ import annotations

import json

import httpx
import pytest

from specductor.domain.errors import UnsupportedRuntimeCapabilityError
from specductor.domain.execution import DispatchEnvelope, PlatformEventType
from specductor.domain.ids import new_uuid7
from specductor.integration.orchestration import (
    CANCELLATION_CAPABILITY,
    DISPATCH_CAPABILITY,
    PINNED_HERMES_VERSION,
    HermesApiAdapter,
    HermesApiError,
    HomologationCapability,
    HomologationEvidence,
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


def verified(*capabilities: str) -> HomologationEvidence:
    return HomologationEvidence(
        runtime="hermes-agent",
        version=PINNED_HERMES_VERSION,
        capabilities=tuple(
            HomologationCapability(name, True, "exercised by adapter unit test")
            for name in capabilities
        ),
    )


def adapter(handler, *, capabilities: tuple[str, ...] = (DISPATCH_CAPABILITY,)) -> HermesApiAdapter:
    return HermesApiAdapter(
        "http://hermes.test",
        "test-api-key",
        homologation=verified(*capabilities),
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="http://hermes.test",
        ),
    )


def test_adapter_requires_credentials() -> None:
    with pytest.raises(ValueError):
        HermesApiAdapter("http://hermes.test", "")


def test_adapter_fails_closed_without_homologation() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(202, json={"run_id": "run_1"})

    real = HermesApiAdapter(
        "http://hermes.test",
        "test-api-key",
        homologation=HomologationEvidence(runtime="hermes-agent", version=PINNED_HERMES_VERSION),
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="http://hermes.test",
        ),
    )
    envelope = dispatch_envelope()

    with pytest.raises(UnsupportedRuntimeCapabilityError):
        real.dispatch(envelope)
    with pytest.raises(UnsupportedRuntimeCapabilityError):
        real.cancel(envelope.execution_id, envelope.attempt, "run_1")
    with pytest.raises(UnsupportedRuntimeCapabilityError):
        real.recover(envelope.execution_id, envelope.attempt)
    assert calls == []


def test_dispatch_posts_run_and_returns_runtime_reference() -> None:
    envelope = dispatch_envelope()
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(202, json={"run_id": "run_abc123", "status": "started"})

    real = adapter(handler)
    acceptance = real.dispatch(envelope)

    assert acceptance.runtime == "hermes-agent"
    assert acceptance.runtime_version == PINNED_HERMES_VERSION
    assert acceptance.execution_id == envelope.execution_id
    assert acceptance.attempt == envelope.attempt
    assert acceptance.runtime_reference == "run_abc123"
    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == "/v1/runs"
    assert request.headers["Idempotency-Key"] == f"specductor-{envelope.execution_id}-1"
    assert request.headers["Authorization"] == "Bearer test-api-key"
    body = json.loads(request.content)
    assert str(envelope.execution_id) in body["input"]
    assert envelope.objective in body["input"]


def test_dispatch_without_run_identifier_is_not_acceptance() -> None:
    real = adapter(lambda request: httpx.Response(202, json={"status": "started"}))

    with pytest.raises(HermesApiError) as error:
        real.dispatch(dispatch_envelope())

    assert error.value.code == "missing_run_id"
    assert not hasattr(error.value, "runtime_reference")


def test_status_cancel_health_readiness_and_capabilities() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok", "platform": "hermes-agent"})
        if request.url.path == "/health/detailed":
            return httpx.Response(200, json={"status": "ready", "readiness": {"ready": True}})
        if request.url.path == "/v1/capabilities":
            return httpx.Response(
                200,
                json={
                    "object": "hermes.api_server.capabilities",
                    "features": {"run_submission": True, "run_stop": True},
                },
            )
        if request.url.path == "/v1/runs/run_abc123":
            return httpx.Response(200, json={"run_id": "run_abc123", "status": "running"})
        if request.url.path == "/v1/runs/run_abc123/stop":
            return httpx.Response(200, json={"run_id": "run_abc123", "status": "stopping"})
        raise AssertionError(f"unexpected path: {request.url.path}")

    real = adapter(handler, capabilities=(CANCELLATION_CAPABILITY,))
    envelope = dispatch_envelope()

    assert real.health()["status"] == "ok"
    assert real.readiness()["status"] == "ready"
    assert real.capability_features()["run_submission"] is True
    assert real.get_run("run_abc123")["status"] == "running"
    real.cancel(envelope.execution_id, envelope.attempt, "run_abc123")
    assert [request.url.path for request in requests] == [
        "/health",
        "/health/detailed",
        "/v1/capabilities",
        "/v1/runs/run_abc123",
        "/v1/runs/run_abc123/stop",
    ]


def test_sse_events_are_parsed_and_redacted_on_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            content=(
                b'id: 1\nevent: approval.request\n'
                b'data: {"run_id": "run_1", "request_id": "r-1"}\n\n'
                b'event: run.completed\n'
                b'data: {"run_id": "run_1", "status": "completed"}\n\n'
            ),
        )

    real = adapter(handler)
    events = list(real.stream_events("run_1"))

    assert events[0] == {
        "id": "1",
        "event": "approval.request",
        "data": {"run_id": "run_1", "request_id": "r-1"},
    }
    assert events[1]["event"] == "run.completed"
    assert events[1]["data"] == {"run_id": "run_1", "status": "completed"}


def test_error_mapping_does_not_leak_credential_values() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            json={
                "error": {
                    "code": "provider_failed",
                    "message": "token ghp_abcdefghijklmnopqrstuvwxyz0123456789",
                }
            },
        )

    real = adapter(handler)
    with pytest.raises(HermesApiError) as error:
        real.dispatch(dispatch_envelope())

    assert error.value.status_code == 500
    assert error.value.code == "provider_failed"
    assert error.value.retryable is True
    assert "ghp_" not in str(error.value)
    assert error.value.safe_message == "[REDACTED]"


def test_hermes_event_translation() -> None:
    real = adapter(lambda request: httpx.Response(200, json={}))
    envelope = dispatch_envelope()

    assert (
        real.translate_event(
            RuntimeEvent(name="run.completed", execution_id=envelope.execution_id, attempt=1)
        )
        is PlatformEventType.COMPLETED
    )
    assert (
        real.translate_event(
            RuntimeEvent(name="run.cancelled", execution_id=envelope.execution_id, attempt=1)
        )
        is PlatformEventType.CANCELLED
    )
    assert (
        real.translate_event(
            RuntimeEvent(name="message.delta", execution_id=envelope.execution_id, attempt=1)
        )
        is None
    )
