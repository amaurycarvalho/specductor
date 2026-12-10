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
            "Configuration profile version not found: "
            f"{profile_type!r}/{profile_id}/{version}"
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
