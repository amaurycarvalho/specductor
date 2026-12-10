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


class InvalidActorContextError(DomainError):
    """Raised when an actor context is missing, incomplete, or invalid."""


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
