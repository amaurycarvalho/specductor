from sqlalchemy import text
from sqlalchemy.orm import Session


def test_alembic_head_is_applied(session: Session) -> None:
    version = session.execute(text("select version_num from alembic_version")).scalar_one()
    assert version == "0002_audit_trail"


def test_expected_tables_exist(session: Session) -> None:
    rows = session.execute(
        text("select tablename from pg_tables where schemaname = 'public'")
    ).scalars()
    tables = set(rows)
    assert {"projects", "project_slugs", "repositories", "audit_records", "alembic_version"} <= (
        tables
    )


def test_audit_append_only_triggers_exist(session: Session) -> None:
    rows = session.execute(
        text(
            "select tgname from pg_trigger where not tgisinternal "
            "and tgrelid = 'audit_records'::regclass"
        )
    ).scalars()
    assert {"audit_records_no_update", "audit_records_no_delete"} <= set(rows)
