"""Platform-owned orchestration interface and first runtime adapter candidate.

The adapter belongs to the integration layer and isolates runtime-specific
protocol details. It does not depend on a broker and never owns execution state.
The Hermes protocol is not assumed unless a capability is recorded as verified by
homologation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

from specductor.domain.execution import (
    DispatchEnvelope,
    PlatformEventType,
    map_runtime_event,
)
from specductor.domain.ids import new_uuid7

PINNED_HERMES_VERSION = "unverified-candidate"


@dataclass(frozen=True, slots=True)
class HomologationCapability:
    """One runtime capability and whether it is verified for the pinned version."""

    name: str
    verified: bool
    evidence: str = ""


@dataclass(frozen=True, slots=True)
class HomologationEvidence:
    """The recorded protocol homologation result for a runtime version."""

    runtime: str
    version: str
    capabilities: tuple[HomologationCapability, ...] = ()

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
            "protocol.compatibility",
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
            "cancellation",
            False,
            "Cancellation behavior has not been verified.",
        ),
        HomologationCapability("approvals", False, "Approval exchange has not been verified."),
        HomologationCapability(
            "event.delivery",
            False,
            "Event delivery semantics have not been verified.",
        ),
        HomologationCapability("recovery", False, "Runtime recovery has not been verified."),
    ),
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
class DispatchResult:
    """The adapter's acknowledgement of an accepted dispatch."""

    runtime_reference: str
    accepted: bool = True


class OrchestrationPort(Protocol):
    """Platform-owned interface implemented by each orchestration runtime adapter."""

    def dispatch(self, envelope: DispatchEnvelope) -> DispatchResult:
        """Translate and dispatch an authorized execution contract."""

    def cancel(self, execution_id: UUID, attempt: int) -> None:
        """Request runtime cancellation without owning the persisted outcome."""

    def translate_event(self, event: RuntimeEvent) -> PlatformEventType | None:
        """Map a runtime event to a platform event, or None when unmapped."""


class HermesCandidateAdapter:
    """A first adapter candidate for Hermes that performs protocol translation only.

    No unverified Hermes capability is used. The adapter does not connect to
    RabbitMQ and does not persist or decide execution state.
    """

    def __init__(self, runtime_version: str = PINNED_HERMES_VERSION) -> None:
        self.runtime_version = runtime_version
        self._dispatched: dict[UUID, str] = {}

    def dispatch(self, envelope: DispatchEnvelope) -> DispatchResult:
        """Translate the platform dispatch into a runtime-neutral reference."""
        reference = f"hermes://{self.runtime_version}/{envelope.execution_id}/{envelope.attempt}"
        self._dispatched[envelope.execution_id] = reference
        return DispatchResult(runtime_reference=reference)

    def cancel(self, execution_id: UUID, attempt: int) -> None:
        """Record a runtime cancellation request without claiming an outcome."""
        self._dispatched.pop(execution_id, None)

    def translate_event(self, event: RuntimeEvent) -> PlatformEventType | None:
        """Map a runtime event by name; unknown events remain diagnostic."""
        return map_runtime_event(event.name)


class RecordingOrchestrationAdapter:
    """A deterministic adapter double used to prove adapter replacement."""

    def __init__(self) -> None:
        self.dispatched: list[DispatchEnvelope] = []
        self.cancelled: list[tuple[UUID, int]] = []
        self.events: list[RuntimeEvent] = []
        self.reference_prefix = "recording"

    def dispatch(self, envelope: DispatchEnvelope) -> DispatchResult:
        self.dispatched.append(envelope)
        return DispatchResult(runtime_reference=f"{self.reference_prefix}://{new_uuid7()}")

    def cancel(self, execution_id: UUID, attempt: int) -> None:
        self.cancelled.append((execution_id, attempt))

    def translate_event(self, event: RuntimeEvent) -> PlatformEventType | None:
        self.events.append(event)
        return map_runtime_event(event.name)
