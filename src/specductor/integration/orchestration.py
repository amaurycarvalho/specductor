"""Platform-owned orchestration interface and first runtime adapter candidate.

The adapter belongs to the integration layer and isolates runtime-specific
protocol details. It does not depend on a broker and never owns execution state.
Runtime capabilities are enabled only when the homologation record marks them
verified for the pinned version. The pre-homologation adapter is
translation-only and fails closed for unsupported runtime operations.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import NoReturn, Protocol
from uuid import UUID

from specductor.domain.errors import UnsupportedRuntimeCapabilityError
from specductor.domain.execution import (
    DispatchEnvelope,
    PlatformEventType,
    map_runtime_event,
)

PINNED_HERMES_VERSION = "unverified-candidate"

DISPATCH_CAPABILITY = "dispatch"
COMPATIBILITY_CAPABILITY = "protocol.compatibility"
CANCELLATION_CAPABILITY = "cancellation"
APPROVAL_CAPABILITY = "approvals"
EVENT_DELIVERY_CAPABILITY = "event.delivery"
RECOVERY_CAPABILITY = "recovery"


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
    runtime="hermes-agent",
    version=PINNED_HERMES_VERSION,
    capabilities=(
        HomologationCapability(
            DISPATCH_CAPABILITY,
            False,
            "Runtime dispatch has not been verified against a running runtime.",
        ),
        HomologationCapability(
            COMPATIBILITY_CAPABILITY,
            False,
            "No pinned Hermes runtime is available in this environment.",
        ),
        HomologationCapability(
            "authentication",
            False,
            "Authentication behavior has not been verified against a running runtime.",
        ),
        HomologationCapability(
            "session.behavior",
            False,
            "Session creation and resumption have not been verified.",
        ),
        HomologationCapability(
            CANCELLATION_CAPABILITY,
            False,
            "Cancellation behavior has not been verified.",
        ),
        HomologationCapability(
            APPROVAL_CAPABILITY,
            False,
            "Approval exchange has not been verified.",
        ),
        HomologationCapability(
            EVENT_DELIVERY_CAPABILITY,
            False,
            "Event delivery semantics have not been verified.",
        ),
        HomologationCapability(
            RECOVERY_CAPABILITY,
            False,
            "Runtime recovery has not been verified.",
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
