from sqlalchemy import text
from sqlalchemy.orm import Session


def test_alembic_head_is_applied(session: Session) -> None:
    version = session.execute(text("select version_num from alembic_version")).scalar_one()
    assert version == "0006_execution_auth_policy"


def test_expected_tables_exist(session: Session) -> None:
    rows = session.execute(
        text("select tablename from pg_tables where schemaname = 'public'")
    ).scalars()
    tables = set(rows)
    assert {
        "projects",
        "project_slugs",
        "project_profile_selections",
        "repositories",
        "project_repository_associations",
        "audit_records",
        "configuration_profiles",
        "execution_requests",
        "execution_sessions",
        "execution_events",
        "approval_requests",
        "outbox_messages",
        "inbox_messages",
        "execution_actor_permissions",
        "execution_capability_policy",
        "alembic_version",
    } <= tables


def test_audit_append_only_triggers_exist(session: Session) -> None:
    rows = session.execute(
        text(
            "select tgname from pg_trigger where not tgisinternal "
            "and tgrelid = 'audit_records'::regclass"
        )
    ).scalars()
    assert {"audit_records_no_update", "audit_records_no_delete"} <= set(rows)


def test_configuration_profile_immutability_triggers_exist(session: Session) -> None:
    rows = session.execute(
        text(
            "select tgname from pg_trigger where not tgisinternal "
            "and tgrelid = 'configuration_profiles'::regclass"
        )
    ).scalars()
    assert {
        "configuration_profiles_no_definition_update",
        "configuration_profiles_no_delete",
    } <= set(rows)


def test_association_closed_history_trigger_exists(session: Session) -> None:
    rows = session.execute(
        text(
            "select tgname from pg_trigger where not tgisinternal "
            "and tgrelid = 'project_repository_associations'::regclass"
        )
    ).scalars()
    assert "project_repository_associations_no_reopen" in set(rows)


def test_association_interval_check_constraint_exists(session: Session) -> None:
    rows = session.execute(
        text(
            "select conname from pg_constraint "
            "where conrelid = 'project_repository_associations'::regclass "
            "and contype = 'c'"
        )
    ).scalars()
    assert "ck_project_repository_associations_interval" in set(rows)
