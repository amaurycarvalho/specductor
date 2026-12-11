"""Audit trail application services.

The audit store participates in the caller's PostgreSQL transaction. A caller
that changes business state and must audit it commits both together and does not
report success before the required audit record is durably committed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from uuid import UUID

from specductor.application.ports import AuditAccessPolicy, AuditStore, IncidentRecorder
from specductor.domain.actor import ActorContext, ActorType
from specductor.domain.audit import (
    ACCOUNTABILITY_ACTION,
    AUDIT_QUERY_ACTION,
    AuditEvent,
    AuditIncident,
    AuditOutcome,
    AuditPhase,
    AuditQuery,
)
from specductor.domain.errors import (
    AuditAccessDeniedError,
    AuditWriteError,
    DuplicateAuditEventError,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.redaction import redact_metadata

AUDIT_SYSTEM_ACTOR = ActorContext(
    actor_id="audit-trail",
    actor_type=ActorType.SYSTEM,
    actor_source="control-plane",
    authorization_context="system:audit-trail",
)


class AuditService:
    """Append audit records idempotently and surface write failures as incidents."""

    def __init__(self, store: AuditStore, incidents: IncidentRecorder | None = None) -> None:
        self._store = store
        self._incidents = incidents

    def record(self, event: AuditEvent) -> AuditEvent:
        """Append an audit event unless its operation key is already recorded."""
        existing = self._store.find_operation(event)
        if existing is not None:
            return existing
        try:
            self._store.append(event)
        except DuplicateAuditEventError:
            existing = self._store.find_operation(event)
            if existing is not None:
                return existing
            raise
        except Exception as error:
            self._record_incident(event, error)
            raise AuditWriteError(event, error) from error
        return event

    def record_acceptance(self, event: AuditEvent) -> AuditEvent:
        """Record the acceptance phase of a long-running operation."""
        return self._record_phase(event, AuditPhase.ACCEPTANCE)

    def record_transition(self, event: AuditEvent) -> AuditEvent:
        """Record a lifecycle transition of a long-running operation."""
        return self._record_phase(event, AuditPhase.TRANSITION)

    def record_outcome(self, event: AuditEvent) -> AuditEvent:
        """Record the final outcome of a long-running operation."""
        return self._record_phase(event, AuditPhase.OUTCOME)

    def record_accountability_failure(
        self,
        *,
        entity_type: str,
        entity_id: str,
        attempted_action: str,
        correlation_id: UUID,
        metadata: Mapping[str, object] | None = None,
    ) -> AuditEvent:
        """Record a missing-actor accountability failure without an anonymous origin."""
        event = AuditEvent(
            entity_type=entity_type,
            entity_id=entity_id,
            action=ACCOUNTABILITY_ACTION,
            actor=AUDIT_SYSTEM_ACTOR,
            correlation_id=correlation_id,
            outcome=AuditOutcome.FAILURE,
            failure_context=(f"missing or invalid actor context for action {attempted_action!r}"),
            metadata={**dict(metadata or {}), "attempted_action": attempted_action},
        )
        return self.record(event)

    def _record_phase(self, event: AuditEvent, phase: AuditPhase) -> AuditEvent:
        return self.record(replace(event, phase=phase, event_id=new_uuid7()))

    def _record_incident(self, event: AuditEvent, error: BaseException) -> None:
        if self._incidents is None:
            return
        try:
            self._incidents.record(AuditIncident(event=event, reason=str(error)))
        except Exception:
            return


class AuditQueryService:
    """Apply audit authorization policy before returning records."""

    def __init__(
        self,
        store: AuditStore,
        audit: AuditService,
        policy: AuditAccessPolicy,
    ) -> None:
        self._store = store
        self._audit = audit
        self._policy = policy

    def query(self, actor: ActorContext, query: AuditQuery) -> Sequence[AuditEvent]:
        """Return the audit records the actor is authorized to read."""
        if not isinstance(actor, ActorContext):
            self._audit.record_accountability_failure(
                entity_type="audit",
                entity_id="audit_records",
                attempted_action=AUDIT_QUERY_ACTION,
                correlation_id=new_uuid7(),
            )
            raise AuditAccessDeniedError(actor)

        if not self._policy.is_authorized(actor):
            denial = AuditEvent(
                entity_type="audit",
                entity_id="audit_records",
                action=AUDIT_QUERY_ACTION,
                actor=actor,
                correlation_id=new_uuid7(),
                outcome=AuditOutcome.DENIED,
                metadata={"filters": _describe_query(query)},
            )
            self._audit.record(denial)
            raise AuditAccessDeniedError(actor.actor_id)

        return self._store.query(query)


def _describe_query(query: AuditQuery) -> dict[str, object]:
    described: dict[str, object] = {}
    if query.entity_type is not None:
        described["entity_type"] = query.entity_type
    if query.entity_id is not None:
        described["entity_id"] = query.entity_id
    if query.action is not None:
        described["action"] = query.action
    if query.outcome is not None:
        described["outcome"] = query.outcome.value
    if query.correlation_id is not None:
        described["correlation_id"] = str(query.correlation_id)
    return redact_metadata(described)
