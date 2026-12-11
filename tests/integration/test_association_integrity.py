from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from specductor.domain.errors import (
    AssociationConflictError,
    ClosedAssociationImmutableError,
    InvalidAssociationError,
)
from specductor.domain.ids import new_uuid7
from specductor.domain.project import (
    AssociationStatus,
    ProjectRepositoryAssociation,
    Repository,
)
from specductor.infrastructure.models import (
    ProjectModel,
    ProjectRepositoryAssociationModel,
    ProjectSlugModel,
)
from specductor.infrastructure.project_repository import SqlAlchemyProjectStore


def _seed_project(session: Session, slug: str) -> UUID:
    project_id = new_uuid7()
    model = ProjectModel(id=project_id, display_name=slug, lifecycle_state="active")
    model.slugs = [
        ProjectSlugModel(id=new_uuid7(), slug=slug, is_current=True),
    ]
    session.add(model)
    session.commit()
    return project_id


def _seed_repository(session: Session, external_id: str) -> UUID:
    repository = Repository(
        provider="github",
        external_id=external_id,
        locator=f"acme/{external_id}",
    )
    store = SqlAlchemyProjectStore(session)
    store.add_repository(repository)
    store.commit()
    return repository.id


def _seed_association(
    session: Session,
    project_id: UUID,
    repository_id: UUID,
    *,
    is_primary: bool = False,
) -> ProjectRepositoryAssociation:
    association = ProjectRepositoryAssociation(
        project_id=project_id,
        repository_id=repository_id,
        began_at=datetime.now(UTC),
        is_primary=is_primary,
    )
    store = SqlAlchemyProjectStore(session)
    store.add_association(association)
    store.commit()
    return association


def _race(engine: Engine, *actions: Callable[[Session], None]) -> list[Exception | None]:
    outcomes: list[Exception | None] = [None] * len(actions)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def runner(index: int, action: Callable[[Session], None]) -> None:
        with factory() as session:
            try:
                action(session)
            except Exception as error:
                outcomes[index] = error

    threads = [
        threading.Thread(target=runner, args=(index, action))
        for index, action in enumerate(actions)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return outcomes


def test_association_timestamps_are_timezone_aware_utc(session: Session) -> None:
    project_id = _seed_project(session, "temporal")
    repository_id = _seed_repository(session, "temporal")
    association = _seed_association(session, project_id, repository_id)
    store = SqlAlchemyProjectStore(session)

    stored = store.get_association(association.id)
    assert stored is not None
    assert stored.began_at.tzinfo is not None
    assert stored.began_at == association.began_at.astimezone(UTC)
    assert stored.ended_at is None

    closed = stored.close(datetime.now(UTC))
    store.save_association(closed)
    store.commit()

    persisted = store.get_association(association.id)
    assert persisted is not None
    assert persisted.ended_at is not None
    assert persisted.ended_at.tzinfo is not None
    assert persisted.ended_at == closed.ended_at
    assert persisted.ended_at >= persisted.began_at


def test_database_rejects_closed_interval_before_start(session: Session) -> None:
    project_id = _seed_project(session, "interval")
    repository_id = _seed_repository(session, "interval")
    began_at = datetime.now(UTC)
    association = ProjectRepositoryAssociation(
        project_id=project_id,
        repository_id=repository_id,
        status=AssociationStatus.CLOSED,
        began_at=began_at,
        ended_at=began_at - timedelta(seconds=1),
    )
    store = SqlAlchemyProjectStore(session)

    with pytest.raises(InvalidAssociationError):
        store.add_association(association)
    store.rollback()


def test_closed_association_history_remains_readable(session: Session) -> None:
    project_id = _seed_project(session, "history")
    repository_id = _seed_repository(session, "history")
    association = _seed_association(session, project_id, repository_id)
    store = SqlAlchemyProjectStore(session)

    stored = store.get_association(association.id)
    assert stored is not None
    store.save_association(stored.close(datetime.now(UTC)))
    store.commit()

    history = store.associations_for_project(project_id)
    assert [record.id for record in history] == [association.id]
    assert history[0].status is AssociationStatus.CLOSED
    assert history[0].ended_at is not None


def test_store_translates_closed_row_mutation(session: Session) -> None:
    project_id = _seed_project(session, "translated")
    repository_id = _seed_repository(session, "translated")
    association = _seed_association(session, project_id, repository_id)
    store = SqlAlchemyProjectStore(session)

    stored = store.get_association(association.id)
    assert stored is not None
    store.save_association(stored.close(datetime.now(UTC)))
    store.commit()

    closed = store.get_association(association.id)
    assert closed is not None
    with pytest.raises(ClosedAssociationImmutableError):
        store.save_association(replace(closed, ended_at=closed.ended_at + timedelta(seconds=1)))
    store.rollback()

    unchanged = store.get_association(association.id)
    assert unchanged is not None
    assert unchanged.ended_at == closed.ended_at


def test_unrelated_database_errors_are_surfaced_unchanged(session: Session) -> None:
    project_id = _seed_project(session, "unrelated")
    association = ProjectRepositoryAssociation(
        project_id=project_id,
        repository_id=new_uuid7(),
        began_at=datetime.now(UTC),
    )
    store = SqlAlchemyProjectStore(session)

    with pytest.raises(DBAPIError):
        store.add_association(association)
    store.rollback()


def test_concurrent_association_creation_keeps_one_active_owner(
    engine: Engine, session: Session
) -> None:
    first = _seed_project(session, "race-one")
    second = _seed_project(session, "race-two")
    repository_id = _seed_repository(session, "race-owner")
    gate = threading.Barrier(2)

    def create(project_id: UUID) -> Callable[[Session], None]:
        def action(target: Session) -> None:
            gate.wait()
            store = SqlAlchemyProjectStore(target)
            store.add_association(
                ProjectRepositoryAssociation(
                    project_id=project_id,
                    repository_id=repository_id,
                    began_at=datetime.now(UTC),
                )
            )
            store.commit()

        return action

    outcomes = _race(engine, create(first), create(second))
    errors = [outcome for outcome in outcomes if outcome is not None]
    assert len(errors) == 1
    assert isinstance(errors[0], AssociationConflictError)

    session.expire_all()
    active = SqlAlchemyProjectStore(session).active_association_for_repository(repository_id)
    assert active is not None
    assert active.project_id in {first, second}


def test_concurrent_primary_establishment_keeps_one_primary(
    engine: Engine, session: Session
) -> None:
    project_id = _seed_project(session, "race-primary")
    first_repository = _seed_repository(session, "primary-one")
    second_repository = _seed_repository(session, "primary-two")
    gate = threading.Barrier(2)

    def create(repository_id: UUID) -> Callable[[Session], None]:
        def action(target: Session) -> None:
            gate.wait()
            store = SqlAlchemyProjectStore(target)
            store.add_association(
                ProjectRepositoryAssociation(
                    project_id=project_id,
                    repository_id=repository_id,
                    began_at=datetime.now(UTC),
                    is_primary=True,
                )
            )
            store.commit()

        return action

    outcomes = _race(engine, create(first_repository), create(second_repository))
    errors = [outcome for outcome in outcomes if outcome is not None]
    assert len(errors) == 1
    assert isinstance(errors[0], AssociationConflictError)

    session.expire_all()
    active = [
        association
        for association in SqlAlchemyProjectStore(session).associations_for_project(project_id)
        if association.status is AssociationStatus.ACTIVE
    ]
    assert len(active) == 1
    assert active[0].is_primary is True


def test_concurrent_deassociation_closes_once_and_rolls_back_loser(
    engine: Engine, session: Session
) -> None:
    project_id = _seed_project(session, "race-close")
    repository_id = _seed_repository(session, "race-close")
    association = _seed_association(session, project_id, repository_id)
    gate = threading.Barrier(2)

    def close(target: Session) -> None:
        store = SqlAlchemyProjectStore(target)
        stored = store.get_association(association.id)
        assert stored is not None
        candidate = stored.close(datetime.now(UTC))
        gate.wait()
        store.save_association(candidate)
        store.commit()

    outcomes = _race(engine, close, close)
    errors = [outcome for outcome in outcomes if outcome is not None]
    assert len(errors) == 1
    assert isinstance(errors[0], ClosedAssociationImmutableError)

    session.expire_all()
    persisted = SqlAlchemyProjectStore(session).get_association(association.id)
    assert persisted is not None
    assert persisted.status is AssociationStatus.CLOSED
    assert persisted.ended_at is not None
    rows = session.scalar(
        select(func.count())
        .select_from(ProjectRepositoryAssociationModel)
        .where(ProjectRepositoryAssociationModel.repository_id == repository_id)
    )
    assert rows == 1


def test_concurrent_closed_row_modification_is_rejected(engine: Engine, session: Session) -> None:
    project_id = _seed_project(session, "race-closed")
    repository_id = _seed_repository(session, "race-closed")
    association = _seed_association(session, project_id, repository_id)
    store = SqlAlchemyProjectStore(session)
    stored = store.get_association(association.id)
    assert stored is not None
    store.save_association(stored.close(datetime.now(UTC)))
    store.commit()
    gate = threading.Barrier(2)

    def mutate(target: Session) -> None:
        target_store = SqlAlchemyProjectStore(target)
        current = target_store.get_association(association.id)
        assert current is not None
        gate.wait()
        target_store.save_association(
            replace(current, ended_at=current.ended_at + timedelta(seconds=1))
        )
        target_store.commit()

    def read(target: Session) -> None:
        target_store = SqlAlchemyProjectStore(target)
        gate.wait()
        assert target_store.get_association(association.id) is not None

    outcomes = _race(engine, mutate, read)
    errors = [outcome for outcome in outcomes if outcome is not None]
    assert len(errors) == 1
    assert isinstance(errors[0], ClosedAssociationImmutableError)
