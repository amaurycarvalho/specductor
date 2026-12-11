"""Persistence and integration ports used by application services."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from specductor.domain.actor import ActorContext
from specductor.domain.audit import AuditEvent, AuditIncident, AuditQuery
from specductor.domain.authorization import (
    ExecutionAuthorizationDecision,
    PrivilegedAuthorizationDecision,
)
from specductor.domain.configuration_profile import (
    AvailabilityStatus,
    ConfigurationProfile,
    ProfileType,
)
from specductor.domain.execution import (
    ApprovalRequest,
    Execution,
    ExecutionEvent,
    ExecutionSession,
    ExecutionState,
)
from specductor.domain.messaging import InboxRecord, OperationEnvelope, OutboxRecord
from specductor.domain.project import (
    Project,
    ProjectExecutionEligibility,
    ProjectLifecycle,
    ProjectRepositoryAssociation,
    ProjectSlug,
    Repository,
)


class ProjectStore(Protocol):
    """Persistence port for projects, repositories, and associations."""

    def commit(self) -> None:
        """Commit the current unit of work."""

    def rollback(self) -> None:
        """Roll back the current unit of work."""

    def slug_exists(self, slug: ProjectSlug) -> bool:
        """Return whether the slug is already a current slug, alias, or retired slug."""

    def add_project(self, project: Project) -> None:
        """Persist a new project and its profile selections."""

    def save_project(self, project: Project) -> None:
        """Persist changes to an existing project."""

    def get_project(self, project_id: UUID) -> Project | None:
        """Load a project aggregate, or return None when it does not exist."""

    def get_project_by_slug(self, slug: ProjectSlug) -> Project | None:
        """Load a project by current slug or retained alias, if it exists."""

    def list_projects(self, states: Collection[ProjectLifecycle]) -> Sequence[Project]:
        """Return projects in the given lifecycle states."""

    def add_repository(self, repository: Repository) -> None:
        """Persist a new canonical repository identity."""

    def save_repository(self, repository: Repository) -> None:
        """Persist changes to a repository identity."""

    def repository_by_identity(self, provider: str, external_id: str) -> Repository | None:
        """Return the canonical repository for a provider identity."""

    def get_repository(self, repository_id: UUID) -> Repository | None:
        """Return a repository identity by id."""

    def add_association(self, association: ProjectRepositoryAssociation) -> None:
        """Persist a new project-repository association."""

    def save_association(self, association: ProjectRepositoryAssociation) -> None:
        """Persist changes to an association."""

    def get_association(self, association_id: UUID) -> ProjectRepositoryAssociation | None:
        """Return an association by id."""

    def associations_for_project(self, project_id: UUID) -> Sequence[ProjectRepositoryAssociation]:
        """Return every association (active and closed) for a project."""

    def active_association_for_repository(
        self, repository_id: UUID
    ) -> ProjectRepositoryAssociation | None:
        """Return the active association for a repository, if any."""


class ExecutionStatePort(Protocol):
    """Read-only view of execution state owned by the orchestration capability."""

    def project_has_active_executions(self, project_id: UUID) -> bool:
        """Return whether a project has active executions."""

    def repository_has_active_executions(self, repository_id: UUID) -> bool:
        """Return whether a repository has active executions."""


class ProjectCleanupPort(Protocol):
    """Cleanup boundary for de-association and removal side effects."""

    def revoke_repository_credentials(self, project_id: UUID, repository_id: UUID) -> None:
        """Revoke credentials scoped to a project-repository association."""

    def clean_repository_temporary_data(self, repository_id: UUID) -> None:
        """Clean temporary execution data for a repository."""

    def revoke_project_credentials(self, project_id: UUID) -> None:
        """Revoke credentials scoped to a project."""

    def clean_project_temporary_data(self, project_id: UUID) -> None:
        """Clean temporary execution data for a project."""


class AuditStore(Protocol):
    """Append-only persistence port for audit records."""

    def append(self, event: AuditEvent) -> None:
        """Append a new audit record without mutating existing records."""

    def find_operation(self, event: AuditEvent) -> AuditEvent | None:
        """Return the existing record for an operation key, if recorded."""

    def get(self, event_id: UUID) -> AuditEvent | None:
        """Return an audit record by event identifier."""

    def query(self, query: AuditQuery) -> Sequence[AuditEvent]:
        """Return the audit records permitted by the supplied filters."""

    def dispose_expired(self, before: datetime) -> int:
        """Apply an explicit retention disposition and return the removed count."""


class IncidentRecorder(Protocol):
    """Port for recording failures to persist required audit evidence."""

    def record(self, incident: AuditIncident) -> None:
        """Durably record an audit-write incident."""


class AuditAccessPolicy(Protocol):
    """Authorization policy for reading the audit trail."""

    def is_authorized(self, actor: ActorContext) -> bool:
        """Return whether the actor may read audit records."""


class PrivilegedLookupAuthorizer(Protocol):
    """Trusted authorization boundary for privileged project lookup.

    Owned by the ``platform-security-governance`` capability. The returned
    decision is the only accepted proof of privilege.
    """

    def authorize(
        self, actor: ActorContext, operation: str, scope: str
    ) -> PrivilegedAuthorizationDecision | None:
        """Return a trusted decision for the actor, or None when it is not authorized."""


class ExecutionAuthorizer(Protocol):
    """Trusted authorization boundary for governed execution operations.

    Owned by the ``platform-security-governance`` capability. The returned
    decision is the only accepted proof of project-scoped execution authority.
    """

    def authorize(
        self,
        *,
        actor: ActorContext,
        project_id: UUID,
        operation: str,
        target: str,
        requested_capabilities: frozenset[str] = frozenset(),
        correlation_id: UUID | None = None,
        now: datetime | None = None,
    ) -> ExecutionAuthorizationDecision | None:
        """Return a trusted decision, or None when no decision can be produced."""


class ExecutionPolicyStore(Protocol):
    """Persistence port for authoritative execution authorization policy."""

    def commit(self) -> None:
        """Commit the current unit of work."""

    def rollback(self) -> None:
        """Roll back the current unit of work."""

    def actor_has_permission(self, actor_id: str, project_id: UUID, operation: str) -> bool:
        """Return whether the actor has the persisted project operation permission."""

    def authorized_capabilities(self, project_id: UUID, operation: str) -> frozenset[str]:
        """Return the persisted capability policy for an operation."""

    def grant_actor_permission(self, actor_id: str, project_id: UUID, operation: str) -> None:
        """Persist an actor's project-scoped operation permission."""

    def revoke_actor_permission(self, actor_id: str, project_id: UUID, operation: str) -> None:
        """Remove an actor's project-scoped operation permission."""

    def replace_capability_policy(
        self, project_id: UUID, operation: str, capabilities: frozenset[str]
    ) -> None:
        """Replace the capability policy for a project operation."""

    def list_actor_permissions(
        self, project_id: UUID
    ) -> Sequence[tuple[str, str]]:
        """Return actor and operation pairs granted for a project."""

    def list_capability_policy(
        self, project_id: UUID, operation: str
    ) -> Sequence[str]:
        """Return the capabilities granted for a project operation."""


class PolicyAdministrationAuthorizer(Protocol):
    """Trusted boundary for policy administration and bootstrap operations."""

    def authorize(self, actor: ActorContext, operation: str, project_id: UUID) -> bool:
        """Return whether the actor may administer policy for the project."""


class ProjectEligibilityPort(Protocol):
    """Read-only project state used to authorize a new execution."""

    def execution_eligibility(self, project_id: UUID) -> ProjectExecutionEligibility:
        """Return current lifecycle and primary-association eligibility."""


class ExecutionStore(Protocol):
    """Persistence port for execution requests, sessions, and event history."""

    def commit(self) -> None:
        """Commit the current unit of work."""

    def rollback(self) -> None:
        """Roll back the current unit of work."""

    def add_execution(self, execution: Execution) -> None:
        """Persist a new execution request."""

    def save_execution(self, execution: Execution) -> None:
        """Persist changes to an execution."""

    def get_execution(self, execution_id: UUID) -> Execution | None:
        """Return an execution by canonical identity."""

    def list_executions(self, states: Collection[ExecutionState]) -> Sequence[Execution]:
        """Return executions in the supplied states."""

    def add_session(self, session: ExecutionSession) -> None:
        """Persist a new execution session."""

    def save_session(self, session: ExecutionSession) -> None:
        """Persist changes to an execution session."""

    def sessions_for_execution(self, execution_id: UUID) -> Sequence[ExecutionSession]:
        """Return sessions associated with an execution."""

    def add_event(self, event: ExecutionEvent) -> None:
        """Persist an execution event or diagnostic record."""

    def events_for_execution(self, execution_id: UUID) -> Sequence[ExecutionEvent]:
        """Return persisted events for an execution."""


class ApprovalStore(Protocol):
    """Persistence port for governance approval requests."""

    def commit(self) -> None:
        """Commit the current unit of work."""

    def rollback(self) -> None:
        """Roll back the current unit of work."""

    def add(self, approval: ApprovalRequest) -> None:
        """Persist a new approval request."""

    def save(self, approval: ApprovalRequest) -> None:
        """Persist changes to an approval request."""

    def get(self, approval_id: UUID) -> ApprovalRequest | None:
        """Return an approval request by identity."""

    def list_for_execution(self, execution_id: UUID) -> Sequence[ApprovalRequest]:
        """Return approval requests bound to an execution."""


@dataclass(frozen=True, slots=True)
class BrokerDelivery:
    """A broker delivery handed to an idempotent consumer."""

    message: OperationEnvelope
    token: str
    attempts: int = 1


class MessageBroker(Protocol):
    """Platform-owned broker abstraction used by application services."""

    def publish(self, message: OperationEnvelope) -> None:
        """Publish a message and return after broker confirmation."""

    def consume(self, queue: str, limit: int = 1) -> Sequence[BrokerDelivery]:
        """Return pending deliveries from a durable queue."""

    def acknowledge(self, delivery: BrokerDelivery) -> None:
        """Acknowledge a successfully processed delivery."""

    def reject(self, delivery: BrokerDelivery, *, requeue: bool) -> None:
        """Reject a delivery, optionally making it eligible for redelivery."""

    def is_available(self) -> bool:
        """Return whether the broker is currently reachable."""

    def close(self) -> None:
        """Release broker resources."""


class OutboxStore(Protocol):
    """Persistence port for Transactional Outbox records."""

    def commit(self) -> None:
        """Commit the current unit of work."""

    def rollback(self) -> None:
        """Roll back the current unit of work."""

    def add(self, record: OutboxRecord) -> None:
        """Persist a publication obligation in the current transaction."""

    def save(self, record: OutboxRecord) -> None:
        """Persist changes to an Outbox record."""

    def get(self, message_id: UUID) -> OutboxRecord | None:
        """Return an Outbox record by message identity."""

    def pending(self, now: datetime, limit: int = 100) -> Sequence[OutboxRecord]:
        """Return pending or failed records eligible for another attempt."""

    def list_all(self) -> Sequence[OutboxRecord]:
        """Return every Outbox record for operational visibility."""

    def cleanup_published(self, before: datetime) -> int:
        """Remove published records older than the supplied instant."""


class InboxStore(Protocol):
    """Persistence port for the Transactional Inbox."""

    def commit(self) -> None:
        """Commit the current unit of work."""

    def rollback(self) -> None:
        """Roll back the current unit of work."""

    def contains(self, message_id: UUID, consumer: str) -> bool:
        """Return whether a consumer already processed a message."""

    def record(self, record: InboxRecord) -> bool:
        """Record a message atomically, returning False when it was already present."""

    def count(self) -> int:
        """Return the number of recorded Inbox messages."""

    def cleanup_processed(self, before: datetime) -> int:
        """Remove processed Inbox records older than the supplied instant."""


class ProfileStore(Protocol):
    """Persistence port for immutable configuration profile versions."""

    def add(self, profile: ConfigurationProfile) -> None:
        """Publish a new immutable profile version."""

    def get(
        self, profile_type: ProfileType, profile_id: str, version: int
    ) -> ConfigurationProfile | None:
        """Return the exact profile version, or None when it does not exist."""

    def list(self, profile_type: ProfileType | None = None) -> Sequence[ConfigurationProfile]:
        """Return published profile versions, optionally filtered by type."""

    def set_availability(
        self,
        profile_type: ProfileType,
        profile_id: str,
        version: int,
        availability: AvailabilityStatus,
        deprecated_at: datetime | None,
    ) -> None:
        """Update only the availability metadata of a published profile version."""
