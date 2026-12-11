"""Association integrity constraints.

Revision ID: 0004_association_integrity
Revises: 0003_profile_registry
Create Date: 2026-12-11

Database-enforced guarantees:

- ``uq_associations_active_repository`` permits at most one active association
  per repository.
- ``uq_associations_active_primary`` permits at most one active primary
  association per project.
- ``ck_project_repository_associations_ended`` requires a null ``ended_at`` for
  active associations and a non-null ``ended_at`` for closed associations.
- ``ck_project_repository_associations_interval`` requires
  ``ended_at >= began_at`` whenever ``ended_at`` is set.
- The guard trigger freezes every field of a closed association and permits
  only the single active-to-closed transition.

Application-level conflict handling:

- ``SqlAlchemyProjectStore`` translates uniqueness, interval, and closed-row
  trigger violations into domain errors. Unrelated database errors are surfaced
  unchanged.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_association_integrity"
down_revision: str | None = "0003_profile_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_GUARD_FUNCTION = """
CREATE OR REPLACE FUNCTION project_repository_associations_guard_update()
RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'closed' THEN
        RAISE EXCEPTION
            'a closed association is immutable';
    END IF;
    IF NEW.project_id <> OLD.project_id OR NEW.repository_id <> OLD.repository_id THEN
        RAISE EXCEPTION
            'association project and repository are immutable';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

_PREVIOUS_GUARD_FUNCTION = """
CREATE OR REPLACE FUNCTION project_repository_associations_guard_update()
RETURNS trigger AS $$
BEGIN
    IF NEW.project_id <> OLD.project_id OR NEW.repository_id <> OLD.repository_id THEN
        RAISE EXCEPTION
            'association project and repository are immutable';
    END IF;
    IF OLD.status = 'closed' AND NEW.status <> 'closed' THEN
        RAISE EXCEPTION
            'a closed association cannot be reopened or reused';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.create_check_constraint(
        "ck_project_repository_associations_interval",
        "project_repository_associations",
        "ended_at IS NULL OR ended_at >= began_at",
    )
    op.execute(_GUARD_FUNCTION)


def downgrade() -> None:
    op.execute(_PREVIOUS_GUARD_FUNCTION)
    op.drop_constraint(
        "ck_project_repository_associations_interval",
        "project_repository_associations",
        type_="check",
    )
