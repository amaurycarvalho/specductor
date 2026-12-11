from sqlalchemy import text
from sqlalchemy.orm import Session


def test_alembic_head_is_applied(session: Session) -> None:
    version = session.execute(text("select version_num from alembic_version")).scalar_one()
    assert version == "0008_runtime_cancellation"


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


def test_execution_and_approval_version_columns_exist(session: Session) -> None:
    rows = session.execute(
        text(
            "select table_name, column_name from information_schema.columns "
            "where table_name in ('execution_requests', 'approval_requests') "
            "and column_name = 'version'"
        )
    )
    assert {(row.table_name, row.column_name) for row in rows} == {
        ("execution_requests", "version"),
        ("approval_requests", "version"),
    }


def test_event_sequence_unique_index_exists(session: Session) -> None:
    rows = session.execute(
        text(
            "select indexname, indexdef from pg_indexes "
            "where tablename = 'execution_events' and indexname = 'uq_execution_events_sequence'"
        )
    )
    index = rows.one()
    assert "UNIQUE" in index.indexdef
    assert "(execution_id, attempt, sequence)" in index.indexdef


def test_execution_binding_constraint_exists(session: Session) -> None:
    rows = session.execute(
        text(
            "select conname from pg_constraint "
            "where conname in ("
            "'fk_execution_requests_binding', "
            "'uq_project_repository_associations_binding'"
            ")"
        )
    ).scalars()
    assert {
        "fk_execution_requests_binding",
        "uq_project_repository_associations_binding",
    } <= set(rows)


def test_terminal_state_triggers_exist(session: Session) -> None:
    rows = session.execute(
        text(
            "select tgname from pg_trigger where not tgisinternal "
            "and tgrelid in ('execution_requests'::regclass, 'approval_requests'::regclass)"
        )
    ).scalars()
    assert {
        "execution_requests_no_terminal_change",
        "approval_requests_no_terminal_change",
    } <= set(rows)


def test_runtime_cancellation_and_expected_response_columns_exist(session: Session) -> None:
    rows = session.execute(
        text(
            "select table_name, column_name from information_schema.columns "
            "where (table_name = 'execution_requests' and column_name in ("
            "'expected_response_seconds', 'deadline_at', "
            "'cancellation_requested_at', 'cancellation_observed_at'"
            ")) or (table_name = 'execution_sessions' and column_name in ("
            "'expected_response_by', 'last_progress_at'"
            "))"
        )
    )
    assert {(row.table_name, row.column_name) for row in rows} == {
        ("execution_requests", "expected_response_seconds"),
        ("execution_requests", "deadline_at"),
        ("execution_requests", "cancellation_requested_at"),
        ("execution_requests", "cancellation_observed_at"),
        ("execution_sessions", "expected_response_by"),
        ("execution_sessions", "last_progress_at"),
    }
