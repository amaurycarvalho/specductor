"""SQLAlchemy implementation of the project store port."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import NoReturn
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from specductor.domain.configuration_profile import (
    ConfigurationProfileSelection,
    ProfileType,
)
from specductor.domain.errors import (
    AssociationConflictError,
    AssociationNotFoundError,
    ClosedAssociationImmutableError,
    DuplicateProjectSlugError,
    DuplicateRepositoryIdentityError,
    InvalidAssociationError,
    InvalidProjectError,
    ProjectNotFoundError,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.project import (
    AssociationStatus,
    Project,
    ProjectLifecycle,
    ProjectRepositoryAssociation,
    ProjectSlug,
    Repository,
)
from specductor.infrastructure.models import (
    ProjectModel,
    ProjectProfileSelectionModel,
    ProjectRepositoryAssociationModel,
    ProjectSlugModel,
    RepositoryModel,
)

_UNIQUE_ASSOCIATION_CONSTRAINTS = frozenset(
    {"uq_associations_active_repository", "uq_associations_active_primary"}
)
_CHECK_ASSOCIATION_CONSTRAINTS = frozenset(
    {
        "ck_project_repository_associations_interval",
        "ck_project_repository_associations_ended",
    }
)


class SqlAlchemyProjectStore:
    """Persist projects, repository identities, and associations.

    PostgreSQL owns the active-association uniqueness indexes, the association
    interval check, and the closed-row guard trigger. This store translates those
    violations into domain errors; unrelated database errors are raised unchanged.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def slug_exists(self, slug: ProjectSlug) -> bool:
        statement = select(ProjectSlugModel.id).where(ProjectSlugModel.slug == slug.value).limit(1)
        return self._session.scalar(statement) is not None

    def add_project(self, project: Project) -> None:
        self._session.add(_to_project_model(project))
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise DuplicateProjectSlugError(project.slug.value) from exc

    def save_project(self, project: Project) -> None:
        model = self._session.get(ProjectModel, project.id)
        if model is None:
            raise ProjectNotFoundError(project.id)
        model.display_name = project.display_name
        model.lifecycle_state = project.lifecycle.value
        _apply_slugs(self._session, model, project)
        self._session.flush()

    def get_project(self, project_id: UUID) -> Project | None:
        model = self._session.get(ProjectModel, project_id)
        return None if model is None else _to_project_domain(model)

    def get_project_by_slug(self, slug: ProjectSlug) -> Project | None:
        statement = (
            select(ProjectModel)
            .join(ProjectSlugModel, ProjectSlugModel.project_id == ProjectModel.id)
            .where(ProjectSlugModel.slug == slug.value)
        )
        model = self._session.scalar(statement)
        return None if model is None else _to_project_domain(model)

    def list_projects(self, states: Collection[ProjectLifecycle]) -> Sequence[Project]:
        statement = (
            select(ProjectModel)
            .where(ProjectModel.lifecycle_state.in_([state.value for state in states]))
            .order_by(ProjectModel.id)
        )
        return [_to_project_domain(model) for model in self._session.scalars(statement)]

    def add_repository(self, repository: Repository) -> None:
        self._session.add(_to_repository_model(repository))
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise DuplicateRepositoryIdentityError(
                repository.provider, repository.external_id
            ) from exc

    def save_repository(self, repository: Repository) -> None:
        model = self._session.get(RepositoryModel, repository.id)
        if model is None:
            raise InvalidProjectError(f"repository not found: {repository.id}")
        model.locator = repository.locator
        model.default_branch = repository.default_branch
        model.metadata_json = dict(repository.metadata)
        self._session.flush()

    def repository_by_identity(self, provider: str, external_id: str) -> Repository | None:
        statement = select(RepositoryModel).where(
            RepositoryModel.provider == provider,
            RepositoryModel.external_id == external_id,
        )
        model = self._session.scalar(statement)
        return None if model is None else _to_repository_domain(model)

    def get_repository(self, repository_id: UUID) -> Repository | None:
        model = self._session.get(RepositoryModel, repository_id)
        return None if model is None else _to_repository_domain(model)

    def add_association(self, association: ProjectRepositoryAssociation) -> None:
        self._session.add(_to_association_model(association))
        try:
            self._session.flush()
        except DBAPIError as error:
            _translate_association_error(error)

    def save_association(self, association: ProjectRepositoryAssociation) -> None:
        model = self._session.get(ProjectRepositoryAssociationModel, association.id)
        if model is None:
            raise AssociationNotFoundError(association.id)
        model.status = association.status.value
        model.ended_at = association.ended_at
        model.is_primary = association.is_primary
        try:
            self._session.flush()
        except DBAPIError as error:
            _translate_association_error(error)

    def get_association(self, association_id: UUID) -> ProjectRepositoryAssociation | None:
        model = self._session.get(ProjectRepositoryAssociationModel, association_id)
        return None if model is None else _to_association_domain(model)

    def associations_for_project(self, project_id: UUID) -> Sequence[ProjectRepositoryAssociation]:
        statement = (
            select(ProjectRepositoryAssociationModel)
            .where(ProjectRepositoryAssociationModel.project_id == project_id)
            .order_by(
                ProjectRepositoryAssociationModel.began_at,
                ProjectRepositoryAssociationModel.id,
            )
        )
        return [_to_association_domain(model) for model in self._session.scalars(statement)]

    def active_association_for_repository(
        self, repository_id: UUID
    ) -> ProjectRepositoryAssociation | None:
        statement = select(ProjectRepositoryAssociationModel).where(
            ProjectRepositoryAssociationModel.repository_id == repository_id,
            ProjectRepositoryAssociationModel.status == AssociationStatus.ACTIVE.value,
        )
        model = self._session.scalar(statement)
        return None if model is None else _to_association_domain(model)


def _to_project_model(project: Project) -> ProjectModel:
    model = ProjectModel(
        id=project.id,
        display_name=project.display_name,
        lifecycle_state=project.lifecycle.value,
    )
    model.slugs = [
        ProjectSlugModel(id=new_uuid7(), slug=project.slug.value, is_current=True),
        *[
            ProjectSlugModel(id=new_uuid7(), slug=alias.value, is_current=False)
            for alias in project.aliases
        ],
    ]
    model.profile_selections = [
        ProjectProfileSelectionModel(
            project_id=project.id,
            profile_type=selection.profile_type.value,
            profile_id=selection.profile_id,
            version=selection.version,
        )
        for selection in project.profile_selections
    ]
    return model


def _to_project_domain(model: ProjectModel) -> Project:
    current = next((row.slug for row in model.slugs if row.is_current), None)
    if current is None:
        raise InvalidProjectError(f"Project {model.id} has no current slug")
    aliases = tuple(ProjectSlug(row.slug) for row in model.slugs if not row.is_current)
    selections = tuple(
        ConfigurationProfileSelection(
            profile_type=ProfileType(row.profile_type),
            profile_id=row.profile_id,
            version=row.version,
        )
        for row in model.profile_selections
    )
    return Project(
        id=model.id,
        slug=ProjectSlug(current),
        display_name=model.display_name,
        lifecycle=ProjectLifecycle(model.lifecycle_state),
        aliases=aliases,
        profile_selections=selections,
    )


def _to_repository_model(repository: Repository) -> RepositoryModel:
    return RepositoryModel(
        id=repository.id,
        provider=repository.provider,
        external_id=repository.external_id,
        locator=repository.locator,
        default_branch=repository.default_branch,
        metadata_json=dict(repository.metadata),
    )


def _to_repository_domain(model: RepositoryModel) -> Repository:
    return Repository(
        id=model.id,
        provider=model.provider,
        external_id=model.external_id,
        locator=model.locator,
        default_branch=model.default_branch,
        metadata=model.metadata_json or {},
    )


def _translate_association_error(error: DBAPIError) -> NoReturn:
    origin = error.orig
    sqlstate = getattr(origin, "sqlstate", None)
    diagnostics = getattr(origin, "diag", None)
    constraint = getattr(diagnostics, "constraint_name", None) if diagnostics is not None else None
    message = (
        getattr(diagnostics, "message_primary", None) if diagnostics is not None else None
    ) or str(origin)

    if sqlstate == "P0001" and "closed association is immutable" in message:
        raise ClosedAssociationImmutableError() from error
    if sqlstate == "23505" and constraint in _UNIQUE_ASSOCIATION_CONSTRAINTS:
        raise AssociationConflictError(constraint) from error
    if sqlstate == "23514" and constraint in _CHECK_ASSOCIATION_CONSTRAINTS:
        raise InvalidAssociationError(message) from error
    raise error


def _to_association_model(
    association: ProjectRepositoryAssociation,
) -> ProjectRepositoryAssociationModel:
    return ProjectRepositoryAssociationModel(
        id=association.id,
        project_id=association.project_id,
        repository_id=association.repository_id,
        status=association.status.value,
        began_at=association.began_at,
        ended_at=association.ended_at,
        is_primary=association.is_primary,
    )


def _to_association_domain(
    model: ProjectRepositoryAssociationModel,
) -> ProjectRepositoryAssociation:
    return ProjectRepositoryAssociation(
        id=model.id,
        project_id=model.project_id,
        repository_id=model.repository_id,
        status=AssociationStatus(model.status),
        began_at=model.began_at,
        ended_at=model.ended_at,
        is_primary=model.is_primary,
    )


def _apply_slugs(session: Session, model: ProjectModel, project: Project) -> None:
    existing = {row.slug: row for row in model.slugs}
    for row in model.slugs:
        row.is_current = False
    session.flush()

    current = existing.get(project.slug.value)
    if current is None:
        model.slugs.append(
            ProjectSlugModel(id=new_uuid7(), slug=project.slug.value, is_current=True)
        )
    else:
        current.is_current = True

    for alias in project.aliases:
        if alias.value not in existing:
            model.slugs.append(ProjectSlugModel(id=new_uuid7(), slug=alias.value, is_current=False))
    session.flush()
