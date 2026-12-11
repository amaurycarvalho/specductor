"""Platform-owned orchestration interface and first runtime adapter candidate.

The adapter belongs to the integration layer and isolates runtime-specific
protocol details. It does not depend on a broker and never owns execution state.
Runtime capabilities are enabled only when the homologation record marks them
verified for the pinned version. The pre-homologation adapter is
translation-only and fails closed for unsupported runtime operations.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, NoReturn, Protocol
from urllib.parse import quote
from uuid import UUID

import httpx

from specductor.domain.errors import UnsupportedRuntimeCapabilityError
from specductor.domain.execution import (
    DispatchEnvelope,
    PlatformEventType,
    map_runtime_event,
)
from specductor.domain.redaction import redact_text

PINNED_HERMES_VERSION = "v1.0.2"
PINNED_HERMES_IMAGE = "nousresearch/hermes-agent:v1.0.2"
PINNED_HERMES_IMAGE_DIGEST = (
    "sha256:08cb9e4a747055943ab6e7d9c3940c1a622cd032e7bf2f0c63cf9afcb080158a"
)
PINNED_HERMES_COMMIT = "750c82d8c6ea29fe0d431cd71d4baef86692eb64"
HERMES_RUNTIME = "hermes-agent"

DISPATCH_CAPABILITY = "dispatch"
COMPATIBILITY_CAPABILITY = "protocol.compatibility"
CANCELLATION_CAPABILITY = "cancellation"
APPROVAL_CAPABILITY = "approvals"
EVENT_DELIVERY_CAPABILITY = "event.delivery"
RECOVERY_CAPABILITY = "recovery"


class HermesApiError(Exception):
    """A redacted, explicit Hermes API failure without a false acceptance claim."""

    def __init__(
        self,
        operation: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
        message: str = "",
        retryable: bool = False,
    ) -> None:
        self.operation = operation
        self.status_code = status_code
        self.code = code
        self.retryable = retryable
        self.safe_message = redact_text(message)[:500]
        detail = f"Hermes {operation} failed"
        if status_code is not None:
            detail += f" with HTTP {status_code}"
        if code:
            detail += f" ({code})"
        super().__init__(detail)


@dataclass(frozen=True, slots=True)
class HomologationCapability:
    """One runtime capability and whether it is verified for the pinned version."""

    name: str
    verified: bool
    evidence: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("homologation capability name must be non-empty")
        if self.verified and not self.evidence.strip():
            raise ValueError("a verified capability requires recorded evidence")


@dataclass(frozen=True, slots=True)
class HomologationEvidence:
    """The recorded protocol homologation result for a runtime version."""

    runtime: str
    version: str
    capabilities: tuple[HomologationCapability, ...] = ()

    def __post_init__(self) -> None:
        if not self.runtime.strip() or not self.version.strip():
            raise ValueError("homologation runtime and version must be non-empty")
        names = [capability.name for capability in self.capabilities]
        if len(names) != len(set(names)):
            raise ValueError("homologation capabilities must be unique")

    @property
    def verified_capabilities(self) -> frozenset[str]:
        """Return only capabilities proven for the pinned version."""
        return frozenset(item.name for item in self.capabilities if item.verified)

    @property
    def excluded_capabilities(self) -> frozenset[str]:
        """Return capabilities explicitly excluded from the design."""
        return frozenset(item.name for item in self.capabilities if not item.verified)


HOMOLOGATION = HomologationEvidence(
    runtime=HERMES_RUNTIME,
    version=PINNED_HERMES_VERSION,
    capabilities=(
        HomologationCapability(
            DISPATCH_CAPABILITY,
            True,
            "Actual Gemini run completed via POST /v1/runs; "
            "tests/integration/test_hermes_homologation.py (2026-12-11).",
        ),
        HomologationCapability(
            COMPATIBILITY_CAPABILITY,
            True,
            "Pinned runtime /health, /health/detailed, and /v1/capabilities verified "
            "(2026-12-11).",
        ),
        HomologationCapability(
            "authentication",
            True,
            "Valid bearer key accepted; invalid bearer key returned HTTP 401 "
            "(2026-12-11).",
        ),
        HomologationCapability(
            "session.behavior",
            False,
            "Run/session correlation verified, but session resumption has not been exercised.",
        ),
        HomologationCapability(
            CANCELLATION_CAPABILITY,
            True,
            "Active runtime run reached terminal cancelled after stop request "
            "(2026-12-11).",
        ),
        HomologationCapability(
            APPROVAL_CAPABILITY,
            False,
            "Pinned runtime approval and clarification exchange has not been verified.",
        ),
        HomologationCapability(
            EVENT_DELIVERY_CAPABILITY,
            True,
            "SSE message.delta, run.completed, and run.failed events observed and translated "
            "(2026-12-11).",
        ),
        HomologationCapability(
            RECOVERY_CAPABILITY,
            False,
            "Idle Hermes restart verified, but active-execution recovery has not been exercised.",
        ),
    ),
)


class RuntimeCapabilityGate:
    """Enable runtime capabilities only when homologation evidence covers them."""

    def __init__(self, evidence: HomologationEvidence, runtime_version: str) -> None:
        self._runtime = evidence.runtime
        self._runtime_version = runtime_version
        self._enabled = (
            evidence.verified_capabilities if evidence.version == runtime_version else frozenset()
        )

    @property
    def enabled_capabilities(self) -> frozenset[str]:
        """Return the capabilities enabled for the selected runtime version."""
        return self._enabled

    def is_enabled(self, capability: str) -> bool:
        """Return whether the capability is enabled."""
        return capability in self._enabled

    def require(self, capability: str) -> None:
        """Raise an explicit unsupported-capability error when disabled."""
        if not self.is_enabled(capability):
            raise UnsupportedRuntimeCapabilityError(
                self._runtime,
                self._runtime_version,
                capability,
            )


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    """A runtime protocol event before platform mapping."""

    name: str
    execution_id: UUID
    attempt: int
    payload: Mapping[str, object] = field(default_factory=dict)
    sequence: int = 0


@dataclass(frozen=True, slots=True)
class TranslatedDispatch:
    """A translation-only view of a dispatch contract.

    This value deliberately carries no acceptance flag and no runtime
    reference. It proves translation, not runtime dispatch.
    """

    runtime: str
    runtime_version: str
    execution_id: UUID
    attempt: int
    workspace_reference: str
    requested_operation: str
    objective: str
    specification_reference: str
    authorized_capabilities: frozenset[str]
    approval_requirements: frozenset[str]
    correlation_id: UUID
    tracing_id: UUID


@dataclass(frozen=True, slots=True)
class RuntimeAcceptance:
    """A verified runtime acceptance returned by the orchestration adapter."""

    runtime: str
    runtime_version: str
    execution_id: UUID
    attempt: int
    runtime_reference: str

    def __post_init__(self) -> None:
        if not self.runtime.strip() or not self.runtime_version.strip():
            raise ValueError("runtime acceptance requires runtime and version")
        if not isinstance(self.execution_id, UUID):
            raise ValueError("runtime acceptance execution_id must be a UUID")
        if self.attempt < 1:
            raise ValueError("runtime acceptance attempt must be positive")
        if not self.runtime_reference.strip():
            raise ValueError("runtime acceptance requires a runtime reference")


class OrchestrationPort(Protocol):
    """Platform-owned interface implemented by each orchestration runtime adapter."""

    def translate_dispatch(self, envelope: DispatchEnvelope) -> TranslatedDispatch:
        """Translate an authorized execution contract without dispatching it."""

    def dispatch(self, envelope: DispatchEnvelope) -> RuntimeAcceptance:
        """Dispatch through verified runtime transport, or fail closed."""

    def cancel(
        self,
        execution_id: UUID,
        attempt: int,
        runtime_reference: str | None = None,
    ) -> None:
        """Request runtime cancellation through a verified capability."""

    def request_approval(self, execution_id: UUID, attempt: int, operation: str) -> None:
        """Request a runtime approval through a verified capability."""

    def resolve_approval(
        self,
        *,
        execution_id: UUID,
        attempt: int,
        operation: str,
        approval_id: UUID,
        granted: bool,
        reason: str,
    ) -> None:
        """Return only a persisted human approval decision to the runtime."""

    def deliver_event(self, event: RuntimeEvent) -> None:
        """Deliver a runtime event through a verified capability."""

    def recover(self, execution_id: UUID, attempt: int) -> None:
        """Request runtime recovery through a verified capability."""

    def translate_event(self, event: RuntimeEvent) -> PlatformEventType | None:
        """Map a runtime event to a platform event, or None when unmapped."""


class HermesCandidateAdapter:
    """A translation-only Hermes candidate that fails closed before homologation.

    No unverified Hermes capability is used. The adapter does not connect to
    RabbitMQ and does not persist or decide execution state. Translation is
    always available; dispatch and runtime controls require homologation.
    """

    def __init__(
        self,
        runtime_version: str = PINNED_HERMES_VERSION,
        homologation: HomologationEvidence = HOMOLOGATION,
    ) -> None:
        self.runtime_version = runtime_version
        self._gate = RuntimeCapabilityGate(homologation, runtime_version)

    def translate_dispatch(self, envelope: DispatchEnvelope) -> TranslatedDispatch:
        """Translate the platform contract without claiming runtime acceptance."""
        return TranslatedDispatch(
            runtime=HOMOLOGATION.runtime,
            runtime_version=self.runtime_version,
            execution_id=envelope.execution_id,
            attempt=envelope.attempt,
            workspace_reference=envelope.workspace_reference,
            requested_operation=envelope.requested_operation,
            objective=envelope.objective,
            specification_reference=envelope.specification_reference,
            authorized_capabilities=envelope.authorized_capabilities,
            approval_requirements=envelope.approval_requirements,
            correlation_id=envelope.correlation_id,
            tracing_id=envelope.tracing_id,
        )

    def dispatch(self, envelope: DispatchEnvelope) -> RuntimeAcceptance:
        """Fail closed unless runtime dispatch is homologated."""
        self._require_transport(DISPATCH_CAPABILITY)

    def cancel(
        self,
        execution_id: UUID,
        attempt: int,
        runtime_reference: str | None = None,
    ) -> None:
        """Fail closed unless runtime cancellation is homologated."""
        self._require_transport(CANCELLATION_CAPABILITY)

    def request_approval(self, execution_id: UUID, attempt: int, operation: str) -> None:
        """Fail closed unless runtime approvals are homologated."""
        self._require_transport(APPROVAL_CAPABILITY)

    def resolve_approval(
        self,
        *,
        execution_id: UUID,
        attempt: int,
        operation: str,
        approval_id: UUID,
        granted: bool,
        reason: str,
    ) -> None:
        """Fail closed unless runtime approvals are homologated."""
        self._require_transport(APPROVAL_CAPABILITY)

    def deliver_event(self, event: RuntimeEvent) -> None:
        """Fail closed unless runtime event delivery is homologated."""
        self._require_transport(EVENT_DELIVERY_CAPABILITY)

    def recover(self, execution_id: UUID, attempt: int) -> None:
        """Fail closed unless runtime recovery is homologated."""
        self._require_transport(RECOVERY_CAPABILITY)

    def translate_event(self, event: RuntimeEvent) -> PlatformEventType | None:
        """Map a runtime event by name; unknown events remain diagnostic."""
        return map_runtime_event(event.name)

    def _require_transport(self, capability: str) -> NoReturn:
        self._gate.require(capability)
        raise NotImplementedError(
            "verified Hermes runtime transport is not implemented in the candidate adapter"
        )


class HermesApiAdapter:
    """Real Hermes HTTP Runs API adapter, gated by homologation capabilities.

    The adapter never owns execution state and never treats a runtime response as
    authorization or approval. Credentials, runtime references, and error text are
    kept out of persisted platform records.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        model: str | None = None,
        runtime_version: str = PINNED_HERMES_VERSION,
        homologation: HomologationEvidence = HOMOLOGATION,
        client: httpx.Client | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        if not base_url.strip():
            raise ValueError("Hermes API base URL must be non-empty")
        if not api_key.strip():
            raise ValueError("Hermes API key must be non-empty")
        self.runtime_version = runtime_version
        self._gate = RuntimeCapabilityGate(homologation, runtime_version)
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model.strip() if model and model.strip() else None
        self._client = client or httpx.Client(
            base_url=self._base_url,
            timeout=timeout_seconds,
        )
        self._owns_client = client is None
        self._runtime_references: dict[tuple[UUID, int], str] = {}

    def close(self) -> None:
        """Release an internally owned HTTP client."""
        if self._owns_client:
            self._client.close()

    def translate_dispatch(self, envelope: DispatchEnvelope) -> TranslatedDispatch:
        """Translate the platform contract without claiming runtime acceptance."""
        return TranslatedDispatch(
            runtime=HERMES_RUNTIME,
            runtime_version=self.runtime_version,
            execution_id=envelope.execution_id,
            attempt=envelope.attempt,
            workspace_reference=envelope.workspace_reference,
            requested_operation=envelope.requested_operation,
            objective=envelope.objective,
            specification_reference=envelope.specification_reference,
            authorized_capabilities=envelope.authorized_capabilities,
            approval_requirements=envelope.approval_requirements,
            correlation_id=envelope.correlation_id,
            tracing_id=envelope.tracing_id,
        )

    def dispatch(self, envelope: DispatchEnvelope) -> RuntimeAcceptance:
        """Submit a Hermes run and return its identifier only after runtime acceptance."""
        self._gate.require(DISPATCH_CAPABILITY)
        payload: dict[str, object] = {
            "input": _dispatch_input(envelope),
        }
        if self._model is not None:
            payload["model"] = self._model
        response = self._request(
            "POST",
            "/v1/runs",
            operation="dispatch",
            json=payload,
            headers={"Idempotency-Key": _dispatch_idempotency_key(envelope)},
        )
        body = _json_object(response, "dispatch")
        run_id = body.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            raise HermesApiError(
                "dispatch",
                status_code=response.status_code,
                code="missing_run_id",
                message="runtime accepted the request without a run identifier",
            )
        run_reference = _safe_runtime_reference(run_id)
        self._runtime_references[(envelope.execution_id, envelope.attempt)] = run_reference
        return RuntimeAcceptance(
            runtime=HERMES_RUNTIME,
            runtime_version=self.runtime_version,
            execution_id=envelope.execution_id,
            attempt=envelope.attempt,
            runtime_reference=run_reference,
        )

    def cancel(
        self,
        execution_id: UUID,
        attempt: int,
        runtime_reference: str | None = None,
    ) -> None:
        """Request runtime stop for the persisted Hermes run identifier."""
        self._gate.require(CANCELLATION_CAPABILITY)
        run_reference = self._resolve_runtime_reference(
            execution_id,
            attempt,
            runtime_reference,
            operation="cancel",
        )
        self._request(
            "POST",
            f"/v1/runs/{quote(run_reference, safe='')}/stop",
            operation="cancel",
        )

    def request_approval(self, execution_id: UUID, attempt: int, operation: str) -> None:
        """Hermes approval requests are runtime-initiated; platform forwarding is not claimed."""
        self._gate.require(APPROVAL_CAPABILITY)
        raise NotImplementedError(
            "Hermes runtime approval requests are runtime-initiated and not forwarded"
        )

    def resolve_approval(
        self,
        *,
        execution_id: UUID,
        attempt: int,
        operation: str,
        approval_id: UUID,
        granted: bool,
        reason: str,
    ) -> None:
        """Return a human decision to the runtime only when approval support is verified."""
        self._gate.require(APPROVAL_CAPABILITY)
        run_reference = self._resolve_runtime_reference(
            execution_id,
            attempt,
            None,
            operation="approval",
        )
        self._request(
            "POST",
            f"/v1/runs/{quote(run_reference, safe='')}/approval",
            operation="approval",
            json={"choice": "once" if granted else "deny"},
        )

    def deliver_event(self, event: RuntimeEvent) -> None:
        """Platform-to-runtime event delivery has no verified Hermes endpoint."""
        self._gate.require(EVENT_DELIVERY_CAPABILITY)
        raise NotImplementedError(
            "Hermes runtime event delivery is not implemented for the verified API surface"
        )

    def recover(self, execution_id: UUID, attempt: int) -> None:
        """Observe the persisted runtime run during recovery."""
        self._gate.require(RECOVERY_CAPABILITY)
        run_reference = self._resolve_runtime_reference(
            execution_id,
            attempt,
            None,
            operation="recover",
        )
        self.get_run(run_reference)

    def translate_event(self, event: RuntimeEvent) -> PlatformEventType | None:
        """Map a Hermes SSE event name to a platform event, or None when unmapped."""
        return _map_hermes_event(event.name)

    def health(self) -> Mapping[str, object]:
        """Return the unauthenticated Hermes health document."""
        response = self._request("GET", "/health", operation="health")
        return _json_object(response, "health")

    def readiness(self) -> Mapping[str, object]:
        """Return the authenticated detailed readiness document."""
        response = self._request("GET", "/health/detailed", operation="readiness")
        return _json_object(response, "readiness")

    def capabilities(self) -> Mapping[str, object]:
        """Return the authenticated runtime capability document."""
        response = self._request("GET", "/v1/capabilities", operation="capabilities")
        return _json_object(response, "capabilities")

    def capability_features(self) -> Mapping[str, object]:
        """Return the runtime feature flags advertised by the pinned version."""
        features = self.capabilities().get("features")
        if not isinstance(features, Mapping):
            return {}
        return {str(key): value for key, value in features.items()}

    def get_run(self, runtime_reference: str) -> Mapping[str, object]:
        """Return pollable status for one Hermes run."""
        run_reference = _safe_runtime_reference(runtime_reference)
        response = self._request(
            "GET",
            f"/v1/runs/{quote(run_reference, safe='')}",
            operation="run status",
        )
        return _json_object(response, "run status")

    def stream_events(
        self,
        runtime_reference: str,
        *,
        last_event_id: int | None = None,
    ) -> Iterator[Mapping[str, object]]:
        """Yield parsed SSE events for one Hermes run."""
        run_reference = _safe_runtime_reference(runtime_reference)
        headers = self._headers(accept="text/event-stream")
        if last_event_id is not None:
            headers["Last-Event-ID"] = str(last_event_id)
        try:
            with self._client.stream(
                "GET",
                f"/v1/runs/{quote(run_reference, safe='')}/events",
                headers=headers,
                timeout=httpx.Timeout(30.0, read=None),
            ) as response:
                _raise_for_response(response, "run events")
                yield from _iter_sse(response.iter_lines())
        except httpx.HTTPError as error:
            raise HermesApiError(
                "run events",
                message=type(error).__name__,
                retryable=True,
            ) from error

    def _request(
        self,
        method: str,
        path: str,
        *,
        operation: str,
        headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        try:
            response = self._client.request(
                method,
                path,
                headers=self._headers(extra=headers),
                **kwargs,
            )
        except httpx.HTTPError as error:
            raise HermesApiError(
                operation,
                message=type(error).__name__,
                retryable=True,
            ) from error
        _raise_for_response(response, operation)
        return response

    def _headers(
        self,
        *,
        accept: str = "application/json",
        extra: Mapping[str, str] | None = None,
    ) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": accept,
        }
        if extra is not None:
            headers.update({str(key): str(value) for key, value in extra.items()})
        return headers

    def _resolve_runtime_reference(
        self,
        execution_id: UUID,
        attempt: int,
        runtime_reference: str | None,
        *,
        operation: str,
    ) -> str:
        reference = runtime_reference or self._runtime_references.get((execution_id, attempt))
        if reference is None:
            raise HermesApiError(
                operation,
                code="missing_runtime_reference",
                message="persisted runtime reference is required",
            )
        return _safe_runtime_reference(reference)


def _dispatch_input(envelope: DispatchEnvelope) -> str:
    capabilities = ", ".join(sorted(envelope.authorized_capabilities)) or "none"
    approvals = ", ".join(sorted(envelope.approval_requirements)) or "none"
    return (
        "SpecDuctor governed execution\n"
        f"Operation: {envelope.requested_operation}\n"
        f"Objective:\n{envelope.objective}\n"
        f"Workspace: {envelope.workspace_reference}\n"
        f"Specification: {envelope.specification_reference}\n"
        f"Authorized capabilities: {capabilities}\n"
        f"Approval requirements: {approvals}\n"
        f"Execution: {envelope.execution_id}\n"
        f"Attempt: {envelope.attempt}\n"
        f"Correlation: {envelope.correlation_id}"
    )


def _dispatch_idempotency_key(envelope: DispatchEnvelope) -> str:
    return f"specductor-{envelope.execution_id}-{envelope.attempt}"


def _safe_runtime_reference(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HermesApiError("runtime reference", code="invalid_runtime_reference")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", value):
        raise HermesApiError("runtime reference", code="invalid_runtime_reference")
    return value


def _json_object(response: httpx.Response, operation: str) -> Mapping[str, object]:
    try:
        payload = response.json()
    except ValueError as error:
        raise HermesApiError(
            operation,
            status_code=response.status_code,
            code="invalid_json",
            message="runtime returned a non-JSON response",
        ) from error
    if not isinstance(payload, Mapping):
        raise HermesApiError(
            operation,
            status_code=response.status_code,
            code="invalid_json",
            message="runtime returned a non-object response",
        )
    return payload


def _raise_for_response(response: httpx.Response, operation: str) -> None:
    if response.is_success:
        return
    message = _error_message(response)
    raise HermesApiError(
        operation,
        status_code=response.status_code,
        code=_error_code(response),
        message=message,
        retryable=response.status_code == 429 or response.status_code >= 500,
    )


def _error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return ""
    if isinstance(payload, Mapping):
        error = payload.get("error")
        if isinstance(error, Mapping):
            message = error.get("message")
            if isinstance(message, str):
                return message
        for key in ("message", "detail"):
            value = payload.get(key)
            if isinstance(value, str):
                return value
    return ""


def _error_code(response: httpx.Response) -> str | None:
    try:
        payload = response.json()
    except ValueError:
        return None
    if isinstance(payload, Mapping):
        error = payload.get("error")
        if isinstance(error, Mapping):
            code = error.get("code")
            if isinstance(code, str):
                return code
        code = payload.get("code")
        if isinstance(code, str):
            return code
    return None


def _iter_sse(lines: Iterator[str]) -> Iterator[Mapping[str, object]]:
    event_id: str | None = None
    event_name: str | None = None
    data: list[str] = []
    for line in lines:
        if line == "":
            if data:
                raw = "\n".join(data)
                try:
                    parsed: object = json.loads(raw)
                except ValueError:
                    parsed = raw
                yield {
                    "id": event_id,
                    "event": _sse_event_name(event_name, parsed),
                    "data": parsed,
                }
            event_id = None
            event_name = None
            data = []
            continue
        if line.startswith(":"):
            continue
        field, _, value = line.partition(":")
        value = value[1:] if value.startswith(" ") else value
        if field == "id":
            event_id = value
        elif field == "event":
            event_name = value
        elif field == "data":
            data.append(value)
    if data:
        raw = "\n".join(data)
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = raw
        yield {"id": event_id, "event": _sse_event_name(event_name, parsed), "data": parsed}


def _sse_event_name(event_name: str | None, data: object) -> str | None:
    if event_name:
        return event_name
    if isinstance(data, Mapping):
        value = data.get("event")
        if isinstance(value, str) and value.strip():
            return value
    return None


def _map_hermes_event(name: str) -> PlatformEventType | None:
    mapped = {
        "run.completed": PlatformEventType.COMPLETED,
        "run.failed": PlatformEventType.FAILED,
        "run.cancelled": PlatformEventType.CANCELLED,
        "run.interrupted": PlatformEventType.INTERRUPTED,
    }
    return mapped.get(name) or map_runtime_event(name)
