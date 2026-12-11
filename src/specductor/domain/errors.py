"""Domain rule violations."""


class DomainError(Exception):
    """Base class for domain rule violations."""


class InvalidProjectSlugError(DomainError):
    """Raised when a project slug does not match the allowed format."""

    def __init__(self, slug: str) -> None:
        super().__init__(f"Invalid project slug: {slug!r}")
        self.slug = slug


class DuplicateProjectSlugError(DomainError):
    """Raised when a project slug (current or alias) is already taken."""

    def __init__(self, slug: str) -> None:
        super().__init__(f"Project slug is already taken: {slug!r}")
        self.slug = slug


class DuplicateRepositoryAssociationError(DomainError):
    """Raised when a repository is already actively associated with a project."""

    def __init__(self, provider: str, external_id: str) -> None:
        super().__init__(f"Repository is already actively associated: {provider}:{external_id}")
        self.provider = provider
        self.external_id = external_id


class InvalidProjectError(DomainError):
    """Raised when a project violates an aggregate invariant."""


class ProjectNotFoundError(DomainError):
    """Raised when a requested project does not exist."""

    def __init__(self, project_id: object) -> None:
        super().__init__(f"Project not found: {project_id!r}")
        self.project_id = project_id


class InvalidRepositoryError(DomainError):
    """Raised when a repository violates an entity invariant."""


class DuplicateRepositoryIdentityError(DomainError):
    """Raised when a canonical repository identity already exists."""

    def __init__(self, provider: str, external_id: str) -> None:
        super().__init__(f"Repository identity already exists: {provider}:{external_id}")
        self.provider = provider
        self.external_id = external_id


class InvalidAssociationError(DomainError):
    """Raised when a project-repository association violates an invariant."""


class AssociationConflictError(DomainError):
    """Raised when an association write loses a database uniqueness race."""

    def __init__(self, constraint: object) -> None:
        super().__init__(
            f"Association conflicts with an active-association constraint: {constraint!r}"
        )
        self.constraint = constraint


class ClosedAssociationImmutableError(DomainError):
    """Raised when a closed association is mutated in place."""

    def __init__(self) -> None:
        super().__init__("A closed project-repository association is immutable")


class AssociationNotFoundError(DomainError):
    """Raised when a requested association does not exist."""

    def __init__(self, association_id: object) -> None:
        super().__init__(f"Project-repository association not found: {association_id!r}")
        self.association_id = association_id


class InvalidLifecycleTransitionError(DomainError):
    """Raised when a project lifecycle transition is not allowed."""

    def __init__(self, from_state: object, to_state: object) -> None:
        super().__init__(f"Invalid project lifecycle transition: {from_state!r} -> {to_state!r}")
        self.from_state = from_state
        self.to_state = to_state


class ProjectRemovedError(DomainError):
    """Raised when a removed (terminal) project is mutated."""

    def __init__(self, project_id: object) -> None:
        super().__init__(f"Project is removed and terminal: {project_id!r}")
        self.project_id = project_id


class ArchivedProjectReadOnlyError(DomainError):
    """Raised when content or configuration of an archived project is mutated."""

    def __init__(self, project_id: object) -> None:
        super().__init__(f"Project is archived and read-only: {project_id!r}")
        self.project_id = project_id


class PrivilegedProjectLookupDeniedError(DomainError):
    """Raised when a privileged project lookup lacks a trusted authorization decision."""

    def __init__(self, actor_id: object) -> None:
        super().__init__(f"Privileged project lookup denied for actor: {actor_id!r}")
        self.actor_id = actor_id


class ProjectHasActiveExecutionsError(DomainError):
    """Raised when an operation is blocked by active project executions."""

    def __init__(self, project_id: object) -> None:
        super().__init__(f"Project has active executions: {project_id!r}")
        self.project_id = project_id


class RepositoryHasActiveExecutionsError(DomainError):
    """Raised when de-association is blocked by active repository executions."""

    def __init__(self, repository_id: object) -> None:
        super().__init__(f"Repository has active executions: {repository_id!r}")
        self.repository_id = repository_id


class MissingRequiredProfileSelectionError(DomainError):
    """Raised when a required configuration profile selection is missing."""

    def __init__(self, missing: object) -> None:
        super().__init__(f"Missing required configuration profile selection(s): {missing!r}")
        self.missing = missing


class NoPrimaryRepositoryError(DomainError):
    """Raised when an operation requires a primary repository but none exists."""

    def __init__(self, project_id: object) -> None:
        super().__init__(f"Project has no primary repository association: {project_id!r}")
        self.project_id = project_id


class InvalidActorContextError(DomainError):
    """Raised when an actor context is missing, incomplete, or invalid."""


class InvalidExecutionError(DomainError):
    """Raised when an execution record violates an invariant."""


class InvalidEvidenceError(DomainError):
    """Raised when execution evidence is missing, malformed, or uncorrelated."""


class ApprovalRequiredError(DomainError):
    """Raised when a governed operation lacks a required granted approval."""

    def __init__(self, execution_id: object, operations: object) -> None:
        super().__init__(
            f"Execution {execution_id!r} requires granted approvals for: {operations!r}"
        )
        self.execution_id = execution_id
        self.operations = operations


class ApprovalTargetNotEligibleError(DomainError):
    """Raised when an approval decision targets a terminal or ineligible execution."""

    def __init__(self, approval_id: object, execution_id: object) -> None:
        super().__init__(
            f"Approval {approval_id!r} cannot be decided for ineligible execution {execution_id!r}"
        )
        self.approval_id = approval_id
        self.execution_id = execution_id


class InvalidExecutionTransitionError(DomainError):
    """Raised when an execution lifecycle transition is not allowed."""

    def __init__(self, from_state: object, to_state: object) -> None:
        super().__init__(f"Invalid execution transition: {from_state!r} -> {to_state!r}")
        self.from_state = from_state
        self.to_state = to_state


class ExecutionNotFoundError(DomainError):
    """Raised when a requested execution does not exist."""

    def __init__(self, execution_id: object) -> None:
        super().__init__(f"Execution not found: {execution_id!r}")
        self.execution_id = execution_id


class ExecutionConcurrencyConflictError(DomainError):
    """Raised when an execution update is based on a stale version."""

    def __init__(self, execution_id: object, expected_version: int) -> None:
        super().__init__(
            f"Execution concurrency conflict for {execution_id!r} at version {expected_version}"
        )
        self.execution_id = execution_id
        self.expected_version = expected_version


class ApprovalConcurrencyConflictError(DomainError):
    """Raised when an approval decision is based on a stale version."""

    def __init__(self, approval_id: object, expected_version: int) -> None:
        super().__init__(
            f"Approval concurrency conflict for {approval_id!r} at version {expected_version}"
        )
        self.approval_id = approval_id
        self.expected_version = expected_version


class MissingExecutionEventSequenceError(DomainError):
    """Raised when a state-changing runtime event lacks ordering."""

    def __init__(self, event_name: str) -> None:
        super().__init__(f"State-changing execution event requires a sequence: {event_name!r}")
        self.event_name = event_name


class UnsupportedRuntimeCapabilityError(DomainError):
    """Raised when a runtime capability is not homologated for the pinned version."""

    def __init__(self, runtime: str, runtime_version: str, capability: str) -> None:
        super().__init__(
            f"Runtime capability is not homologated: "
            f"runtime={runtime!r}, version={runtime_version!r}, capability={capability!r}"
        )
        self.runtime = runtime
        self.runtime_version = runtime_version
        self.capability = capability

    @property
    def diagnostic_context(self) -> dict[str, str]:
        """Return non-secret context suitable for logs and audit metadata."""
        return {
            "runtime": self.runtime,
            "runtime_version": self.runtime_version,
            "capability": self.capability,
        }


class ExecutionNotEligibleError(DomainError):
    """Raised when project state does not permit a new execution."""

    def __init__(self, project_id: object, reason: str) -> None:
        super().__init__(f"Project {project_id!r} is not eligible for execution: {reason}")
        self.project_id = project_id
        self.reason = reason


class CapabilityDeniedError(DomainError):
    """Raised when a requested capability exceeds the authorized policy."""

    def __init__(self, capabilities: object) -> None:
        super().__init__(f"Requested capabilities are not authorized: {capabilities!r}")
        self.capabilities = capabilities


class ExecutionAuthorizationDeniedError(DomainError):
    """Raised when an execution operation lacks a trusted covering decision."""

    def __init__(self, actor_id: object, operation: object, target: object) -> None:
        super().__init__(
            f"Execution operation denied for actor {actor_id!r}: "
            f"operation={operation!r}, target={target!r}"
        )
        self.actor_id = actor_id
        self.operation = operation
        self.target = target


class PolicyAdministrationDeniedError(DomainError):
    """Raised when an actor lacks authorization to administer trusted policy."""

    def __init__(self, actor_id: object) -> None:
        super().__init__(f"Policy administration denied for actor: {actor_id!r}")
        self.actor_id = actor_id


class InvalidExecutionIdentityError(DomainError):
    """Raised when a report does not match the bound execution identity."""


class ApprovalNotFoundError(DomainError):
    """Raised when a requested approval does not exist."""

    def __init__(self, approval_id: object) -> None:
        super().__init__(f"Approval request not found: {approval_id!r}")
        self.approval_id = approval_id


class ApprovalAlreadyResolvedError(DomainError):
    """Raised when a decided approval is decided again."""

    def __init__(self, approval_id: object) -> None:
        super().__init__(f"Approval request is already resolved: {approval_id!r}")
        self.approval_id = approval_id


class SelfApprovalError(DomainError):
    """Raised when a runtime attempts to approve its own request."""

    def __init__(self, actor_id: object) -> None:
        super().__init__(f"Self-approval is not permitted for actor: {actor_id!r}")
        self.actor_id = actor_id


class InvalidEnvelopeError(DomainError):
    """Raised when a platform message envelope is missing required structure."""


class InvalidAuditEventError(DomainError):
    """Raised when an audit event is missing required fields or is malformed."""


class DuplicateAuditEventError(DomainError):
    """Raised when an audit operation key is already recorded."""


class AuditWriteError(DomainError):
    """Raised when a required audit record cannot be durably written."""

    def __init__(self, event: object, cause: BaseException) -> None:
        super().__init__(f"Audit record could not be written: {cause}")
        self.event = event
        self.cause = cause


class AuditAccessDeniedError(DomainError):
    """Raised when an actor is not authorized to query the audit trail."""

    def __init__(self, actor_id: object) -> None:
        super().__init__(f"Audit access denied for actor: {actor_id!r}")
        self.actor_id = actor_id


class ProfileError(DomainError):
    """Base class for configuration profile rule violations."""


class UnknownProfileTypeError(ProfileError):
    """Raised when a profile declares a type outside the supported categories."""

    def __init__(self, value: object) -> None:
        super().__init__(f"Unknown configuration profile type: {value!r}")
        self.value = value


class InvalidProfileDefinitionError(ProfileError):
    """Raised when a profile definition violates its category schema."""

    def __init__(self, field_errors: dict[str, str]) -> None:
        details = "; ".join(f"{name}: {reason}" for name, reason in field_errors.items())
        super().__init__(f"Invalid configuration profile definition: {details}")
        self.field_errors = dict(field_errors)


class InvalidProfileError(ProfileError):
    """Raised when a profile identity, version, or metadata is invalid."""


class InvalidProfileSelectionError(ProfileError):
    """Raised when a pinned profile selection is missing or malformed."""


class ProfileVersionAlreadyPublishedError(ProfileError):
    """Raised when a profile version already exists and cannot be edited."""

    def __init__(self, profile_type: object, profile_id: str, version: int) -> None:
        super().__init__(
            "Configuration profile version is already published and immutable: "
            f"{profile_type!r}/{profile_id}/{version}"
        )
        self.profile_type = profile_type
        self.profile_id = profile_id
        self.version = version


class ProfileNotFoundError(ProfileError):
    """Raised when a referenced profile version is missing or unknown."""

    def __init__(self, profile_type: object, profile_id: str, version: int) -> None:
        super().__init__(
            f"Configuration profile version not found: {profile_type!r}/{profile_id}/{version}"
        )
        self.profile_type = profile_type
        self.profile_id = profile_id
        self.version = version


class ProfileIncompatibleError(ProfileError):
    """Raised when a profile's declared compatibility is not satisfied."""

    def __init__(self, profile_type: object, profile_id: str, version: int) -> None:
        super().__init__(
            "Configuration profile is incompatible with the requesting context: "
            f"{profile_type!r}/{profile_id}/{version}"
        )


class ProfileDeprecatedError(ProfileError):
    """Raised when a deprecated profile version is blocked for a new selection."""

    def __init__(self, profile_type: object, profile_id: str, version: int) -> None:
        super().__init__(
            "Configuration profile version is deprecated and not available for "
            f"new selections: {profile_type!r}/{profile_id}/{version}"
        )
